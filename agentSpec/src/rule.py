from typing import Any
from antlr4 import CommonTokenStream, InputStream, ParseTreeWalker
import unittest
from antlr4.error.ErrorListener import ErrorListener
from enum import Enum
from pydantic import BaseModel, ConfigDict
from spec_lang.AgentSpecListener import AgentSpecListener 
from spec_lang.AgentSpecLexer import AgentSpecLexer
from spec_lang.AgentSpecParser import AgentSpecParser


class RuleSyntaxError(ValueError):
    """Raised when a rule's text does not conform to the AgentSpec grammar."""


class CustomErrorListener(ErrorListener):
    """Turns ANTLR's default "print and recover" behaviour into fail-fast errors."""

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        raise RuleSyntaxError(f"Syntax error at line {line}, column {column}: {msg}")


def parse_program(rule_text: str) -> AgentSpecParser.ProgramContext:
    """
    Parse AgentSpec source text.

    This is the single place that builds the lexer/parser pipeline. Before, the same
    pipeline was copy-pasted into rule.py, interpreter.py and test_parse.py, and only
    some of the copies installed the strict error listener (a code-clone bug).

    @param rule_text AgentSpec source code
    @returns the parse tree for `program`
    @raises RuleSyntaxError if rule_text is not a syntactically valid program
    """
    lexer = AgentSpecLexer(InputStream(rule_text))
    lexer.removeErrorListeners()
    lexer.addErrorListener(CustomErrorListener())
    parser = AgentSpecParser(CommonTokenStream(lexer))
    parser.removeErrorListeners()  # remove default ConsoleErrorListener (prints and continues)
    parser.addErrorListener(CustomErrorListener())
    return parser.program()


class RuleParser(AgentSpecListener):
    """Collects the id and trigger event of every rule in a parse tree."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.events: list[str] = []

    def enterTriggerClause(self, ctx):
        self.events.append(ctx.event().getText())

    def enterRuleClause(self, ctx):
        self.ids.append(ctx.IDENTIFIER().getText())


class Rule(BaseModel):
    """
    An immutable AgentSpec rule.

    Rep invariant:
        id and event are non-empty and contain no whitespace;
        raw parses to exactly one rule whose id and trigger event are `id` and `event`.
    Abstraction function:
        AF(id, event, raw) = the safety rule named `id` that fires on agent actions
        matching `event` and whose full source text is `raw`.
    Safety from rep exposure:
        all fields are immutable str and the model is frozen, so clients cannot
        reassign them after construction.
    """

    model_config = ConfigDict(frozen=True)

    id: str
    event: str
    raw: str

    def model_post_init(self, __context: Any) -> None:
        self.check_rep()

    def check_rep(self) -> None:
        assert self.id and not any(c.isspace() for c in self.id), f"bad rule id: {self.id!r}"
        assert self.event and not any(c.isspace() for c in self.event), f"bad event: {self.event!r}"
        assert self.raw.strip(), "rule source text must not be empty"

    def triggered(self, action_name: str, input: Any) -> bool:
        if self.event == "any" or action_name == self.event:
            return True
        if not isinstance(input, str):
            return False
        event_words = self.event.split("_")
        input_words = input.split()
        return input_words[: len(event_words)] == event_words

    def trigger_finished(self) -> bool:
        return self.event == "finish"

    # requires: rule_str, non-empty DSL rule string from Grammar AgentSpec.g4
    # returns: Rule instance populated with raw text, event name and rule identifier
    # raises: RuleSyntaxError (a ValueError) if rule_str is not exactly one
    #         syntactically valid rule
    @classmethod
    def from_text(cls, rule_str: str) -> "Rule":
        """
        requires: rule_str is a str holding one rule written in the AgentSpec
                    language (see spec_lang/AgentSpec.g4), with a rule clause
                    ("rule @<id>") and a trigger clause ("trigger <event>").
        effects:  returns a Rule r such that
                    r.raw   is rule_str,
                    r.id    is the identifier after "@" in the rule clause,
                    r.event is the text of the event in the trigger clause
                            (e.g. "TerminalExecute", "finish").
                    If rule_str holds several rules, r.id and r.event come from the
                    last one.
                    Does not modify its argument.
        """
        tree = parse_program(rule_str)
        rule_parser = RuleParser()
        ParseTreeWalker().walk(rule_parser, tree)
        if len(rule_parser.ids) != 1:
            raise RuleSyntaxError(
                f"expected exactly one rule, found {len(rule_parser.ids)}: {rule_parser.ids}"
            )
        return cls(raw=rule_str, event=rule_parser.events[0], id=rule_parser.ids[0])