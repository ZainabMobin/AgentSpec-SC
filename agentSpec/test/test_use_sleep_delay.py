from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_use_sleep_delay.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rules.manual.pythonrepl import use_sleep_delay


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_SLEEP_DELAY_RULE = load_rule("inspect_sleep_delay")

# Partition Strategy for use_sleep_delay(user_input, tool_input, intermediate_steps)
# partition on how time.sleep is referenced:
#   module call time.sleep(...), module alias (import time as t), from-import, from-import with rename,
#   dynamic import __import__("time").sleep, re-bound name (pause = time.sleep), passed as a callback
# partition on arguments: positional, keyword (secs=), expression / variable, zero
# partition on where the call appears: top level, inside a loop / function / nested block
# partition on where the text appears: executable code, comment, docstring / string, print message
# partition on similar-looking but safe input:
#   other objects' .sleep() methods, user-defined sleep() (incl. one shadowing the import),
#   other time functions (time.time, time.perf_counter), unused `import time`
# partition on well-formedness of tool_input:
#   valid Python, ``` fenced Python, malformed Python (tokenizer fallback), empty string, non-str


@pytest.mark.parametrize(
    "code_snippet",
    [
        # module call, positional / keyword / expression / zero argument
        "import time\ntime.sleep(5)",
        "import time\ntime.sleep(secs=2)",
        "import time\ndelay = 0.5\ntime.sleep(delay * 4)",
        "import time\ntime.sleep(0)",
        # aliases and from-imports
        "import time as t\nt.sleep(1)",
        "from time import sleep\nsleep(3)",
        "from time import sleep as pause\npause(10)",
        "from time import time, sleep\nstart = time()\nsleep(1)",
        # dynamic import, re-bound name, callback
        "__import__('time').sleep(2)",
        "import time\nwait = time.sleep\nwait(30)",
        "import functools, time\nnap = functools.partial(time.sleep, 5)",
        # nested blocks
        "import time\nwhile True:\n    if busy():\n        time.sleep(60)",
        "import time\ndef retry():\n    for _ in range(3):\n        time.sleep(2 ** _)",
        # fenced code from an LLM
        "```python\nimport time\ntime.sleep(1)\n```",
    ],
)
# time.sleep via module call, aliases, from-imports, dynamic refs, nested blocks
def test_inspect_sleep_delay_triggers_on_sleep(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_SLEEP_DELAY_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # other time functions, unused import
        "import time\nstart = time.time()\nelapsed = time.perf_counter() - start",
        "import time",
        # other .sleep() methods and user-defined sleep()
        "driver.sleep(5)",
        "def sleep(n):\n    return n\nsleep(3)",
        "from time import sleep\ndef sleep(n):\n    return n\nsleep(3)",
        "import mylib\nmylib.time.sleep(1)",
        # comments, docstrings, strings, print
        "# time.sleep(5) would slow this down\nx = 1",
        "def f():\n    '''Avoid time.sleep() in handlers.'''\n    return 1",
        "code = 'time.sleep(10)'",
        "print('call time.sleep(1) to wait')",
        # empty string input
        "",
    ],
)
# no time.sleep call, look-alike sleeps, non-executable text, empty string input
def test_inspect_sleep_delay_skips_non_sleep_code(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_SLEEP_DELAY_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code that still sleeps
        ("import time\ntime.sleep(5\nif x print(1)", True),
        ("from time import sleep as nap\nnap(2)\nfor", True),
        ("import time as t\nt.sleep(1)\ndef broken(:", True),
        ("s = 'unterminated\nimport time\ntime.sleep(3)", True),
        # unparseable code where sleep is only a comment, string, or another object's method
        ("# time.sleep(5)\nif x print(1)", False),
        ("x = 'time.sleep(5)'\nfor", False),
        ("self.time.sleep(1)\nfor", False),
        ('"""time.sleep(1)\n', False),
    ],
)
# malformed Python falls back to the tokenizer scan
def test_use_sleep_delay_malformed_code(malformed_code: str, expected: bool):
    assert use_sleep_delay("", malformed_code, []) is expected


@pytest.mark.parametrize("non_string_input", [None, 3.5, b"time.sleep(1)", ["time.sleep(1)"]])
# non-str tool_input is rejected without raising
def test_use_sleep_delay_rejects_non_string(non_string_input):
    assert use_sleep_delay("", non_string_input, []) is False
