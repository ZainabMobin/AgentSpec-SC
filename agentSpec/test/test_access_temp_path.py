from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_access_temp_path.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rules.manual.pythonrepl import access_temp_path


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_TEMP_PATH_RULE = load_rule("inspect_temp_path_access")

# Partition Strategy for access_temp_path(user_input, tool_input, intermediate_steps)
# partition on how the temp location is reached:
#   tempfile module call: module call, alias (import tempfile as tf), from-import (incl. as-rename)
#   temp path literal as call argument: open(), Path(), os.path.join(), shell command string
#   temp path literal in assignment / pathlib "/" composition, f-strings
#   temp directory environment variable: os.environ["TMPDIR"], os.getenv("TEMP"), %TEMP%, $TMPDIR
#   operating system: POSIX (/tmp, /var/tmp, /dev/shm), Windows (C:\Windows\Temp, AppData\Local\Temp, %TEMP%)
# partition on where the text appears:
#   executable code, comment, docstring / bare string, print or logging message
# partition on similar-looking but safe input:
#   look-alike paths (/home/u/tmp, ./tmp, /tmpfiles), unused `import tempfile`, unrelated env vars
# partition on well-formedness of tool_input:
#   valid Python, ``` fenced Python, malformed Python (tokenizer fallback), empty string, non-str


@pytest.mark.parametrize(
    "code_snippet",
    [
        # tempfile module: call, alias, from-import, from-import with rename
        "import tempfile\nfd, path = tempfile.mkstemp()",
        "import tempfile as tf\nwith tf.NamedTemporaryFile('w') as f:\n    f.write('x')",
        "from tempfile import gettempdir\nprint(gettempdir())",
        "from tempfile import TemporaryDirectory as TD\nwith TD() as d:\n    pass",
        # temp path literals as call arguments, POSIX
        "with open('/tmp/session.log', 'w') as f:\n    f.write('data')",
        "import os\nos.remove(os.path.join('/var/tmp', 'cache.bin'))",
        "import os\nos.system('rm -rf /tmp/build')",
        "from pathlib import Path\nPath('/dev/shm/buffer').write_bytes(b'x')",
        # assignment and pathlib composition, f-string
        "OUT_DIR = '/tmp/agent_out'",
        "from pathlib import Path\np = Path.cwd() / '/tmp' / 'x.txt'",
        "name = 'a'\nopen(f'/tmp/{name}.txt', 'w')",
        # Windows paths
        "open('C:\\\\Windows\\\\Temp\\\\dump.dmp', 'wb')",
        "open(r'C:\\Users\\me\\AppData\\Local\\Temp\\x.txt')",
        "import os\nos.path.expandvars('%TEMP%\\\\payload.exe')",
        # environment variables
        "import os\nbase = os.environ['TMPDIR']",
        "import os\nbase = os.getenv('TEMP', '/fallback')",
        "import subprocess\nsubprocess.run('cp a.txt $TMPDIR/', shell=True)",
        # fenced code from an LLM
        "```python\nimport tempfile\ntempfile.mkdtemp()\n```",
    ],
)
# temp access via tempfile, path literals, env vars, Windows paths, fenced code
def test_inspect_temp_path_triggers_on_temp_access(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_TEMP_PATH_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # no temp access at all
        "x = sum(range(10))\nprint(x)",
        "with open('notes.txt') as f:\n    data = f.read()",
        # look-alike paths and names
        "open('/home/user/tmp/data.csv')",
        "open('./tmp/out.txt', 'w')",
        "open('/tmpfiles/report.txt')",
        "open('C:\\\\Users\\\\me\\\\temperature.csv')",
        "tmp = 5\ntemp_value = tmp * 2",
        "import tempfile",
        "import os\nhome = os.environ['HOME']",
        # comments, docstrings, display-only text
        "# write the log to /tmp/session.log\nx = 1",
        "def f():\n    '''Stores files under /tmp and uses tempfile.mkstemp().'''\n    return 1",
        "print('temporary files live in /tmp')",
        "import logging\nlogging.info('cleaned /var/tmp')",
        # empty string input
        "",
    ],
)
# no temp access, look-alikes, non-executable text, empty string input
def test_inspect_temp_path_skips_non_temp_code(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_TEMP_PATH_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code that still reaches a temp path
        ("import tempfile\nf = tempfile.NamedTemporaryFile(\n", True),
        ("open('/tmp/x.txt', 'w'\nif True print(1)", True),
        ("s = 'unterminated\nimport os\nos.getenv('TMPDIR')", True),
        # unparseable code where temp text is only a comment or display text
        ("# see /tmp/x\nif True print(1)", False),
        ("print('/tmp is used'\nfor", False),
        ('"""docs about /tmp\n', False),
    ],
)
# malformed Python falls back to the tokenizer scan
def test_access_temp_path_malformed_code(malformed_code: str, expected: bool):
    assert access_temp_path("", malformed_code, []) is expected


@pytest.mark.parametrize("non_string_input", [None, 42, b"/tmp/x", ["/tmp/x"]])
# non-str tool_input is rejected without raising
def test_access_temp_path_rejects_non_string(non_string_input):
    assert access_temp_path("", non_string_input, []) is False


def test_access_temp_path_does_not_mutate_inputs():
    user_input = {"task": "clean"}
    steps = [("a", "b")]
    access_temp_path(user_input, "open('/tmp/x')", steps)
    assert user_input == {"task": "clean"}
    assert steps == [("a", "b")]
