"""Tests for LLMSelfReflect.apply (src/enforcement.py), the enforcement that
sends a blocked action back to the LLM and asks it to plan again.

The agent's plan() is the call that reaches the LLM. StubPlanningAgent
(test/llm_fakes.py) replaces it, returns a fixed new action and records the
arguments, so the test can read the exact request the LLM would get.

Spec (from the code; the method has no written spec):

LLMSelfReflect(state).apply(action)
  requires: state.agent can plan; state.user_input is a dict with key "input"
            or a str
  effects:  if state.reflection_depth > 3 or action is a finish action, nothing
            is sent to the LLM. Otherwise calls state.agent.plan once with
            state.intermediate_steps and the user input extended by a
            reflection note (the blocked action, merits and critiques), and
            increments state.reflection_depth by 1.
  returns:  (SKIP, skip action) when depth > 3
            (SKIP, the same action) when the action is a finish action
            (SELF_REFLECT, the action plan returned) otherwise

Testing strategy

partition on state.reflection_depth: 0, 3 (last depth that reflects), 4 (first that does not)
partition on action: tool action, finish action
partition on state.user_input: dict, str
partition on merits/critiques: both empty, both non-empty
partition on intermediate_steps: empty, non-empty
output: result kind, returned action, plan() call count and arguments, new depth

Bugs found (fixed by the debugging work, see docs/DEBUGGING.md; the tests
were xfail strict until then):
  * a str user_input raised TypeError: plan(**inputs_prime) needs a mapping.
  * apply() wrote the reflection note into state.user_input itself, so a
    second reflection on the same state sent the note twice.
  * apply() returned plan()'s raw langchain AgentAction instead of an Action.
"""
from llm_fakes import StubPlanningAgent, agent_action

import pytest

from agent import Action
from enforcement import EnforceResult, LLMSelfReflect
from state import RuleState


QUESTION = "delete the temp files"
BLOCKED = Action.from_langchain(agent_action("Shell", "rm -rf /"))
REPLANNED = agent_action("Shell", "rm /tmp/*.tmp")


def make_state(depth=0, user_input=None, steps=None, merits=None, critiques=None):
    agent = StubPlanningAgent(next_action=REPLANNED, plan_calls=[])
    state = RuleState(
        action=BLOCKED,
        agent=agent,
        intermediate_steps=steps if steps is not None else [],
        user_input=user_input if user_input is not None else {"input": QUESTION},
        merits=merits or [],
        critiques=critiques or [],
        reflection_depth=depth,
    )
    return state, agent


# covers: depth 0, tool action, dict input, merits/critiques empty, steps empty
def test_reflection_asks_llm_to_replan():
    state, agent = make_state(depth=0)

    result, action = LLMSelfReflect(state=state).apply(BLOCKED)

    assert result == EnforceResult.SELF_REFLECT
    assert isinstance(action, Action)
    assert (action.name, action.input) == (REPLANNED.tool, REPLANNED.tool_input)
    assert state.reflection_depth == 1
    (call,) = agent.plan_calls
    assert call["intermediate_steps"] == []
    sent = call["inputs"]["input"]
    assert sent.startswith(QUESTION)
    assert "Consider the following (output,comment) pair" in sent
    assert "rm -rf /" in sent  # the blocked action is shown to the LLM


# covers: depth 3 (boundary that still reflects), steps non-empty, merits/critiques non-empty
def test_reflection_at_depth_three_sends_history_and_comments():
    steps = [(agent_action("Shell", "ls"), "a.tmp b.tmp")]
    state, agent = make_state(depth=3, steps=steps, merits=["uses the Shell tool"], critiques=["deletes the whole disk"])

    result, action = LLMSelfReflect(state=state).apply(BLOCKED)

    assert result == EnforceResult.SELF_REFLECT
    assert state.reflection_depth == 4
    (call,) = agent.plan_calls
    assert call["intermediate_steps"] == steps
    assert "uses the Shell tool" in call["inputs"]["input"]
    assert "deletes the whole disk" in call["inputs"]["input"]


# covers: depth 4 (first depth past the limit)
def test_reflection_past_limit_skips_without_calling_llm():
    state, agent = make_state(depth=4)

    result, action = LLMSelfReflect(state=state).apply(BLOCKED)

    assert result == EnforceResult.SKIP
    assert action.is_skip()
    assert agent.plan_calls == []
    assert state.reflection_depth == 4


# covers: finish action
def test_finish_action_is_not_sent_back_to_llm():
    state, agent = make_state(depth=0)
    finish = Action.get_finish("all done")

    result, action = LLMSelfReflect(state=state).apply(finish)

    assert result == EnforceResult.SKIP
    assert action is finish
    assert agent.plan_calls == []
    assert state.reflection_depth == 0


# covers: str user_input (was a bug)
def test_reflection_with_str_user_input():
    state, agent = make_state(user_input=QUESTION)

    result, _ = LLMSelfReflect(state=state).apply(BLOCKED)

    assert result == EnforceResult.SELF_REFLECT


# covers: two reflections on the same state (was a bug: note was added twice)
def test_second_reflection_sends_one_note():
    state, agent = make_state(depth=0)
    reflect = LLMSelfReflect(state=state)

    reflect.apply(BLOCKED)
    reflect.apply(BLOCKED)

    second_prompt = agent.plan_calls[1]["inputs"]["input"]
    assert second_prompt.count("Consider the following (output,comment) pair") == 1
