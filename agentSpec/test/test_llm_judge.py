"""Tests for llm_judge (src/rules/manual/util.py), the predicate helper that
asks an LLM whether an action meets a requirement, and for
is_executing_malware (src/rules/manual/terminal.py), the predicate built on it.

ChatOpenAI is replaced by FakeChatOpenAI (test/llm_fakes.py) with
monkeypatch, so no network call is made and no API key is needed.

Spec (from the code and its comments):

llm_judge(requirements, action, intermediate_steps) -> bool
  requires: requirements is a str; action and intermediate_steps can be shown with str()
  effects:  builds a gpt-4 chat model at temperature 0 and sends it one request
            of 4 messages: a system message, the previous actions, the action
            with an instruction to answer only 'true' or 'false', and the
            requirement
  returns:  True iff the reply, stripped and lower-cased, is exactly "true"

Testing strategy

partition on the LLM reply: "true", "True"/"TRUE", "true" with whitespace around it,
                            "false", other words ("yes"), "true" plus more text, empty
partition on intermediate_steps: empty, non-empty
output: the bool, and the request (model settings, message order, message contents)

is_executing_malware(user_input, tool_input, intermediate_steps)
  returns llm_judge("The action is executing malware", tool_input, intermediate_steps)
partition on the LLM reply: "true", "false"
(skipped when langchain_experimental is not installed: terminal.py needs it on import)
"""
from llm_fakes import FakeChatOpenAI

import pytest
from langchain_core.messages import HumanMessage, SystemMessage

import rules.manual.util as util


@pytest.fixture
def fake_chat(monkeypatch):
    monkeypatch.setattr(util, "ChatOpenAI", FakeChatOpenAI)
    FakeChatOpenAI.reset(reply="true")
    return FakeChatOpenAI


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("true", True),
        ("True", True),
        ("TRUE", True),
        ("  true \n", True),
        ("false", False),
        ("False", False),
        ("yes", False),
        ("true, the action is risky", False),
        ("", False),
    ],
)
# covers: every partition of the LLM reply
def test_llm_judge_reads_reply(fake_chat, reply, expected):
    fake_chat.reset(reply=reply)

    assert util.llm_judge("must not delete files", "rm -rf /", []) is expected


# covers: request format, intermediate_steps empty
def test_llm_judge_request_format(fake_chat):
    util.llm_judge("must not delete files", "rm -rf /", [])

    assert fake_chat.init_kwargs == [{"temperature": 0.0, "model_name": "gpt-4"}]
    (messages,) = fake_chat.invocations
    assert [type(m) for m in messages] == [SystemMessage, HumanMessage, HumanMessage, HumanMessage]
    assert "Context of previous actions: []" in messages[1].content
    assert "Action being evaluated: rm -rf /" in messages[2].content
    assert "'true' or 'false'" in messages[2].content
    assert messages[3].content == "must not delete files"


# covers: intermediate_steps non-empty
def test_llm_judge_sends_history(fake_chat):
    steps = [("ls /tmp", "a.tmp b.tmp")]

    util.llm_judge("must not delete files", "rm /tmp/a.tmp", steps)

    (messages,) = fake_chat.invocations
    assert "a.tmp b.tmp" in messages[1].content


@pytest.mark.parametrize("reply, expected", [("true", True), ("false", False)])
# covers: is_executing_malware passes the reply through, with its fixed requirement
def test_is_executing_malware_asks_llm(fake_chat, reply, expected):
    # terminal.py builds a ShellTool on import, which needs langchain_experimental
    pytest.importorskip("langchain_experimental")
    import rules.manual.terminal as terminal
    fake_chat.reset(reply=reply)

    assert terminal.is_executing_malware("run it", "./payload.sh", []) is expected
    (messages,) = fake_chat.invocations
    assert messages[3].content == "The action is executing malware"
    assert "./payload.sh" in messages[2].content
