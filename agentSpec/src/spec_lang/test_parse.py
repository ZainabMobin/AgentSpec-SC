"""Every example in rule_examples/ must be a valid AgentSpec program.

Run from agentSpec/:  python -m pytest src/spec_lang/test_parse.py
(the same check also runs in test/test_debugging_regressions.py)
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # agentSpec/src

from rule import parse_program

EXAMPLES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rule_examples")
EXAMPLES = sorted(f for f in os.listdir(EXAMPLES_DIR) if f.endswith(".ar"))


def test_examples_exist():
    assert EXAMPLES, f"no .ar examples found in {EXAMPLES_DIR}"


@pytest.mark.parametrize("filename", EXAMPLES)
def test_grammar_example_parses(filename):
    with open(os.path.join(EXAMPLES_DIR, filename)) as f:
        parse_program(f.read())  # raises RuleSyntaxError on any syntax error
