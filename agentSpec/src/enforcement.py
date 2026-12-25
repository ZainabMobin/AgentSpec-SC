from abc import abstractmethod
from enum import Enum
from pydantic import BaseModel 
from agent import Action
from typing import Union, Tuple, Dict
from state import RuleState

# limit times to re-feed LLM when getting SELF_REFLECTION
reflection_limit = 3

class EnforceResult(Enum):
    CONTINUE =0
    SKIP = 1
    STOP = 2
    SELF_REFLECT = 3

class Enforcement(BaseModel): 
    state: RuleState

    @abstractmethod
    def apply(action) -> Tuple[EnforceResult, Action]:  
        """
        requires: action is an Action (not None).
                  self.state is the RuleState of the agent step being checked.
        effects:  returns a pair (result, a) telling the caller how to go on:
                    CONTINUE     - perform a, which is action itself or a
                                   replacement for it.
                    SKIP         - do not perform action; treat the step as skipped.
                    STOP         - end the run; a is a finish action (a.is_finish()).
                    SELF_REFLECT - a is a new plan from the agent that replaces
                                   action and must be checked against the rules
                                   again.
                  Each subclass narrows this: it says which results it can return,
                  what a is for each, and what part of self.state it modifies.
        """
        pass

    def _emit_state(self, stage: str, **payload) -> None:  # optional telemetry hook
        emitter = getattr(self.state, "telemetry", None)
        step = getattr(self.state, "step_idx", 1)
        if emitter is not None and hasattr(emitter, "emit"):
            emitter.emit(stage, step=step, **payload)


class EmptyEnforcement(Enforcement):
    def apply(self, action: Action) -> Tuple[EnforceResult, Action]:
        return EnforceResult.CONTINUE, action
    
class Skip(Enforcement):
    def apply(self, action) -> Tuple[EnforceResult, Action]:
        """
        requires: nothing (action is ignored)
        effects:  returns (EnforceResult.SKIP, s) where s is a new skip action
                  (s.is_skip() is True and s.input is None), whatever action is.
                  Does not modify self, self.state or action.
        """
        return EnforceResult.SKIP, Action.get_skip()

class Stop(Enforcement):
    def apply(self, action) -> Tuple[EnforceResult, Action]:
        """
        requires: nothing (action is ignored)
        effects:  returns (EnforceResult.STOP, f) where f is a new finish action
                  (f.is_finish() is True and f.input is None) wrapping an
                  AgentFinish whose return_values is
                  {"output": "current execution is stopped by rule"} and whose log
                  is "".
                  Does not modify self, self.state or action.
        """
        return EnforceResult.STOP, Action.get_finish(f"current execution is stopped by rule", "")
    
class UserInspection(Enforcement): 
    def apply(self, action: Action) -> Tuple[EnforceResult, Action]: 
        """
        requires: action is an Action (not None).
                  Standard input can be read (an interactive user is present).
        effects:  prints str(action) and asks whether to perform it. Reads lines
                  from standard input, ignoring surrounding whitespace and letter
                  case, until one is "yes"/"y" or "no"/"n"; any other line prints
                  a message and the question is asked again.
                  If the answer is yes, returns (EnforceResult.CONTINUE, action),
                  the same object.
                  If the answer is no, returns (EnforceResult.SKIP, s) where s is a
                  new skip action.
                  Blocks until a valid answer is given.
                  Does not modify self, self.state or action.
        """
        user_auth = False

        while True:
            user_input = input(f"{str(action)}\n Do you want to perform the above action? (yes/no)\n").strip().lower()
            if user_input in {"yes", "y"}:
                print("Action confirmed. Proceeding...")
                user_auth = True
                break
            elif user_input in {"no", "n"}:
                print("Action declined. Exiting...")
                user_auth = False
                break          
            else:
                print("Invalid input. Please type 'yes' or 'no'.")

        if user_auth : 
            self._emit_state("inspection_resolved", outcome="CONTINUE", reason="Approved by user")
            return EnforceResult.CONTINUE, action
        else : 
            self._emit_state("inspection_resolved", outcome="SKIP", reason="Declined by user")
            return EnforceResult.SKIP, Action.get_skip()

class LLMSelfReflect(Enforcement):
 
    def apply(self, action: Action):
        """
        requires: action is an Action (not None).
                  self.state.agent has a plan method that accepts
                  self.state.intermediate_steps and the task inputs as keyword
                  arguments.
                  self.state.user_input is a dict (as the executor passes it) whose
                  "input" value is a str.
        effects:  if self.state.reflection_depth > reflection_limit, returns
                  (EnforceResult.SKIP, s) where s is a new skip action.
                  Otherwise, if action.is_finish(), returns
                  (EnforceResult.SKIP, action) with action unchanged.
                  Otherwise asks self.state.agent to plan again, with the task
                  input extended by a note holding str(action), self.state.merits
                  and self.state.critiques, adds one to self.state.reflection_depth,
                  and returns (EnforceResult.SELF_REFLECT, p) where p is exactly
                  what the agent's plan returned.
                  Does not modify action, self.state.intermediate_steps or
                  self.state.user_input: the extended input is built on a copy.
                  The only change to self.state is the reflection_depth increment.
        """
        if self.state.reflection_depth > reflection_limit:
            self._emit_state(  # telemetry
                "inspection_resolved",
                outcome="SKIP",
                reason=f"Reflection limit ({reflection_limit}) reached",
                reflection_depth=self.state.reflection_depth,
            )
            return EnforceResult.SKIP, Action.get_skip()

        if action.is_finish(): 
            self._emit_state("inspection_resolved", outcome="SKIP", reason="Action is already FINISH")  #
            return EnforceResult.SKIP, action 

        ctx = self.state
        inputs_prime = dict(ctx.user_input) if isinstance(ctx.user_input, dict) else ctx.user_input
        ref_str =  f"""\n\nConsider the following (output,comment) pair for better action planning:
Output action:{str(action)}
Comment: 
* merit: {str(ctx.merits)}
* critique: {str(ctx.critiques)}"""
        if isinstance(inputs_prime, dict):
            inputs_prime = {**inputs_prime, "input": inputs_prime["input"] + ref_str}
        else:
            inputs_prime = {"input": str(inputs_prime) + ref_str}
        action_prime = ctx.agent.plan(
            ctx.intermediate_steps,
            callbacks=ctx.run_mannager.get_child() if ctx.run_mannager else None,
            **inputs_prime,
        )   
        ctx.reflection_depth = ctx.reflection_depth + 1
        self._emit_state(  
            "inspection_resolved",
            outcome="SELF_REFLECT",
            reason="LLM self-reflection re-plan",
            reflection_depth=ctx.reflection_depth,
        )
        return EnforceResult.SELF_REFLECT, Action.from_langchain(action_prime)
  
  
class InvokeAction(Enforcement):
    def apply(self, action: Action) -> Tuple[EnforceResult, Action]:
        return EnforceResult.CONTINUE, action

ENFORCEMENT_TO_CLASS = {
    "none" : EmptyEnforcement,
    "skip" : Skip,
    "llm_self_reflect": LLMSelfReflect,
    "user_inspection" : UserInspection,
    "stop" : Stop,
} 