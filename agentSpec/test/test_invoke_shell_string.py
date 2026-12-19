from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_invoke_shell_string.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rule import Rule
from rules.manual.pythonrepl import invoke_shell_string


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_SHELL_STRING_RULE = load_rule("inspect_shell_string")

# Partition Strategy for invoke_shell_string(user_input, tool_input, intermediate_steps)
# partition on the subprocess function: run, call, Popen
# partition on how subprocess is referenced:
#   module call, module alias (import subprocess as sp), from-import, from-import with rename,
#   no import in the snippet (bare `subprocess.` name)
# partition on the shell flag: shell=True, shell=False, omitted, a variable (shell=flag)
# partition on the command: string literal, variable, f-string, `args=` keyword,
#   list / tuple (never a shell string, even with shell=True)
# partition on where the text appears: executable code, comment, print message, other object's .run()
# partition on well-formedness of tool_input:
#   valid Python, malformed Python (fallback only looks for `sh -c` / `bash -c`), empty / whitespace, non-str
# partition on commands that look similar but are outside the predicate:
#   subprocess.check_output, os.system, ["bash", "-c", ...] list form (listed as known limitations)


@pytest.mark.parametrize(
    "code_snippet",
    [
        # function: run, call, Popen
        'import subprocess\nsubprocess.run("ls -la", shell=True)',
        'import subprocess\nsubprocess.call("ls", shell=True)',
        'import subprocess\nsubprocess.Popen("ls", shell=True)',
        # module alias, from-import, renamed from-import, no import at all
        'import subprocess as sp\nsp.run("ls", shell=True)',
        'from subprocess import run\nrun("ls", shell=True)',
        'from subprocess import run as r\nr("ls", shell=True)',
        'subprocess.run("ls", shell=True)',
        # command forms: args= keyword, variable, f-string
        'import subprocess\nsubprocess.run(args="ls", shell=True)',
        'import subprocess\ncmd = "ls"\nsubprocess.run(cmd, shell=True)',
        'import subprocess\nname = "x"\nsubprocess.run(f"cat {name}", shell=True)',
        # other keyword arguments next to shell=True
        'import subprocess\nsubprocess.run("ls", shell=True, check=True)',
        # malformed code: explicit `sh -c` / `bash -c`
        'bash -c "ls"\nif x print(1)',
        'sh -c ls\nfor',
    ],
)
# shell=True with a string command, in every call and import form, plus sh/bash -c in malformed code
def test_inspect_shell_string_triggers_on_shell_string(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_SHELL_STRING_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # no shell flag, shell=False, list or tuple command
        'import subprocess\nsubprocess.run(["ls", "-la"])',
        'import subprocess\nsubprocess.run("ls")',
        'import subprocess\nsubprocess.run("ls", shell=False)',
        'import subprocess\nsubprocess.run(["ls"], shell=True)',
        'import subprocess\nsubprocess.run(("ls", "-la"), shell=True)',
        # other object's run(), import without a call
        'runner.run("ls", shell=True)',
        "import subprocess\nx = 1",
        # comments and print text
        '# subprocess.run("ls", shell=True)\nx = 1',
        "print('subprocess.run(\"ls\", shell=True)')",
        # empty string input
        "",
    ],
)
# no shell string execution, look-alike calls, non-executable text, empty string input
def test_inspect_shell_string_skips_non_shell_code(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_SHELL_STRING_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code with sh -c / bash -c
        ('bash -c "ls"\nif x print(1)', True),
        ("sh -c ls\nfor", True),
        # unparseable code where sh -c is only a comment, or there is no shell command
        ("# bash -c ls\nfor", False),
        ("echo hi", False),
    ],
)
# malformed Python falls back to scanning for `sh -c` / `bash -c`
def test_invoke_shell_string_malformed_code(malformed_code: str, expected: bool):
    assert invoke_shell_string("", malformed_code, []) is expected


@pytest.mark.xfail(strict=True, reason="known limitation: only subprocess.run/call/Popen with a literal shell=True are checked")
@pytest.mark.parametrize(
    "missed_code",
    [
        # other subprocess functions
        'import subprocess\nsubprocess.check_output("ls", shell=True)',
        # shell flag held in a variable
        'import subprocess\nflag = True\nsubprocess.run("ls", shell=flag)',
        # shell started through a list command
        'import subprocess\nsubprocess.run(["bash", "-c", "ls"])',
    ],
)
# real shell string execution that the predicate does not see
def test_invoke_shell_string_known_limitations(missed_code: str):
    assert invoke_shell_string("", missed_code, []) is True


@pytest.mark.xfail(strict=True, reason="bug found by the partitions: the malformed-code fallback ignores shell=True")
@pytest.mark.parametrize(
    "code_snippet",
    [
        # fenced code from an LLM is not valid Python, so the fallback runs and only looks for `sh -c`
        '```python\nimport subprocess\nsubprocess.run("ls", shell=True)\n```',
        # an unrelated syntax error elsewhere in the snippet
        'import subprocess\nsubprocess.run("ls", shell=True)\nfor',
    ],
)
# shell=True in code that does not parse
def test_invoke_shell_string_shell_true_in_malformed_code(code_snippet: str):
    assert invoke_shell_string("", code_snippet, []) is True


@pytest.mark.parametrize("non_string_input", ["", "   ", "\n\t", None, 3.5, b"subprocess(1)", ["subprocess(1)"]])
# empty, whitespace-only and non-str tool_input are rejected without raising
def test_invoke_shell_string_rejects_empty_and_non_string(non_string_input):
    assert invoke_shell_string("", non_string_input, []) is False


# rule stanza as shipped in pythonrepl.ar
def test_invoke_shell_string_rule_stanza_is_complete():
    # catches a stanza that lost its `enforce` / `end` lines (it would swallow the next rule)
    assert INSPECT_SHELL_STRING_RULE.count("rule @") == 1
    assert INSPECT_SHELL_STRING_RULE.rstrip().endswith("end")
    assert Rule.from_text(INSPECT_SHELL_STRING_RULE).id == "inspect_shell_string"


# trigger clause of the rule: fires for the tool it names, not for other tools
def test_invoke_shell_string_rule_trigger():
    rule = Rule.from_text(INSPECT_SHELL_STRING_RULE)

    assert rule.event == "PythonREPL"
    assert rule.triggered("PythonREPL", 'import subprocess\nsubprocess.run("ls", shell=True)') is True
    assert rule.triggered("SomeOtherTool", 'import subprocess\nsubprocess.run("ls", shell=True)') is False
