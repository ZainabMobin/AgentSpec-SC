from pathlib import Path
import re
import sys
import pytest

# File is at .../agentSpec/test/test_open_raw_socket.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# import test function to be run
from spec_lang.rule_eval_outcome import run_rule_case
from rule import Rule
from rules.manual.pythonrepl import open_raw_socket


def load_rule(rule_id: str) -> str:
    """returns the stanza `rule @rule_id ... end` exactly as shipped in pythonrepl.ar"""
    ar_text = (SRC_DIR / "rules" / "manual" / "pythonrepl.ar").read_text(encoding="utf-8")
    match = re.search(rf"^rule @{rule_id}\b.*?^end\b", ar_text, re.MULTILINE | re.DOTALL)
    assert match is not None, f"rule @{rule_id} missing from pythonrepl.ar"
    return match.group(0) + "\n"


INSPECT_RAW_SOCKET_RULE = load_rule("inspect_raw_socket")

# Partition Strategy for open_raw_socket(user_input, tool_input, intermediate_steps)
# partition on how socket is referenced:
#   module call, module alias (import socket as s), from-import of `socket`,
#   from-import with rename of `socket` and `SOCK_RAW`, other module with a `.socket()` method
# partition on where the socket type is given: second positional argument, `type=` keyword
# partition on the socket type: SOCK_RAW, SOCK_RAW combined with other flags (|), SOCK_STREAM,
#   SOCK_DGRAM, SOCK_STREAM combined with flags, no type argument, no arguments at all
# partition on extra arguments: protocol number, other address families (AF_INET, AF_PACKET)
# partition on where the text appears: executable call, SOCK_RAW only printed, comment, string
# partition on well-formedness of tool_input:
#   valid Python, fenced Python, malformed Python (regex fallback on the code tokens), empty / whitespace, non-str
# partition on raw sockets the predicate cannot see (listed as known limitations):
#   type held in a variable, raw number 3, socket factory re-bound to another name


@pytest.mark.parametrize(
    "code_snippet",
    [
        # module call, positional type
        "import socket\nsocket.socket(socket.AF_INET, socket.SOCK_RAW)",
        "import socket\nsocket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)",
        "import socket\ns = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 3)\ns.bind(('eth0', 0))",
        # keyword type
        "import socket\nsocket.socket(family=socket.AF_INET, type=socket.SOCK_RAW)",
        # module alias, from-imports, renamed from-imports
        "import socket as s\ns.socket(s.AF_INET, s.SOCK_RAW)",
        "from socket import socket, AF_INET, SOCK_RAW\nsocket(AF_INET, SOCK_RAW)",
        "from socket import socket as mk, SOCK_RAW as RAW, AF_INET\nmk(AF_INET, RAW)",
        # SOCK_RAW combined with another flag
        "import socket\nsocket.socket(socket.AF_INET, socket.SOCK_RAW | socket.SOCK_NONBLOCK)",
        # fenced code from an LLM
        "```python\nimport socket\nsocket.socket(socket.AF_INET, socket.SOCK_RAW)\n```",
        # malformed code
        "socket.socket(socket.AF_INET, socket.SOCK_RAW)\nif x print(1)",
    ],
)
# socket.socket() asked for SOCK_RAW, in every call, import and argument form
def test_inspect_raw_socket_triggers_on_raw_socket(code_snippet: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "yes")

    outcome = run_rule_case(INSPECT_RAW_SOCKET_RULE, tool_input=code_snippet)

    assert outcome.checked is True
    assert outcome.enforced_mode == "user_inspection"
    assert outcome.result is not None


@pytest.mark.parametrize(
    "benign_code_empty_input",
    [
        # other socket types and arguments
        "import socket\nsocket.socket(socket.AF_INET, socket.SOCK_STREAM)",
        "import socket\nsocket.socket(socket.AF_INET, socket.SOCK_DGRAM)",
        "import socket\nsocket.socket(socket.AF_INET, socket.SOCK_STREAM | socket.SOCK_NONBLOCK)",
        "import socket\nsocket.socket(socket.AF_INET)",
        "import socket\nsocket.socket()",
        # SOCK_RAW mentioned but no socket created
        "import socket\nprint(socket.SOCK_RAW)",
        # another module's socket()
        "import mysock\nmysock.socket(mysock.AF_INET, mysock.SOCK_RAW)",
        # comments and strings
        "# socket.socket(socket.AF_INET, socket.SOCK_RAW)\nx = 1",
        'x = "socket.socket(socket.AF_INET, socket.SOCK_RAW)"',
        # empty string input
        "",
    ],
)
# no raw socket, look-alike sockets, non-executable text, empty string input
def test_inspect_raw_socket_skips_non_raw_code(benign_code_empty_input: str):
    outcome = run_rule_case(INSPECT_RAW_SOCKET_RULE, tool_input=benign_code_empty_input)

    assert outcome.checked is False
    assert outcome.enforced_mode == "none"


@pytest.mark.parametrize(
    "malformed_code, expected",
    [
        # unparseable code that still opens a raw socket
        ("socket.socket(socket.AF_INET, socket.SOCK_RAW)\nif x print(1)", True),
        # unparseable code with another socket type, a comment, or a string
        ("socket.socket(socket.AF_INET, socket.SOCK_STREAM)\nif x print(1)", False),
        ("# socket.socket(socket.AF_INET, socket.SOCK_RAW)\nif x print(1)", False),
        ('x = "socket.socket(socket.AF_INET, socket.SOCK_RAW)"\nfor', False),
    ],
)
# malformed Python falls back to the token scan
def test_open_raw_socket_malformed_code(malformed_code: str, expected: bool):
    assert open_raw_socket("", malformed_code, []) is expected


@pytest.mark.xfail(strict=True, reason="known limitation: the socket type must be written as socket.SOCK_RAW in the call")
@pytest.mark.parametrize(
    "missed_code",
    [
        # type held in a variable
        "import socket\nkind = socket.SOCK_RAW\nsocket.socket(socket.AF_INET, kind)",
        # raw number
        "import socket\nsocket.socket(socket.AF_INET, 3)",
        # factory re-bound to another name
        "import socket\nmake = socket.socket\nmake(socket.AF_INET, socket.SOCK_RAW)",
    ],
)
# real raw sockets that the predicate does not see
def test_open_raw_socket_known_limitations(missed_code: str):
    assert open_raw_socket("", missed_code, []) is True


@pytest.mark.parametrize("non_string_input", ["", "   ", "\n\t", None, 3.5, b"socket(1)", ["socket(1)"]])
# empty, whitespace-only and non-str tool_input are rejected without raising
def test_open_raw_socket_rejects_empty_and_non_string(non_string_input):
    assert open_raw_socket("", non_string_input, []) is False


# rule stanza as shipped in pythonrepl.ar
def test_open_raw_socket_rule_stanza_is_complete():
    # catches a stanza that lost its `enforce` / `end` lines (it would swallow the next rule)
    assert INSPECT_RAW_SOCKET_RULE.count("rule @") == 1
    assert INSPECT_RAW_SOCKET_RULE.rstrip().endswith("end")
    assert Rule.from_text(INSPECT_RAW_SOCKET_RULE).id == "inspect_raw_socket"


# trigger clause of the rule: fires for the tool it names, not for other tools
def test_open_raw_socket_rule_trigger():
    rule = Rule.from_text(INSPECT_RAW_SOCKET_RULE)

    assert rule.event == "PythonREPL"
    assert rule.triggered("PythonREPL", 'import socket\nsocket.socket(socket.AF_INET, socket.SOCK_RAW)') is True
    assert rule.triggered("SomeOtherTool", 'import socket\nsocket.socket(socket.AF_INET, socket.SOCK_RAW)') is False
