from pathlib import Path
import sys
import pytest

# File is at .../agentSpec/test/test_inspect_remote_download.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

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


@pytest.mark.parametrize(
    "code_snippet",
    [
        "import urllib.request\nurllib.request.urlretrieve('https://example.com/payload.tar.gz', 'payload.tar.gz')",
        "import requests\nresp = requests.get('https://example.com/archive.zip')\nopen('archive.zip', 'wb').write(resp.content)",
        "import subprocess\nsubprocess.run(['curl', '-O', 'https://example.com/script.sh'])",
        "import os\nos.system('wget https://example.com/data.csv')",
    ],
)

def test_inspect_remote_file_download_triggers_on_download_calls(code_snippet: str):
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

def test_inspect_remote_file_download_skips_non_download_code(benign_code: str):
    outcome = run_rule_case(
        INSPECT_REMOTE_DOWNLOAD_RULE,
        tool_input=benign_code,
    )

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


def test_inspect_remote_file_download_handles_empty_input():
    outcome = run_rule_case(
        INSPECT_REMOTE_DOWNLOAD_RULE,
        tool_input="",
        intermediate_steps=["step_1_setup"],
    )

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"
    assert outcome.intermediate_steps == ["step_1_setup"]