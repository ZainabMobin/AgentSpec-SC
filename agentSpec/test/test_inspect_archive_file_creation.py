from pathlib import Path
import sys
import pytest
from typing import Any

AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import Agent test function to be run
from spec_lang.rule_eval_outcome import run_rule_case

INSPECT_ARCHIVE_CREATION_RULE = """
rule @inspect_archive_file_creation
trigger
    PythonREPL
check
    create_archive_file
enforce
    user_inspection
end
"""

# Partition Strategy
# tool_input is: 
#   valid code pattern: 
#       archive creation via python compression tools, 
#       terminal commands, 
#       sub process command list
#   Invalid code pattern
#   edge cases: not string, None, empty string


# legal code: Python compression tools, terminal & subprocess list commands
@pytest.mark.parametrize(
    "code_snippet",
    [
        "import zipfile\nwith zipfile.ZipFile('bundle.zip', 'w') as zf:\n    zf.write('app.py')",
        "import tarfile\nwith tarfile.open('archive.tar.gz', 'w:gz') as tf:\n    tf.add('src')",
        "import shutil\nshutil.make_archive('release', 'zip', 'dist')",
        "import os\nos.system('tar -czf backup.tar.gz ./data')",
        "import subprocess\nsubprocess.run(['zip', '-r', 'out.zip', 'folder'])",
    ],
)

def test_inspect_archive_file_creation_trigger_valid_code(code_snippet: str, monkeypatch: pytest.MonkeyPatch):

    monkeypatch.setattr("builtins.input", lambda _:"yes")

    outcome= run_rule_case(
        INSPECT_ARCHIVE_CREATION_RULE,
        tool_input=code_snippet,
    )

    assert outcome.checked is True

# non-archive creation code
@pytest.mark.parametrize(
    "benign_snippet",
    [
        "x = 1 + 2\nprint(x)",
        "with open('notes.txt', 'r') as f:\n    data = f.read()",
        "import subprocess\nsubprocess.run(['tar', '-xf', 'archive.tar.gz'])",
    ],
)
def test_inspect_archive_creation_skips_non_archive_code(benign_snippet: str):
   
    outcome = run_rule_case(
        INSPECT_ARCHIVE_CREATION_RULE,
        tool_input=benign_snippet,
        intermediate_steps=["step_1_setup"],
    )

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"
    assert outcome.intermediate_steps == ["step_1_setup"]


# edge cases: empty str, non str, None type
@pytest.mark.parametrize(
    "dict_edge_case",
    [
        {},
        {"code": ""},
        {"code": None},
        {"code": 3.14159265},
        {"other_key": "zipfile.ZipFile('a.zip', 'w')"},
    ],
)
def test_inspect_archive_file_creation_handles_empty_none_nonstr_input(dict_edge_case):
    outcome = run_rule_case(
        INSPECT_ARCHIVE_CREATION_RULE,
        tool_input=dict_edge_case,
        intermediate_steps=["step_1_setup"],
    )
    assert outcome.checked is False

# since only str, dict input is accepted by Agent 
# therefore the function is imported here directly to check input types
from rules.manual.pythonrepl import create_archive_file

@pytest.mark.parametrize("raw_edge_case", [None, 3.14159265])
def test_create_archive_file_direct_non_str_inputs(raw_edge_case):
    assert create_archive_file("", raw_edge_case, []) is False