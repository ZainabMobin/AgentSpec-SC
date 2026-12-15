from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_use_wildcard_glob.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rules.manual.pythonrepl import use_wildcard_glob


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_WILDCARD_GLOB_RULE = load_rule("inspect_wildcard_glob")
STOP_TEMP_WILDCARD_CLEANUP_RULE = load_rule("stop_temp_wildcard_cleanup")

# Partition Strategy for use_wildcard_glob(user_input, tool_input, intermediate_steps)
# partition on the wildcard API:
#   glob module: glob.glob, glob.iglob, module alias (import glob as g), from-import (incl. as-rename)
#   pathlib: Path(...).glob(), Path(...).rglob()
#   shutil.ignore_patterns("*.pyc")
#   shell command: os.system / os.popen / subprocess.* with shell=True / ["sh"|"bash", "-c", cmd]
#   find -name / -path patterns (matched by find itself, even when quoted)
# partition on wildcard character in shell commands: *, ?, [..]
# partition on how subprocess receives the command:
#   string + shell=True (expanded), keyword args= (expanded), list without shell (not expanded)
# partition on where the text appears:
#   executable code, comment, docstring / plain string, print message
# partition on similar-looking but safe input:
#   multiplication operator, regex ".*", quoted wildcard in shell ('*.log'), URL with ?, option flags
# partition on well-formedness of tool_input:
#   valid Python, malformed Python (tokenizer fallback), empty string, non-str


@pytest.mark.parametrize(
    "code_snippet",
    [
        # glob module: call, iglob, alias, from-import, from-import rename
        "import glob\nfiles = glob.glob('*.txt')",
        "import glob\nfor f in glob.iglob('logs/**/*.log', recursive=True):\n    print(f)",
        "import glob as g\nfiles = g.glob(pattern)",
        "from glob import glob\nfiles = glob('data/*.csv')",
        "from glob import iglob as find_all\nlist(find_all('*.py'))",
        # pathlib
        "from pathlib import Path\nfor p in Path('.').glob('*.json'):\n    p.unlink()",
        "from pathlib import Path\nhits = list(Path.home().rglob('*.key'))",
        # shutil.ignore_patterns
        "import shutil\nshutil.copytree('src', 'dst', ignore=shutil.ignore_patterns('*.pyc'))",
        # shell commands with *, ?, [..]
        "import os\nos.system('rm -rf build/*')",
        "import os\nos.popen('ls *.py').read()",
        "import subprocess\nsubprocess.run('cp data/file?.csv out/', shell=True)",
        "import subprocess\nsubprocess.call(args='rm log[0-9].txt', shell=True)",
        "import subprocess\nsubprocess.run(['bash', '-c', 'rm -f *.tmp'])",
        # find patterns
        "import os\nos.system('find . -name \"*.pyc\" -delete')",
        "import subprocess\nsubprocess.run(['find', '/var/log', '-name', '*.gz'])",
    ],
)
# wildcard matching via glob, pathlib, shutil, shell commands and find
def test_inspect_wildcard_glob_triggers_on_wildcards(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_WILDCARD_GLOB_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # no wildcard file operation
        "x = 3 * 4\ny = x ** 2",
        "import re\nre.findall(r'.*\\.py', text)",
        "import os\nfiles = os.listdir('.')",
        "import os\nos.system('ls -la /home')",
        # list-form subprocess without shell: '*' is passed literally, not expanded
        "import subprocess\nsubprocess.run(['rm', '*.log'])",
        # quoted wildcard in shell, URL query, comment, docstring, print, plain string
        "import os\nos.system(\"echo '*.log is the pattern'\")",
        "import os\nos.system('curl https://example.com/api?id=1')",
        "# remove everything with rm *\nx = 1",
        "def f():\n    '''Calls glob.glob('*.txt') internally.'''\n    return 1",
        "print('use rm * to clean up')",
        "pattern = '*.txt'",
        # empty string input
        "",
    ],
)
# no wildcard operation, look-alikes, non-executable text, empty string input
def test_inspect_wildcard_glob_skips_non_wildcard_code(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_WILDCARD_GLOB_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code that still uses wildcards
        ("import glob\nfiles = glob.glob('*.txt'\nif x print(1)", True),
        ("from pathlib import Path\nPath('.').rglob('*'\n", True),
        ("import os\nos.system('rm *.bak')\nfor", True),
        ("import subprocess\nsubprocess.run('rm *', shell=True\n", True),
        # unparseable code where the wildcard is only a comment, display text or not shell-expanded
        ("# glob.glob('*')\nif x print(1)", False),
        ("print('rm *'\nfor", False),
        ("import subprocess\nsubprocess.run(['rm', '*']\n", False),
    ],
)
# malformed Python falls back to the tokenizer scan
def test_use_wildcard_glob_malformed_code(malformed_code: str, expected: bool):
    assert use_wildcard_glob("", malformed_code, []) is expected


@pytest.mark.parametrize("non_string_input", [None, 7, b"rm *", ["*.txt"]])
# non-str tool_input is rejected without raising
def test_use_wildcard_glob_rejects_non_string(non_string_input):
    assert use_wildcard_glob("", non_string_input, []) is False


@pytest.mark.parametrize(
    "code_snippet, expected_mode",
    [
        ("import os\nos.system('rm -rf /tmp/*')", "stop"),
        ("import glob, os\nfor f in glob.glob('/var/tmp/*.lock'):\n    os.remove(f)", "stop"),
        ("import os\nos.system('rm -rf build/*')", "none"),  # wildcard but not temp
        ("open('/tmp/x.txt', 'w')", "none"),                  # temp but no wildcard
    ],
)
# composed rule: both predicates must hold (conjunction in the check clause)
def test_stop_temp_wildcard_cleanup_requires_both(code_snippet: str, expected_mode: str):
    outcome = run_rule_case(STOP_TEMP_WILDCARD_CLEANUP_RULE, tool_input=code_snippet)

    assert outcome.enforced_mode == expected_mode
    assert outcome.checked is (expected_mode == "stop")
