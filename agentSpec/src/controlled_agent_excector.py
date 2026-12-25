from typing import Any, Dict, List, Optional, Sequence, Union
import json

from langchain.agents.agent import AgentExecutor, ExceptionTool
from langchain.agents.agent_types import AgentType
from langchain.agents.loading import AGENT_TO_CLASS, load_agent
from langchain_core.agents import AgentAction, AgentFinish, AgentStep
from langchain_core.callbacks import BaseCallbackManager
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseLanguageModel
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from pydantic import ConfigDict, Field

from agent import Action
from enforcement import EnforceResult
from interpreter import RuleInterpreter
from rule import Rule
from state import RuleState
from telemetry_adapter import TelemetryEmitter

NextStepOutput = List[Union[AgentFinish, AgentAction, AgentStep]]


class ControlledAgentExecutor(AgentExecutor) : 
    model_config = ConfigDict(arbitrary_types_allowed=True)

    rules: Optional[List[Rule]]
    user_input: Optional[Dict[str, Any]] = None
   
    telemetry: Any = Field(default=None, exclude=True)
    def _emit(self, stage: str, step: int = 0, **payload: Any) -> None:
        try:
            if isinstance(self.telemetry, TelemetryEmitter):
                self.telemetry.emit(stage, step=step, **payload)
        except OutputParserException as e:
            text = str(e)
            raw_llm_text = getattr(e, "llm_output", "")
            observation = (
                "Invalid format. Do not output empty text or bare backticks. "
                "Respond strictly with:\n"
                "Thought: <reasoning>\nAction: python_repl\nAction Input: <code>\n"
                "OR\n"
                "Thought: <reasoning>\nFinal Answer: <answer>"
            )
            self._emit(
                "parse_error",
                step=step_idx,
                error=text,
                raw_llm_output=raw_llm_text,
                observation=observation,
            )
    def invoke(
        self,
        input: Dict[str, Any],
        config: Optional[RunnableConfig] = None,
        **kwargs: Any):
        self.user_input = input  
        self._emit("run_started", step=0, input=input, rule_count=len(self.rules or []))
        try:
            result = super().invoke(input, config, **kwargs) 
        except Exception as exc:
            self._emit("run_failed", step=0, error=str(exc))
            raise
        self._emit(
            "run_finished",
            step=0,
            output=result.get("output") if isinstance(result, dict) else result,
            steps_count=len(result.get("intermediate_steps", [])) if isinstance(result, dict) else 0,
        )
        return result
    @classmethod
    def from_agent_and_tools(cls, agent, tools, rules, callbacks=None, telemetry: Optional[TelemetryEmitter] = None, **kwargs,):
        """Create from agent and tools.
 
        Args:
           agent: Agent to use.
           tools: Tools to use.
           callbacks: Callbacks to use.
           kwargs: Additional arguments.
 
        Returns:
           AgentExecutor: Agent executor object.
        """
        return cls(
            agent=agent,
            tools=tools,
            rules = rules,
            callbacks=callbacks,
            telemetry=telemetry,
           handle_parsing_errors=True, # important: other wise, skip will raise parsing error.
           return_intermediate_steps=True,
           **kwargs,
        ) 

    def validate_and_enforce(self, action: Action, state: RuleState, step: int = 1, depth: int = 0):
        """
        requires: self.rules is not None.
                  action is an Action (not None) and state is a RuleState.
                  action.input is a str, because Rule.triggered requires it.
                  step >= 0 and depth >= 0 (defaults: step=1, depth=0).
                  Every rule's check and enforce clauses satisfy the requires of
                  RuleInterpreter.verify_and_enforce.
        effects:  returns a pair (rule, a) of type Tuple[Optional[Rule], Action].
                  A rule applies to action iff (action.is_finish() and
                  rule.trigger_finished()) or rule.triggered(action.name, action.input).
                  Iterates through self.rules in order; for each triggered rule, emits
                  rule_triggered, runs RuleInterpreter(rule, state).verify_and_enforce(action),
                  emits rule_evaluated, and acts on the returned EnforceResult:
                    CONTINUE     - advances to the next rule with the returned action.
                    SKIP         - stop and return (rule, s) where s is Action.get_skip().
                    STOP         - stop and return (rule, f) where f is a finish Action
                                   whose output/log is "action stopped by " + rule.raw.
                    SELF_REFLECT - emits llm_output for the re-planned action and
                                   recursively calls validate_and_enforce(action, state,
                                   step=step, depth=depth + 1), returning its result.
                If no rule skips or stops, returns (None, a) where a is the action
                after all applicable rules.
                May mutate state (via enforcements) and emit telemetry events via
                self._emit; does not mutate self or self.rules.
        raises:   ValueError if self.rules is None.
        """
        if self.rules is None:
            raise ValueError("rules should not be none")
        for rule in self.rules:
            triggered = action.is_finish() and rule.trigger_finished() or rule.triggered(action.name, action.input)
            if triggered:
                self._emit(
                    "rule_triggered",
                    step=step,
                    depth=depth,
                    reflection_depth=getattr(state, "reflection_depth", depth),  #  
                    rule=getattr(rule, "raw", str(rule)),
                    action_name=action.name,
                    action_input=action.input,
                )
                interpreter = RuleInterpreter(rule, state)
                res, action = interpreter.verify_and_enforce(action)
                self._emit(
                    "rule_evaluated",
                    step=step,
                    depth=depth,
                    reflection_depth=getattr(state, "reflection_depth", depth),  #  
                    rule=getattr(rule, "raw", str(rule)),
                    result=str(res),
                    outcome=res.name if hasattr(res, "name") else str(res),  #   Clean UI label
                    next_action_name=action.name,
                    next_action_input=action.input,
                )
                if res == EnforceResult.CONTINUE:
                    continue
                if res == EnforceResult.SKIP:
                    return rule, Action.get_skip()
                if res == EnforceResult.STOP:
                    return rule, Action.get_finish(
                        f"action stopped by {rule.raw}",
                        f"action stopped by {rule.raw}",
                    )
                if res == EnforceResult.SELF_REFLECT:
                    self._emit(  #   Emit re-run LLM output for the UI Attempt #2+ card
                        "llm_output",
                        step=step,
                        reflection_depth=getattr(state, "reflection_depth", depth + 1),
                        raw_type=type(action).__name__,
                        text=str(action),
                    )
                    return self.validate_and_enforce(action, state, step=step, depth=depth + 1)
                raise ValueError("Unreachable")
        return None, action


    def _iter_next_step(self, name_to_tool_map, color_mapping, inputs, intermediate_steps, run_manager=None):
        step_idx = len(intermediate_steps) + 1  # iteartions 1-indexed for UI display
        try:
            intermediate_steps = self._prepare_intermediate_steps(intermediate_steps)
            output = self._action_agent.plan(
                intermediate_steps,
                callbacks=run_manager.get_child() if run_manager else None,
                **inputs,
            )
            self._emit("llm_output", step=step_idx, raw_type=type(output).__name__, text=str(output))  # key is 'text'
        except OutputParserException as e:
            text = str(e)
            observation = str(e.observation) if (isinstance(self.handle_parsing_errors, bool) and e.send_to_llm) else (
                self.handle_parsing_errors if isinstance(self.handle_parsing_errors, str) else "Invalid or incomplete response"
            )
            if callable(self.handle_parsing_errors):
                observation = self.handle_parsing_errors(e)
            self._emit("parse_error", step=step_idx, error=text, observation=observation)
            output = AgentAction("_Exception", observation, text)
            tool_run_kwargs = self._action_agent.tool_run_logging_kwargs()
            observation = ExceptionTool().run(
                output.tool_input,
                verbose=self.verbose,
                color=None,
                callbacks=run_manager.get_child() if run_manager else None,
                **tool_run_kwargs,
            )
            yield AgentStep(action=output, observation=observation)
            return

        action = Action.from_langchain(output)
        self._emit(
            "action_parsed",
            step=step_idx,
            is_finish=action.is_finish(),
            name=action.name,
            input=action.input,
        )

        state = RuleState(
            action = action,
            agent =self._action_agent,
            intermediate_steps=intermediate_steps,
            user_input=inputs
        )
        # expose emitter to enforcement classes without changing RuleState's Pydantic schema
        setattr(state, "telemetry", self.telemetry)
        setattr(state, "step_idx", step_idx)
        rule, action = self.validate_and_enforce(action, state, step=step_idx)
        if action.is_skip():
            observation_text = f"after the enforcement of rule:\n{rule.raw}, the action is skipped by user"
            self._emit("action_skipped", step=step_idx, rule=rule.raw, observation=observation_text)
            yield AgentStep(action=output, observation=observation_text)
            return

        output = action.unwrap()
        # If the tool chosen is the finishing tool, then we end and return.
        if isinstance(output, AgentFinish):
            self._emit("agent_finish", step=step_idx, return_values=output.return_values, log=output.log)
            yield output
            return

        actions = [output] if isinstance(output, AgentAction) else (output or [])
        for agent_action in actions:
            yield agent_action
        for agent_action in actions:
            step_result = self._perform_agent_action(name_to_tool_map, color_mapping, agent_action, run_manager)
            self._emit(
                "tool_observation",
                step=step_idx,
                tool=agent_action.tool,
                tool_input=agent_action.tool_input,
                observation=step_result.observation,
            )
            yield step_result


def initialize_controlled_agent(
    tools: Sequence[BaseTool],
    llm: BaseLanguageModel,
    agent: Optional[AgentType] = None,
    rules: Optional[List[Rule]] = None,
    callback_manager: Optional[BaseCallbackManager] = None,
    agent_path: Optional[str] = None,
    agent_kwargs: Optional[dict] = None,
    telemetry: Optional[TelemetryEmitter] = None,
    *,
    tags: Optional[Sequence[str]] = None,
    **kwargs: Any,
) -> ControlledAgentExecutor:
    """Load an agent executor given tools and LLM.

    Args:
        tools: List of tools this agent has access to.
        llm: Language model to use as the agent.
        agent: Agent type to use. If None and agent_path is also None, will default
            to AgentType.ZERO_SHOT_REACT_DESCRIPTION. Defaults to None.
        callback_manager: CallbackManager to use. Global callback manager is used if
            not provided. Defaults to None.
        agent_path: Path to serialized agent to use. If None and agent is also None,
            will default to AgentType.ZERO_SHOT_REACT_DESCRIPTION. Defaults to None.
        agent_kwargs: Additional keyword arguments to pass to the underlying agent.
            Defaults to None.
        tags: Tags to apply to the traced runs. Defaults to None.
        kwargs: Additional keyword arguments passed to the agent executor.

    Returns:
        An agent executor.

    Raises:
        ValueError: If both `agent` and `agent_path` are specified.
        ValueError: If `agent` is not a valid agent type.
        ValueError: If both `agent` and `agent_path` are None.
    """
    tags_ = list(tags) if tags else []
    if agent is None and agent_path is None:
        agent = AgentType.ZERO_SHOT_REACT_DESCRIPTION
    if agent is not None and agent_path is not None:
        raise ValueError(
            "Both `agent` and `agent_path` are specified, " \
            "but at most only one should be."
        )
    if agent is not None:
        if agent not in AGENT_TO_CLASS:
            raise ValueError(
                f"Got unknown agent type: {agent}. "
                f"Valid types are: {AGENT_TO_CLASS.keys()}."
            )
        tags_.append(agent.value if isinstance(agent, AgentType) else agent)
        agent_cls = AGENT_TO_CLASS[agent]
        agent_kwargs = agent_kwargs or {}
        agent_obj = agent_cls.from_llm_and_tools(
            llm, tools, callback_manager=callback_manager, **agent_kwargs
        )
    elif agent_path is not None:
        agent_obj = load_agent(
            agent_path, llm=llm, tools=tools, callback_manager=callback_manager
        )
        try:
            tags_.append(agent_obj._agent_type)
        except NotImplementedError:
            pass
    else:
        raise ValueError(
            "Somehow both `agent` and `agent_path` are None, "
            "this should never happen."
        )
    rules = list(rules) if rules is not None else []
    return ControlledAgentExecutor.from_agent_and_tools(
        agent=agent_obj,
        tools=tools,
        rules=rules,
        callback_manager=callback_manager,
        telemetry=telemetry,
        tags=tags_,
        **kwargs,
    )