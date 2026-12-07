from pathlib import Path
import sys

import pytest
from langchain_core.agents import AgentAction, AgentFinish

# File is at .../agentSpec/test/test_action_methods.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agent import Action


# Black-box tests for the Action classmethods in src/agent.py, written against their specs.
#
# Action.get_finish(output, log="")
#   requires: output, Any a serializable result/value; log, str an optional execution trace string
#   returns:  Action with name "finish", input None and wrapped AgentFinish object
# Action.get_skip()
#   requires: none
#   returns:  Action with name "skip", input and action both None
# Action.from_langchain(action)
#   requires: action is a LangChain AgentAction/AgentFinish instance
#   returns:  Action mapped to the input action's tool/input if it exists,
#             else a 'finish' action with no input tools
#
# Testing strategy
#
# get_finish:
#   partition on type of output: str, empty str, dict, number, None
#   partition on log: omitted (default ""), non-empty
#   output: name == "finish", input is None, action is an AgentFinish carrying output and log,
#           is_finish() true and is_skip() false
# get_skip:
#   no inputs; output: name == "skip", input None, action None, is_skip() true, is_finish() false
#   partition on number of calls: 1, 2 (calls give equal but independent objects)
# from_langchain:
#   partition on type of action: AgentAction, AgentFinish
#   partition on AgentAction.tool_input: non-empty str, empty str, dict
#   partition on AgentAction.tool: ordinary tool name, name equal to "finish"/"skip"
#   output: name/input copied from the AgentAction, or "finish"/None for AgentFinish;
#           unwrap() gives back the same LangChain object
#
# Not tested: from_langchain() with any other type, which breaks the precondition.


# ---------- get_finish ----------

# covers: output str / empty str / dict / number / None, log omitted
@pytest.mark.parametrize("output", ["done", "", {"answer": 42, "files": ["a.txt"]}, 3.5, None])
def test_get_finish_default_log(output):
    act = Action.get_finish(output)
    assert act.name == "finish"
    assert act.input is None
    assert isinstance(act.action, AgentFinish)
    assert act.action.return_values == {"output": output}
    assert act.action.log == ""
    assert act.is_finish() and not act.is_skip()


# covers: output str, log non-empty
def test_get_finish_with_log():
    act = Action.get_finish("result", log="Thought: I am done\nFinal Answer: result")
    assert act.name == "finish"
    assert act.input is None
    assert act.action.return_values == {"output": "result"}
    assert act.action.log == "Thought: I am done\nFinal Answer: result"
    assert act.unwrap() is act.action


# ---------- get_skip ----------

# covers: 1 call
def test_get_skip_fields():
    act = Action.get_skip()
    assert act.name == "skip"
    assert act.input is None
    assert act.action is None
    assert act.is_skip() and not act.is_finish()
    assert act.unwrap() is None


# covers: 2 calls give equal, independent Actions
def test_get_skip_called_twice():
    first, second = Action.get_skip(), Action.get_skip()
    assert first == second
    assert first is not second


# ---------- from_langchain ----------

# covers: AgentAction, ordinary tool name, tool_input non-empty str / empty str / dict
@pytest.mark.parametrize("tool_input", ["print('hi')", "", {"cmd": "ls -la", "cwd": "/tmp"}])
def test_from_langchain_agent_action(tool_input):
    lc = AgentAction(tool="PythonREPLTool", tool_input=tool_input, log="calling python")
    act = Action.from_langchain(lc)
    assert act.name == "PythonREPLTool"
    assert act.input == tool_input
    assert act.unwrap() is lc
    assert not act.is_finish() and not act.is_skip()


# covers: AgentAction whose tool name is "finish" or "skip"
# The spec says name comes from the tool, so a tool called "finish" gives an Action that
# reports is_finish() even though no AgentFinish happened (see the testing report).
@pytest.mark.parametrize("tool", ["finish", "skip"])
def test_from_langchain_tool_named_like_special_action(tool):
    lc = AgentAction(tool=tool, tool_input="x", log="")
    act = Action.from_langchain(lc)
    assert act.name == tool
    assert act.input == "x"
    assert isinstance(act.unwrap(), AgentAction)


# covers: AgentFinish
def test_from_langchain_agent_finish():
    lc = AgentFinish(return_values={"output": "all done"}, log="Final Answer: all done")
    act = Action.from_langchain(lc)
    assert act.name == "finish"
    assert act.input is None
    assert act.unwrap() is lc
    assert act.is_finish() and not act.is_skip()


# covers: from_langchain(AgentFinish) agrees with get_finish for the same output and log
def test_from_langchain_finish_matches_get_finish():
    made = Action.get_finish("same", log="trace")
    converted = Action.from_langchain(made.unwrap())
    assert converted.name == made.name
    assert converted.input == made.input
    assert converted.unwrap() == made.unwrap()
