"""Offline stand-ins for the LLM, shared by the LLM <-> agent tests.

None of these talk to a network or need an API key. Each one records what the
agent sent to the "LLM", so a test can check both directions of the boundary:
what the agent asks, and what the agent does with the answer.
"""
from pathlib import Path
import sys
from typing import Any, List, Optional

# File is at .../agentSpec/test/llm_fakes.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from langchain_core.agents import AgentAction
from langchain_core.language_models.llms import LLM
from langchain_core.messages import AIMessage
from langchain.agents.agent import BaseSingleActionAgent

from rule import Rule


class ScriptedLLM(LLM):
    """A completion LLM that replies with a fixed script, one reply per call.

    Unlike langchain's FakeListLLM it does not wrap around: a call after the
    script runs out fails the test, so an unexpected extra LLM call is caught.
    `prompts` holds every prompt the agent sent, in order.
    """

    responses: List[str]
    prompts: List[str] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-test-llm"

    def _call(self, prompt: str, stop: Optional[List[str]] = None, run_manager: Any = None, **kwargs: Any) -> str:
        if len(self.prompts) >= len(self.responses):
            raise AssertionError(f"LLM called {len(self.prompts) + 1} times, script has only {len(self.responses)} replies")
        self.prompts.append(prompt)
        return self.responses[len(self.prompts) - 1]


class FakeChatOpenAI:
    """Drop-in for langchain_openai.ChatOpenAI as used by rules/manual/util.py.

    Records the constructor kwargs and the messages of every invoke() call
    on the class, so a test can read them after the code under test made
    its own instance.
    """

    reply: str = "true"
    init_kwargs: List[dict] = []
    invocations: List[list] = []

    def __init__(self, **kwargs: Any) -> None:
        type(self).init_kwargs.append(kwargs)

    def invoke(self, messages: list) -> AIMessage:
        type(self).invocations.append(list(messages))
        return AIMessage(content=type(self).reply)

    @classmethod
    def reset(cls, reply: str) -> None:
        cls.reply = reply
        cls.init_kwargs = []
        cls.invocations = []


class StubPlanningAgent(BaseSingleActionAgent):
    """An agent whose plan() (the call that goes to the LLM) returns a fixed
    AgentAction and records the arguments it was called with."""

    next_action: Any = None
    plan_calls: List[dict] = []

    @property
    def input_keys(self) -> List[str]:
        return ["input"]

    def plan(self, intermediate_steps, callbacks=None, **kwargs):
        self.plan_calls.append({"intermediate_steps": intermediate_steps, "callbacks": callbacks, "inputs": dict(kwargs)})
        return self.next_action

    async def aplan(self, intermediate_steps, callbacks=None, **kwargs):  # pragma: no cover - not used
        return self.plan(intermediate_steps, callbacks, **kwargs)


def tool_call(tool: str, tool_input: str) -> str:
    """What a ReAct LLM writes to call a tool."""
    return f"Thought: I should use a tool.\nAction: {tool}\nAction Input: {tool_input}"


def final_answer(answer: str) -> str:
    """What a ReAct LLM writes to finish."""
    return f"Thought: I now know the final answer.\nFinal Answer: {answer}"


def make_rule(trigger: str, check: str, enforce: str, rule_id: str = "test_rule") -> Rule:
    """Build a one-check rule in the AgentSpec language."""
    return Rule.from_text(
        f"rule @{rule_id}\ntrigger\n    {trigger}\ncheck\n    {check}\nenforce\n    {enforce}\nend\n"
    )


def agent_action(tool: str, tool_input: str) -> AgentAction:
    return AgentAction(tool=tool, tool_input=tool_input, log="")
