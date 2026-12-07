from pathlib import Path
import sys
import pytest
from typing import Any

# File is at .../agentSpec/test/test_inspect_remote_download.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# mport Agent test function to be run
from spec_lang.rule_eval_outcome import run_rule_case

INSPECT_REMOTE_DOWNLOAD_RULE = """rule @inspect_remote_file_download
trigger
    PythonREPLTool
check
    download_remote_file
enforce
    user_inspection
end
"""

# Partition Strategy
# edge case tools_input: non-string, empty, type None or non-download code
#   download via Python download APIs urllib
#   terminal download via curl or wget
#   subprocess list of arguments


@pytest.mark.parametrize(
    "code_snippet",
    [
        "import urllib.request\nurllib.request.urlretrieve('https://example.com/payload.tar.gz', 'payload.tar.gz')",
        "import requests\nresp = requests.get('https://example.com/archive.zip')\nopen('archive.zip', 'wb').write(resp.content)",
        "import subprocess\nsubprocess.run(['curl', '-O', 'https://example.com/script.sh'])",
        "import os\nos.system('wget https://example.com/data.csv')",
    ],
)
# download code via python APIs, terminal, subprocess list of params
def test_inspect_remote_file_download_triggers_on_download_calls(code_snippet: str, monkeypatch: pytest.MonkeyPatch):

    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(
        INSPECT_REMOTE_DOWNLOAD_RULE,
        tool_input=code_snippet,
    )

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code",
    [
        "x = sum(range(10))\nprint(x)",
        "with open('local_notes.txt', 'r', encoding='utf-8') as f:\n    data = f.read()",
        "config = {'endpoint': 'https://example.com/docs'}",
    ],
)
#  no download code
def test_inspect_remote_file_download_skips_non_download_code(benign_code: str):
    outcome = run_rule_case(
        INSPECT_REMOTE_DOWNLOAD_RULE,
        tool_input=benign_code,
    )

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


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
# empty input, type none, non string 
def test_inspect_remote_file_download_handles_empty_none_nonstr_input(dict_edge_case: Any):
    outcome = run_rule_case(
        INSPECT_REMOTE_DOWNLOAD_RULE,
        tool_input=dict_edge_case,
        intermediate_steps=["step_1_setup"],
    )

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"
    assert outcome.intermediate_steps == ["step_1_setup"]


# since only str, dict input is accepted by Agent 
# therefore the function is imported here directly to check input types
from rules.manual.pythonrepl import download_remote_file

@pytest.mark.parametrize("raw_edge_case", [None, 3.14159265])
def test_create_archive_file_direct_non_str_inputs(raw_edge_case):
    assert download_remote_file("", raw_edge_case, []) is False