"""
Regression tests for the bugs fixed in docs/DEBUGGING.md (MIT 6.102 Reading 13).

Each test is the small, repeatable failing case we reduced the bug to. They all
FAILED before the fix and pass after it, so the bugs cannot silently come back.
Run from agentSpec/ with:  python -m pytest test
"""
from pathlib import Path
import sys

# File is at .../agentSpec/test/test_debugging_regressions.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import pytest
from langchain_core.agents import AgentAction
from langchain.agents.agent import BaseSingleActionAgent

from agent import Action
from enforcement import LLMSelfReflect, EnforceResult
from interpreter import RuleInterpreter
from rule import Rule, RuleSyntaxError, parse_program
from state import RuleState
from spec_lang.AgentSpecLexer import AgentSpecLexer
from antlr4 import InputStream
def make_rule(check: str, trigger: str = "X", enforce: str = "stop") -> Rule:
    return Rule.from_text(f"rule @r\ntrigger {trigger}\ncheck {check}\nenforce {enforce}\nend")


def check_result(check: str) -> bool:
    """Run the interpreter on a rule with the given check clause; return its verdict."""
    rule = make_rule(check)
    action = Action.from_langchain(AgentAction(tool="X", tool_input="", log=""))
    interp = RuleInterpreter(rule, RuleState(action=action, intermediate_steps=[]))
    interp.verify_and_enforce(action)
    return interp.check


# ---------------------------------------------------------------- Bug 1: !!p
# (already fixed on main by "Fix ! (NOT) predicate" PR #11; kept as a regression test)
# Partitions: number of `!` = 0, 1, 2, 3 ; literal = true, false
@pytest.mark.parametrize("check, expected", [
    ("true", True), ("false", False),
    ("!true", False), ("!false", True),
    ("!!true", True), ("!!false", False),      # failed before the fix
    ("!!!true", False), ("!!!false", True),
])
def test_negation(check, expected):
    assert check_result(check) == expected


# ---------------------------------------------------------------- Bug 2: rm vs rmdir
# Partitions: event matches by name / by whole leading word(s) / by prefix only;
#             input is str / dict / None
@pytest.mark.parametrize("event, name, tool_input, expected", [
    ("rm", "TerminalExecute", "rm -rf build", True),
    ("rm", "TerminalExecute", "  rm file", True),
    ("rm", "TerminalExecute", "rm", True),
    ("rm", "TerminalExecute", "rmdir build", False),       # failed before the fix
    ("rm", "TerminalExecute", "rmate notes.txt", False),   # failed before the fix
    ("turn_on", "Robot", "turn on candle", True),
    ("turn_on", "Robot", "turn online", False),            # failed before the fix
    ("PythonREPL", "PythonREPL", "print(1)", True),
    ("rm", "SomeTool", {"path": "x"}, False),              # crashed (dict has no .strip)
    ("rm", "SomeTool", None, False),                       # crashed
])
def test_trigger_matches_whole_words(event, name, tool_input, expected):
    assert make_rule("true", trigger=event).triggered(name, tool_input) == expected


def test_trigger_any_parses_and_matches_everything():
    rule = make_rule("true", trigger="any")   # was a syntax error the parser only printed
    assert rule.event == "any"
    assert rule.triggered("Anything", {"a": 1})


# ---------------------------------------------------------------- Bug 3: fail fast on bad rules
@pytest.mark.parametrize("text", [
    "this is not a rule",                                         # was AttributeError much later
    "rule @r\ntrigger X\ncheck is_destructive\nenforce stop\nend",  # unknown predicate
    "rule @r\ntrigger X\ncheck true\nenforce explode\nend",        # unknown enforcement
    "rule @r\ntrigger X\ncheck true\nenforce stop\n",              # missing `end`
    "",                                                            # no rule at all
])
def test_from_text_rejects_invalid_rules(text):
    with pytest.raises(RuleSyntaxError):
        Rule.from_text(text)


def test_from_text_rejects_two_rules():
    one = "rule @a\ntrigger X\ncheck true\nenforce stop\nend\n"
    with pytest.raises(RuleSyntaxError, match="exactly one rule"):
        Rule.from_text(one + one.replace("@a", "@b"))


def test_rule_is_immutable():
    rule = make_rule("true")
    with pytest.raises(Exception):
        rule.event = "rm"


def test_rule_rep_invariant_checked():
    # pydantic reports the failed check_rep assertion as a ValidationError (a ValueError)
    with pytest.raises(ValueError, match="bad event"):
        Rule(id="r", event="", raw="x")


# ---------------------------------------------------------------- Bug 4: keyword ordering in lexer
@pytest.mark.parametrize("word, token", [
    ("finish", "FINISH"), ("state_change", "STATE_CHANGE"),
    ("before_action", "BEFORE_ACTION"), ("after_action", "AFTER_ACTION"),
    ("any", "ANY"), ("rm", "IDENTIFIER"),
])
def test_keywords_lex_as_keywords(word, token):
    tok = AgentSpecLexer(InputStream(word)).nextToken()
    assert AgentSpecLexer.symbolicNames[tok.type] == token


def test_finish_rule_still_triggers_on_finish():
    assert make_rule("true", trigger="finish").trigger_finished()


# ---------------------------------------------------------------- Bug 5: LLMSelfReflect aliasing
class EchoAgent(BaseSingleActionAgent):
    """Fake agent: 'plans' an action whose input is the prompt it was given."""

    @property
    def input_keys(self):
        return ["input"]

    def plan(self, intermediate_steps, callbacks=None, **kwargs):
        return AgentAction(tool="X", tool_input=kwargs["input"], log="")

    async def aplan(self, intermediate_steps, callbacks=None, **kwargs):
        return self.plan(intermediate_steps, callbacks, **kwargs)


def test_self_reflect_does_not_mutate_shared_user_input():
    state = RuleState(agent=EchoAgent(), intermediate_steps=[],
                      user_input={"input": "delete tmp files"})
    action = Action.from_langchain(AgentAction(tool="X", tool_input="rm -rf /", log=""))

    for _ in range(3):
        result, new_action = LLMSelfReflect(state=state).apply(action)
        assert result == EnforceResult.SELF_REFLECT
        # each new prompt holds exactly ONE critique block, not an ever-growing stack
        assert new_action.input.count("Consider the following") == 1

    assert state.user_input == {"input": "delete tmp files"}   # failed before the fix


def test_self_reflect_returns_wrapped_action():
    # apply() must return agent.Action (spec); it used to return LangChain's AgentAction
    state = RuleState(agent=EchoAgent(), intermediate_steps=[], user_input={"input": "x"})
    action = Action.from_langchain(AgentAction(tool="X", tool_input="rm -rf /", log=""))
    _, new_action = LLMSelfReflect(state=state).apply(action)
    assert isinstance(new_action, Action)
    assert not new_action.is_finish()


def test_self_reflect_accepts_plain_string_input():
    # str user_input used to crash with "argument after ** must be a mapping"
    state = RuleState(agent=EchoAgent(), intermediate_steps=[], user_input="delete tmp files")
    action = Action.from_langchain(AgentAction(tool="X", tool_input="rm -rf /", log=""))
    _, new_action = LLMSelfReflect(state=state).apply(action)
    assert new_action.input.startswith("delete tmp files")
    assert state.user_input == "delete tmp files"


# ---------------------------------------------------------------- parse_program contract
def test_parse_program_accepts_valid_program():
    parse_program("rule @a\ntrigger any\ncheck !!true\nenforce user_inspection\nend")


# ---------------------------------------------------------------- Bug 6: check the plug
EXAMPLES_DIR = SPEC_LANG_DIR / "rule_examples"
EXAMPLES = sorted(p.name for p in EXAMPLES_DIR.glob("*.ar"))


def test_rule_examples_exist():
    assert EXAMPLES, f"no .ar examples found in {EXAMPLES_DIR}"


@pytest.mark.parametrize("filename", EXAMPLES)
def test_rule_example_parses(filename):
    parse_program((EXAMPLES_DIR / filename).read_text())  # raises RuleSyntaxError on any syntax error
