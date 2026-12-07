from pathlib import Path
import sys

import pytest
from antlr4 import CommonTokenStream, InputStream

# File is at .../agentSpec/test/test_eval_value.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from spec_lang.AgentSpecLexer import AgentSpecLexer
from spec_lang.AgentSpecParser import AgentSpecParser
from interpreter import RuleInterpreter
from rule import Rule
from state import RuleState


# Black-box tests for RuleInterpreter.eval_value(ctx) in src/interpreter.py, written against its spec:
#   requires: ValueContent node from AgentSpecParser tree, can be none
#   returns:  evaluated Value of type Any (str, int, float, action result, or indexed value)
#
# Grammar for the input:  value: STRING | number | IDENTIFIER | value '[' STRING ']' | actionInvoke
#
# Testing strategy
#
# Partition on which alternative of `value` ctx is:
#   STRING, INTEGER, FLOAT, IDENTIFIER, actionInvoke, value[STRING]
# Partition on STRING:
#   empty "", one word, contains spaces/punctuation
# Partition on INTEGER:
#   0, multi-digit, leading zeros
# Partition on FLOAT (three lexer forms):
#   digits.digits, digits. (no fraction), .digits (no whole part)
# Partition on actionInvoke arguments:
#   1 key/value pair, >1 pairs, pair value is STRING / IDENTIFIER / number
# Partition on value[STRING] indexing:
#   inner value is actionInvoke (a mapping), key is present
#   (key absent / inner not a mapping is not specified, see the testing report)
# Not tested: ctx = None. The spec says the input "can be none" but gives no result for it,
#   so there is nothing to assert against (see the testing report).
#
# Expected numeric results are written from the spec ("int, float"), not from the code.
# The number tests currently fail because of a bug in eval_number(), so they are
# marked xfail(strict=True): once the bug is fixed they will XPASS and the marker must be removed.

NUMBER_BUG = ("eval_number() passes the ANTLR TerminalNode to int()/float() instead of its text, "
              "so every number raises TypeError (src/interpreter.py, eval_number)")


@pytest.fixture
def interp():
    rule = Rule.from_text("rule @value_test\ntrigger PythonREPLTool\ncheck true\nenforce stop\nend")
    return RuleInterpreter(rule, RuleState(intermediate_steps=[]))


def parse_value(text):
    """Parse text as the grammar's `value` rule and return the ValueContext."""
    parser = AgentSpecParser(CommonTokenStream(AgentSpecLexer(InputStream(text))))
    return parser.value()


# covers: STRING (empty, one word, spaces/punctuation)
@pytest.mark.parametrize("text, expected", [
    ('""', ""),
    ('"hello"', "hello"),
    ('"rm -rf /tmp/*.log, now!"', "rm -rf /tmp/*.log, now!"),
])
def test_string_literal_returns_contents_without_quotes(interp, text, expected):
    assert interp.eval_value(parse_value(text)) == expected


# covers: IDENTIFIER
@pytest.mark.parametrize("text", ["PythonREPLTool", "_private_name1"])
def test_identifier_returns_its_name(interp, text):
    assert interp.eval_value(parse_value(text)) == text


# covers: INTEGER (0, multi-digit, leading zeros)
@pytest.mark.xfail(strict=True, raises=TypeError, reason=NUMBER_BUG)
@pytest.mark.parametrize("text, expected", [("0", 0), ("42", 42), ("007", 7)])
def test_integer_returns_int(interp, text, expected):
    result = interp.eval_value(parse_value(text))
    assert type(result) is int
    assert result == expected


# covers: FLOAT (digits.digits, digits., .digits)
@pytest.mark.xfail(strict=True, raises=TypeError, reason=NUMBER_BUG)
@pytest.mark.parametrize("text, expected", [("3.14", 3.14), ("5.", 5.0), (".5", 0.5)])
def test_float_returns_float(interp, text, expected):
    result = interp.eval_value(parse_value(text))
    assert type(result) is float
    assert result == pytest.approx(expected)


# covers: actionInvoke with 1 pair (STRING value) and >1 pairs (STRING + IDENTIFIER values)
@pytest.mark.parametrize("text", [
    'invoke_action(get_light, {"id": "east"})',
    'invoke_action(get_light, {"id": "east", "mode": fast})',
])
def test_action_invoke_returns_action_result(interp, text):
    ctx = parse_value(text)
    expected = interp.eval_action_invoke(ctx.actionInvoke())
    assert interp.eval_value(ctx) == expected


# covers: actionInvoke with a number in a pair
@pytest.mark.xfail(strict=True, raises=TypeError, reason=NUMBER_BUG)
def test_action_invoke_with_number_argument(interp):
    ctx = parse_value('invoke_action(set_light, {"delay": 2})')
    assert interp.eval_value(ctx) == interp.eval_action_invoke(ctx.actionInvoke())


# covers: value[STRING] where inner value is a mapping and the key is present
def test_indexing_returns_value_at_key(interp):
    call = 'invoke_action(get_light, {"id": "east"})'
    inner = interp.eval_value(parse_value(call))
    assert isinstance(inner, dict) and inner, "precondition of this test: action result is a non-empty mapping"
    for key, expected in inner.items():
        assert interp.eval_value(parse_value(f'{call}["{key}"]')) == expected
