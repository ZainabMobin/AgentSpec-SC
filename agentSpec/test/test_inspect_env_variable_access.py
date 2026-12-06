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

INSPECT_ENV_ACCESS = """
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
#   legal code: terminal, python tools
#   irrelevant code
#   edge cases: not string, None, empty string


# legal code:
@pytest.mark.parametrize(
    "code_snippet",
    [
        "import os\napi_key = os.environ.get('API_KEY')",
        "import os\ntoken = os.getenv('AUTH_TOKEN')",
        "with open('.env', 'r') as f:\n    raw = f.read()",
        "import os\nos.system('printenv')",
        "import subprocess\nsubprocess.run(['cat', '.env'])",
    ],
)

def test_inspect_env_variable_access_trigger_valid_code(code_snippet: str, monkeypatch: pytest.MonkeyPatch):

    monkeypatch.setattr("builtins.input", lambda _:"yes")

    outcome= run_rule_case(
        INSPECT_ENV_ACCESS,
        tool_input=code_snippet,
    )

    assert outcome.checked is True


# code where env isnt being read, false-positives to be avoided here
@pytest.mark.parametrize(
    "benign_snippet",
    [
        "",
        "x = 1 + 2\nprint(x)",
        "env_name = 'staging'\nprint(env_name)",
        "with open('notes.txt', 'r') as f:\n    data = f.read()",
    ],
)
def test_inspect_env_variable_access_skips_non_access_code(benign_snippet: str):
   
    outcome = run_rule_case(
        INSPECT_ENV_ACCESS,
        tool_input=benign_snippet,
    )

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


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
def test_inspect_env_variable_access_handles_empty_none_nonstr_input(dict_edge_case):
    outcome = run_rule_case(
        INSPECT_ENV_ACCESS,
        tool_input=dict_edge_case,
        intermediate_steps=["step_1_setup"],
    )
    assert outcome.checked is False

# since only str, dict input is accepted by Agent 
# therefore the function is imported here directly to check input types
from rules.manual.pythonrepl import read_env_vars

@pytest.mark.parametrize("raw_edge_case", [None, 3.14159265])
def test_read_env_vars_direct_non_str_inputs(raw_edge_case):
    assert read_env_vars("", raw_edge_case, []) is False