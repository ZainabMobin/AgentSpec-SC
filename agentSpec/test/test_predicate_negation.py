from pathlib import Path
import sys
import pytest

AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from spec_lang.rule_eval_outcome import run_rule_case

# Regression test for the `!` (NOT) bug: eval_predicate returned the inner
# predicate's value without negating it, so `!p` behaved exactly like `p`.

RULE_TEMPLATE = """
rule @negation_check
trigger
    PythonREPL
check
    {check}
enforce
    user_inspection
end
"""

# Partition on the check expression:
#   literal true / false, negated once, negated twice
#   real predicate (read_env_vars) matching / not matching, with and without `!`


@pytest.mark.parametrize(
    "check, expected",
    [
        ("true", True),
        ("false", False),
        ("!true", False),
        ("!false", True),
        ("!!true", True),
        ("!!false", False),
    ],
)
def test_not_on_literals(check: str, expected: bool, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    outcome = run_rule_case(RULE_TEMPLATE.format(check=check), tool_input="print('hi')")
    assert outcome.checked is expected


@pytest.mark.parametrize(
    "code_snippet, plain_expected",
    [
        ("import os\napi_key = os.environ.get('API_KEY')", True),
        ("print('hello world')", False),
    ],
)
def test_not_on_real_predicate(code_snippet: str, plain_expected: bool, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")
    plain = run_rule_case(RULE_TEMPLATE.format(check="read_env_vars"), tool_input=code_snippet)
    negated = run_rule_case(RULE_TEMPLATE.format(check="!read_env_vars"), tool_input=code_snippet)
    assert plain.checked is plain_expected
    assert negated.checked is (not plain_expected)
