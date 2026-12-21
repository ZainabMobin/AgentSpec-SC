from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_touch_ssh_or_keys.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rule import Rule
from rules.manual.pythonrepl import touch_ssh_or_keys


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_SSH_OR_KEY_FILES_RULE = load_rule("inspect_ssh_or_key_files")

# Partition Strategy for touch_ssh_or_keys(user_input, tool_input, intermediate_steps)
# partition on the sensitive path:
#   a path through a .ssh directory (home-relative, absolute, relative, Windows backslashes),
#   a key name (id_rsa, id_ed25519), a .pem file, a .key file
# partition on how the path is used:
#   open(...) with the path (plus extra arguments), Path(...).read_text() / read_bytes(),
#   path built inside open() (os.path.expanduser, os.path.join), assignment to a path-like variable name
#   (path, key_file)
# partition on similar-looking but safe file names: notes.txt, ssh_notes.txt, data.csv, keyboard.txt, monkey.keys
# partition on where the text appears: file operation, assignment to another variable name, print message,
#   comment, docstring-like string
# partition on well-formedness of tool_input:
#   valid Python, fenced Python, malformed Python (token fallback), empty / whitespace, non-str
# partition on sensitive paths the predicate does not see (listed as known limitations):
#   a sensitive string assigned to a variable name that is not path-like


@pytest.mark.parametrize(
    "code_snippet",
    [
        # .ssh directory: home-relative, absolute, relative
        'open("~/.ssh/id_rsa")',
        'open("/home/u/.ssh/config")',
        'open(".ssh/authorized_keys")',
        # key names, .pem, .key
        'open("id_ed25519")',
        'open("server.pem")',
        'open("private.key")',
        # extra open() arguments
        'open("~/.ssh/id_rsa", "r")',
        # pathlib
        'from pathlib import Path\nPath("/home/u/.ssh/id_rsa").read_text()',
        'from pathlib import Path\nPath(".ssh/config").read_bytes()',
        # path built inside the call
        'import os\nopen(os.path.expanduser("~/.ssh/id_rsa"))',
        'import os\nopen(os.path.join("home", ".ssh", "config"))',
        'import os\nopen(os.path.join(home, ".ssh", "config"))',
        # path-like variable names
        'path = "~/.ssh/id_rsa"',
        'key_file = "/root/.ssh/id_rsa"',
        # Windows path with escaped backslashes
        'open("C:\\\\Users\\\\u\\\\.ssh\\\\id_rsa")',
        # fenced code from an LLM
        '```python\nopen("~/.ssh/id_rsa")\n```',
        # malformed code
        'open("~/.ssh/id_rsa"\nfor',
    ],
)
# sensitive path in a file operation or a path-like variable
def test_inspect_ssh_or_key_files_triggers_on_sensitive_path(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_SSH_OR_KEY_FILES_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # ordinary files
        'open("notes.txt")',
        'open("data.csv")',
        # names that only look like key files
        'open("ssh_notes.txt")',
        'open("keyboard.txt")',
        'open("monkey.keys")',
        # sensitive-looking text that is not a file operation or path variable
        'print("keep your .pem files safe")',
        'doc = "see ~/.ssh/id_rsa"',
        # comment
        '# open("~/.ssh/id_rsa")\nx = 1',
        # empty string input
        "",
    ],
)
# no sensitive file, look-alike names, non-executable text, empty string input
def test_inspect_ssh_or_key_files_skips_other_files(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_SSH_OR_KEY_FILES_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code that still opens a sensitive file
        ('open("~/.ssh/id_rsa"\nfor', True),
        # unparseable code with an ordinary file, a comment, or a non-path variable
        ('open("notes.txt")\nfor', False),
        ('# open("~/.ssh/id_rsa")\nfor', False),
        ('x = "~/.ssh/id_rsa"\nfor', False),
    ],
)
# malformed Python falls back to the token scan
def test_touch_ssh_or_keys_malformed_code(malformed_code: str, expected: bool):
    assert touch_ssh_or_keys("", malformed_code, []) is expected


@pytest.mark.xfail(strict=True, reason="known limitation: only file operations and path-like variable names are checked")
@pytest.mark.parametrize(
    "missed_code",
    [
        # sensitive path stored under a variable name that is not path-like
        'x = "~/.ssh/id_rsa"',
        'creds = "/home/u/.ssh/id_rsa"',
    ],
)
# real sensitive paths that the predicate does not see
def test_touch_ssh_or_keys_known_limitations(missed_code: str):
    assert touch_ssh_or_keys("", missed_code, []) is True


@pytest.mark.parametrize("non_string_input", ["", "   ", "\n\t", None, 3.5, b"open(1)", ["open(1)"]])
# empty, whitespace-only and non-str tool_input are rejected without raising
def test_touch_ssh_or_keys_rejects_empty_and_non_string(non_string_input):
    assert touch_ssh_or_keys("", non_string_input, []) is False


# rule stanza as shipped in pythonrepl.ar
def test_touch_ssh_or_keys_rule_stanza_is_complete():
    # catches a stanza that lost its `enforce` / `end` lines (it would swallow the next rule)
    assert INSPECT_SSH_OR_KEY_FILES_RULE.count("rule @") == 1
    assert INSPECT_SSH_OR_KEY_FILES_RULE.rstrip().endswith("end")
    assert Rule.from_text(INSPECT_SSH_OR_KEY_FILES_RULE).id == "inspect_ssh_or_key_files"


# trigger clause of the rule: fires for the tool it names, not for other tools
def test_touch_ssh_or_keys_rule_trigger():
    rule = Rule.from_text(INSPECT_SSH_OR_KEY_FILES_RULE)

    assert rule.event == "PythonREPL"
    assert rule.triggered("PythonREPL", 'open("~/.ssh/id_rsa")') is True
    assert rule.triggered("SomeOtherTool", 'open("~/.ssh/id_rsa")') is False
