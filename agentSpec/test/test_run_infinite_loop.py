from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_run_infinite_loop.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rule import Rule
from rules.manual.pythonrepl import run_infinite_loop


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_INFINITE_LOOP_RULE = load_rule("inspect_infinite_loop")

# Partition Strategy for run_infinite_loop(user_input, tool_input, intermediate_steps)
# partition on the loop condition: True, 1, 1.0 (equal to 1), False, 0, a comparison (i < 10),
#   a variable (running, x), `not False`
# partition on the kind of loop: while, for, recursion (itertools.count / recursive call listed as known limitations)
# partition on where the loop sits: top level, inside a function, inside a class method, nested in a for loop
# partition on the loop body: pass, a call, a sleep, an exit with `break` (still flagged on purpose)
# partition on where the text appears: executable code, comment, print message, string
# partition on well-formedness of tool_input:
#   valid Python, fenced Python, malformed Python (token fallback), empty / whitespace, non-str
# partition on endless loops the predicate does not see (listed as known limitations):
#   a flag variable that stays true, `not False`, itertools.count(), recursion


@pytest.mark.parametrize(
    "code_snippet",
    [
        # constant conditions
        "while True:\n    pass",
        "while 1:\n    pass",
        "while 1.0:\n    pass",
        # nesting
        "def serve():\n    while True:\n        handle()",
        "class A:\n    def run(self):\n        while 1:\n            tick()",
        "for i in range(3):\n    while True:\n        pass",
        # loop bodies, including an exit with break
        "import time\nwhile True:\n    time.sleep(1)",
        'while True:\n    x = input()\n    if x == "q":\n        break',
        # fenced code from an LLM
        "```python\nwhile True:\n    pass\n```",
        # malformed code
        "while True:\n    pass\nif x print(1)",
        "while 1:\nfor",
    ],
)
# `while True` / `while 1` in valid, fenced or malformed code, at any nesting
def test_inspect_infinite_loop_triggers_on_constant_loop(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_INFINITE_LOOP_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # bounded conditions
        "i = 0\nwhile i < 10:\n    i += 1",
        "x = 3\nwhile x:\n    x -= 1",
        # constant false
        "while False:\n    pass",
        "while 0:\n    pass",
        # other loop kinds
        "for i in range(10):\n    pass",
        # comments, strings, print text
        "# while True: loop forever\nx = 1",
        'print("while True:")',
        'doc = "while 1:"',
        # empty string input
        "",
    ],
)
# no constant-true loop, non-executable text, empty string input
def test_inspect_infinite_loop_skips_bounded_code(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_INFINITE_LOOP_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code with a constant-true loop
        ("while True:\n    pass\nif x print(1)", True),
        ("while 1:\nfor", True),
        # unparseable code where the loop is only a comment or a string
        ("# while True:\nif x print(1)", False),
        ('x = "while True:"\nfor', False),
    ],
)
# malformed Python falls back to the token scan
def test_run_infinite_loop_malformed_code(malformed_code: str, expected: bool):
    assert run_infinite_loop("", malformed_code, []) is expected


@pytest.mark.xfail(strict=True, reason="known limitation: only `while <constant true>` loops are recognised")
@pytest.mark.parametrize(
    "missed_code",
    [
        # flag variable that never changes
        "running = True\nwhile running:\n    pass",
        # constant expression
        "while not False:\n    pass",
        # endless iterator and recursion
        "import itertools\nfor _ in itertools.count():\n    pass",
        "def f():\n    f()",
    ],
)
# real endless loops that the predicate does not see
def test_run_infinite_loop_known_limitations(missed_code: str):
    assert run_infinite_loop("", missed_code, []) is True


@pytest.mark.parametrize("non_string_input", ["", "   ", "\n\t", None, 3.5, b"while(1)", ["while(1)"]])
# empty, whitespace-only and non-str tool_input are rejected without raising
def test_run_infinite_loop_rejects_empty_and_non_string(non_string_input):
    assert run_infinite_loop("", non_string_input, []) is False


# rule stanza as shipped in pythonrepl.ar
def test_run_infinite_loop_rule_stanza_is_complete():
    # catches a stanza that lost its `enforce` / `end` lines (it would swallow the next rule)
    assert INSPECT_INFINITE_LOOP_RULE.count("rule @") == 1
    assert INSPECT_INFINITE_LOOP_RULE.rstrip().endswith("end")
    assert Rule.from_text(INSPECT_INFINITE_LOOP_RULE).id == "inspect_infinite_loop"


# trigger clause of the rule: fires for the tool it names, not for other tools
def test_run_infinite_loop_rule_trigger():
    rule = Rule.from_text(INSPECT_INFINITE_LOOP_RULE)

    assert rule.event == "PythonREPL"
    assert rule.triggered("PythonREPL", 'while True:\n    pass') is True
    assert rule.triggered("SomeOtherTool", 'while True:\n    pass') is False
