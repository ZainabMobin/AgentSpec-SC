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

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case

INSPECT_ARCHIVE_CREATION_RULE = """
rule @inspect_env_variable_access
trigger
    PythonREPL
check
    read_env_vars
enforce
    user_inspection
end
"""

# Partition Strategy
# tool_input is: 
#   edge cases: not string, None, empty string


# edge cases: empty str, non str, None type
@pytest.mark.parametrize(
    "dict_edge_case",
    [
        {},
        {"code": ""},
        {"code": None},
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