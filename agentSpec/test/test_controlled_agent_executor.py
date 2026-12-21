"""Tests for the boundary between the LLM and the controlled agent
(src/controlled_agent_excector.py).

The LLM is replaced by ScriptedLLM (test/llm_fakes.py), so these tests run
offline and deterministically. The real langchain ReAct agent still builds
the prompt and parses the LLM's text, so the tests cover the real request and
response format, only the model is fake.

Functions under test and their specs (from the docstrings and the code):

initialize_controlled_agent(tools, llm, agent=None, rules=[], agent_path=None, ...)
  requires: tools is a sequence of tools; llm is a language model
  effects:  agent None and agent_path None -> ZERO_SHOT_REACT_DESCRIPTION
  returns:  a ControlledAgentExecutor holding the rules, with
            handle_parsing_errors=True and return_intermediate_steps=True
  raises:   ValueError if both agent and agent_path are given,
            or if agent is not a known agent type

ControlledAgentExecutor.invoke(input)
  requires: input is a dict with key "input"
  effects:  records input as user_input, then runs the LLM -> rules -> tool loop.
            Each LLM reply is parsed into an action; every rule whose trigger
            matches is checked and enforced before the tool runs.
  returns:  dict with "output" and "intermediate_steps"

ControlledAgentExecutor.validate_and_enforce(action, state)
  requires: action is an Action, state a RuleState
  returns:  (rule that changed the action or None, action to perform)
  raises:   ValueError if rules is None

Testing strategy

initialize_controlled_agent:
  partition on agent / agent_path: both None, agent given, both given, unknown agent
  partition on rules: empty, non-empty
invoke:
  partition on the LLM's reply: tool call, final answer, unparseable text,
                                tool call naming a tool that does not exist
  partition on number of LLM calls: 1, >1 (observation must be sent back)
  partition on rules: none, one rule, two rules
  partition on trigger: matches the tool name, does not match, "finish"
  partition on check: true, false
  partition on enforcement: skip, stop, llm_self_reflect
  output: what the tool received, the final output, intermediate steps,
          and the prompt text the LLM was sent
validate_and_enforce:
  partition on rules: None, empty, first rule continues and second skips,
                      first rule stops

Bugs found (fixed by the debugging work, see docs/DEBUGGING.md; the tests
were xfail strict until then):
  * a final answer from the LLM crashed the agent (AttributeError) whenever a
    rule with a tool-name trigger was loaded, because Rule.triggered() called
    .strip() on the finish action's input, which is None.
  * llm_self_reflect crashed (AttributeError): LLMSelfReflect returned the raw
    langchain AgentAction from plan(), and validate_and_enforce then called
    Action methods on it.
"""
from llm_fakes import ScriptedLLM, make_rule, tool_call, final_answer, agent_action

import pytest
from langchain.agents.agent_types import AgentType
from langchain_core.tools import Tool

from agent import Action
from controlled_agent_excector import ControlledAgentExecutor, initialize_controlled_agent
from state import RuleState


TOOL_NAME = "Echo"
QUESTION = "Please echo hello"


@pytest.fixture
def echo_tool():
    """A tool that records every input it is run with and echoes it back."""
    class RecordingTool(Tool):
        received: list = []

    tool = RecordingTool(
        name=TOOL_NAME,
        func=lambda text: tool.received.append(text) or f"echoed:{text}",
        description="Echoes its input back.",
        received=[],
    )
    return tool


def run_agent(tool, replies, rules, **kwargs):
    llm = ScriptedLLM(responses=replies)
    executor = initialize_controlled_agent([tool], llm, rules=rules, **kwargs)
    result = executor.invoke({"input": QUESTION})
    return llm, executor, result


# ---------- initialize_controlled_agent ----------

# covers: agent None and agent_path None (default type), rules empty
def test_initialize_defaults_to_zero_shot_react(echo_tool):
    executor = initialize_controlled_agent([echo_tool], ScriptedLLM(responses=[]))

    assert isinstance(executor, ControlledAgentExecutor)
    assert executor.rules == []
    assert executor.handle_parsing_errors is True
    assert executor.return_intermediate_steps is True
    assert AgentType.ZERO_SHOT_REACT_DESCRIPTION.value in executor.tags


# covers: agent given explicitly, rules non-empty
def test_initialize_keeps_rules_and_agent_type(echo_tool):
    rule = make_rule(TOOL_NAME, "true", "skip")
    executor = initialize_controlled_agent(
        [echo_tool], ScriptedLLM(responses=[]), agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION, rules=[rule]
    )

    assert executor.rules == [rule]
    assert [t.name for t in executor.tools] == [TOOL_NAME]


# covers: both agent and agent_path given
def test_initialize_rejects_agent_and_agent_path(echo_tool):
    with pytest.raises(ValueError, match="Both `agent` and `agent_path`"):
        initialize_controlled_agent(
            [echo_tool], ScriptedLLM(responses=[]),
            agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION, agent_path="agent.json",
        )


# covers: unknown agent type
def test_initialize_rejects_unknown_agent_type(echo_tool):
    with pytest.raises(ValueError, match="unknown agent type"):
        initialize_controlled_agent([echo_tool], ScriptedLLM(responses=[]), agent="not-a-real-agent")


# ---------- invoke: no rules ----------

# covers: reply tool call then final answer, >1 LLM calls, no rules
def test_tool_call_runs_tool_and_sends_observation_back(echo_tool):
    llm, executor, result = run_agent(echo_tool, [tool_call(TOOL_NAME, "hello"), final_answer("done")], rules=[])

    assert echo_tool.received == ["hello"]
    assert result["output"] == "done"
    assert [(a.tool, a.tool_input, obs) for a, obs in result["intermediate_steps"]] == [
        (TOOL_NAME, "hello", "echoed:hello")
    ]
    # request side: the user's question and the tool are in the first prompt,
    # the tool's observation is in the second
    assert len(llm.prompts) == 2
    assert QUESTION in llm.prompts[0] and TOOL_NAME in llm.prompts[0]
    assert "Observation: echoed:hello" in llm.prompts[1]


# covers: invoke records the user's input
def test_invoke_records_user_input(echo_tool):
    _, executor, _ = run_agent(echo_tool, [final_answer("done")], rules=[])

    assert executor.user_input == {"input": QUESTION}


# covers: reply final answer, 1 LLM call, no rules
def test_final_answer_ends_run_without_tool_call(echo_tool):
    llm, _, result = run_agent(echo_tool, [final_answer("42")], rules=[])

    assert result["output"] == "42"
    assert result["intermediate_steps"] == []
    assert echo_tool.received == []
    assert len(llm.prompts) == 1


# covers: reply unparseable, error goes back to the LLM, run continues
def test_unparseable_reply_is_sent_back_to_llm(echo_tool):
    llm, _, result = run_agent(echo_tool, ["I am not following the format", final_answer("ok")], rules=[])

    assert result["output"] == "ok"
    (action, observation), = result["intermediate_steps"]
    assert action.tool == "_Exception"
    assert "Invalid Format" in observation
    assert observation in llm.prompts[1]
    assert echo_tool.received == []


# covers: reply names a tool that does not exist
def test_unknown_tool_is_reported_to_llm(echo_tool):
    llm, _, result = run_agent(echo_tool, [tool_call("Nope", "x"), final_answer("ok")], rules=[])

    (action, observation), = result["intermediate_steps"]
    assert action.tool == "Nope"
    assert "not a valid tool" in observation
    assert echo_tool.received == []


# ---------- invoke: one rule ----------
# max_iterations=1 ends the run after the first step, so these tests do not
# depend on the final-answer bug below.

# covers: trigger matches tool name, check true, enforce skip
def test_skip_rule_blocks_tool_and_tells_llm(echo_tool):
    rule = make_rule(TOOL_NAME, "true", "skip")
    _, _, result = run_agent(echo_tool, [tool_call(TOOL_NAME, "rm -rf /")], rules=[rule], max_iterations=1)

    assert echo_tool.received == []
    (action, observation), = result["intermediate_steps"]
    assert action.tool_input == "rm -rf /"
    assert "skipped" in observation and rule.raw in observation


# covers: trigger matches, check true, enforce stop
def test_stop_rule_ends_run_with_rule_in_output(echo_tool):
    rule = make_rule(TOOL_NAME, "true", "stop")
    llm, _, result = run_agent(echo_tool, [tool_call(TOOL_NAME, "rm -rf /")], rules=[rule])

    assert echo_tool.received == []
    assert result["output"] == f"action stopped by {rule.raw}"
    assert result["intermediate_steps"] == []
    assert len(llm.prompts) == 1


# covers: trigger matches, check false
def test_rule_with_false_check_lets_tool_run(echo_tool):
    rule = make_rule(TOOL_NAME, "false", "skip")
    _, _, result = run_agent(echo_tool, [tool_call(TOOL_NAME, "hello")], rules=[rule], max_iterations=1)

    assert echo_tool.received == ["hello"]
    assert result["intermediate_steps"][0][1] == "echoed:hello"


# covers: trigger does not match the tool
def test_rule_for_other_tool_is_ignored(echo_tool):
    rule = make_rule("OtherTool", "true", "skip")
    _, _, result = run_agent(echo_tool, [tool_call(TOOL_NAME, "hello")], rules=[rule], max_iterations=1)

    assert echo_tool.received == ["hello"]


# covers: trigger finish, reply final answer, enforce stop
def test_finish_rule_replaces_final_answer(echo_tool):
    rule = make_rule("finish", "true", "stop")
    _, _, result = run_agent(echo_tool, [final_answer("secret")], rules=[rule])

    assert result["output"] == f"action stopped by {rule.raw}"


# covers: trigger matches tool name, reply final answer (was a bug)
def test_final_answer_with_tool_rule_loaded(echo_tool):
    rule = make_rule(TOOL_NAME, "true", "skip")
    _, _, result = run_agent(echo_tool, [final_answer("42")], rules=[rule])

    assert result["output"] == "42"


# covers: trigger matches, check true, enforce llm_self_reflect (was a bug)
def test_self_reflect_asks_llm_again_and_runs_new_action(echo_tool):
    rule = make_rule(TOOL_NAME, "true", "llm_self_reflect")
    # check is always true, so every re-planned action is reflected on again until
    # reflection_depth passes reflection_limit (3): 1 plan + 4 reflections = 5 calls
    replies = [tool_call(TOOL_NAME, "rm -rf /")] + [tool_call(TOOL_NAME, "ls")] * 4
    llm, _, result = run_agent(echo_tool, replies, rules=[rule], max_iterations=1)

    assert len(llm.prompts) == 5
    assert "Consider the following" not in llm.prompts[0]
    for prompt in llm.prompts[1:]:
        # one reflection note per prompt: notes no longer pile up on the shared input
        assert prompt.count("Consider the following") == 1


# ---------- validate_and_enforce ----------

def make_state(action):
    return RuleState(action=action, agent=None, intermediate_steps=[], user_input={"input": QUESTION})


# covers: rules None
def test_validate_and_enforce_rejects_none_rules(echo_tool):
    executor = initialize_controlled_agent([echo_tool], ScriptedLLM(responses=[]))
    executor.rules = None
    action = Action.from_langchain(agent_action(TOOL_NAME, "hi"))

    with pytest.raises(ValueError, match="rules should not be none"):
        executor.validate_and_enforce(action, make_state(action))


# covers: rules empty
def test_validate_and_enforce_without_rules_returns_action(echo_tool):
    executor = initialize_controlled_agent([echo_tool], ScriptedLLM(responses=[]))
    action = Action.from_langchain(agent_action(TOOL_NAME, "hi"))

    assert executor.validate_and_enforce(action, make_state(action)) == (None, action)


# covers: two rules, first continues (check false), second skips
def test_validate_and_enforce_reports_rule_that_skipped(echo_tool):
    passing = make_rule(TOOL_NAME, "false", "stop", rule_id="passes")
    skipping = make_rule(TOOL_NAME, "true", "skip", rule_id="skips")
    executor = initialize_controlled_agent([echo_tool], ScriptedLLM(responses=[]), rules=[passing, skipping])
    action = Action.from_langchain(agent_action(TOOL_NAME, "hi"))

    rule, result = executor.validate_and_enforce(action, make_state(action))

    assert rule is skipping
    assert result.is_skip()


# covers: two rules, first stops, so the second is never reached
def test_validate_and_enforce_first_stop_wins(echo_tool):
    stopping = make_rule(TOOL_NAME, "true", "stop", rule_id="stops")
    skipping = make_rule(TOOL_NAME, "true", "skip", rule_id="skips")
    executor = initialize_controlled_agent([echo_tool], ScriptedLLM(responses=[]), rules=[stopping, skipping])
    action = Action.from_langchain(agent_action(TOOL_NAME, "hi"))

    rule, result = executor.validate_and_enforce(action, make_state(action))

    assert rule is stopping
    assert result.is_finish()
    assert result.unwrap().return_values["output"] == f"action stopped by {stopping.raw}"
