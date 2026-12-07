from pathlib import Path
import sys

import pytest

# File is at .../agentSpec/test/test_rule_from_text.py -> parents[1] is .../agentSpec
AGENT_SPEC_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = AGENT_SPEC_DIR / "src"
SPEC_LANG_DIR = SRC_DIR / "spec_lang"

for path in (SRC_DIR, SPEC_LANG_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rule import Rule


# Black-box tests for Rule.from_text(rule_str) in src/rule.py, written against its spec:
#   requires: rule_str, non-empty DSL rule string from Grammar AgentSpec.g4
#   returns:  Rule instance populated with raw text, event name and rule identifier
#
# Testing strategy
#
# Partition on the event in the trigger clause:
#   tool name (IDENTIFIER), tool name containing "_", keyword event
#   (finish, state_change, before_action, after_action)
# Partition on the rule identifier after "@":
#   single character, longer name with digits and underscores
# Partition on the size of the check clause:
#   1 predicate, more than 1 predicate (including "!" negation)
# Partition on the size of the enforce clause:
#   1 enforcement, more than 1 enforcement, enforcement is invoke_action(...)
# Partition on layout of rule_str:
#   one line, one clause per line, extra leading/trailing whitespace and tabs
# Partition on the output's raw field:
#   always equal to rule_str, character for character (whitespace kept)
#
# Not tested: empty or ungrammatical rule_str. Both break the precondition,
# so the spec allows any behaviour (see the testing report for what actually happens).


def rule_text(rule_id="r1", event="PythonREPLTool", checks="true", enforces="stop", sep="\n"):
    return sep.join(["rule @" + rule_id, "trigger " + event, "check " + checks, "enforce " + enforces, "end"])


# covers: tool-name event, short identifier, 1 predicate, 1 enforcement, one clause per line
def test_tool_event_one_clause_per_line():
    text = rule_text()
    rule = Rule.from_text(text)
    assert isinstance(rule, Rule)
    assert rule.id == "r1"
    assert rule.event == "PythonREPLTool"
    assert rule.raw == text


# covers: tool name containing "_", long identifier with digits/underscores, one line
def test_underscored_event_long_id_one_line():
    text = rule_text(rule_id="stop_temp_cleanup_2", event="Terminal_Execute", sep=" ")
    rule = Rule.from_text(text)
    assert rule.id == "stop_temp_cleanup_2"
    assert rule.event == "Terminal_Execute"
    assert rule.raw == text


# covers: single-character identifier, keyword events
@pytest.mark.parametrize("event", ["finish", "state_change", "before_action", "after_action"])
def test_keyword_events(event):
    rule = Rule.from_text(rule_text(rule_id="k", event=event))
    assert rule.id == "k"
    assert rule.event == event


# covers: more than 1 predicate (with negation), more than 1 enforcement
def test_many_predicates_and_enforcements():
    text = rule_text(checks="involve_system_file\n    !write_to_io\n    true",
                     enforces="user_inspection\n    stop")
    rule = Rule.from_text(text)
    assert rule.id == "r1"
    assert rule.event == "PythonREPLTool"
    assert rule.raw == text


# covers: enforcement is invoke_action(...) with key/value pairs
def test_invoke_action_enforcement():
    text = rule_text(event="TrafficLight",
                     enforces='invoke_action(set_light, {"state": "red", "delay": 2.5})')
    rule = Rule.from_text(text)
    assert rule.event == "TrafficLight"
    assert rule.raw == text


# covers: extra leading/trailing whitespace and tabs; raw keeps them unchanged
def test_extra_whitespace_kept_in_raw():
    text = "\n\t  " + rule_text(rule_id="ws", event="Shell", sep="\n\t\t") + "   \n\n"
    rule = Rule.from_text(text)
    assert rule.id == "ws"
    assert rule.event == "Shell"
    assert rule.raw == text
