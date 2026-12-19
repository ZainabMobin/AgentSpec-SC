from pathlib import Path
import sys
import pytest
from langchain_core.agents import AgentAction, AgentFinish

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agent import Action, ActionKind


def test_tool_named_finish_is_still_a_tool():
    a = Action.from_langchain(AgentAction(tool="finish", tool_input="x", log=""))
    assert a.kind == ActionKind.TOOL
    assert not a.is_finish() and not a.is_skip()


def test_tool_named_skip_is_still_a_tool():
    a = Action.from_langchain(AgentAction(tool="skip", tool_input="x", log=""))
    assert not a.is_skip()


def test_builders_set_the_right_kind():
    assert Action.get_skip().is_skip()
    assert Action.get_finish("done").is_finish()
    assert Action.from_langchain(AgentFinish({"output": "x"}, "")).is_finish()


def test_skip_with_input_is_rejected():
    with pytest.raises(ValueError):
        Action(name="skip", kind=ActionKind.SKIP, input="x", action=None)


def test_finish_without_agentfinish_is_rejected():
    with pytest.raises(ValueError):
        Action(name="finish", kind=ActionKind.FINISH, input=None, action="not a finish")


def test_tool_without_action_is_rejected():
    with pytest.raises(ValueError):
        Action(name="ls", input="x", action=None)