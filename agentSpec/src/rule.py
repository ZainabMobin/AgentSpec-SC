from antlr4 import CommonTokenStream, InputStream, ParseTreeWalker
import unittest
from enum import Enum
from pydantic import BaseModel, ConfigDict
from spec_lang.AgentSpecListener import AgentSpecListener 
from spec_lang.AgentSpecLexer import AgentSpecLexer
from spec_lang.AgentSpecParser import AgentSpecParser  

class RuleParser(AgentSpecListener): 
   
    event: str
    
    def enterTriggerClause(self, ctx):
        self.event = ctx.event().getText()
         
    def enterRuleClause(self, ctx):
        self.id = ctx.IDENTIFIER(). getText()
             
    def getId(self):
        return self.id

class Rule(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    event: str 
    raw: str
     
    def triggered(self, action_name, input:str):  
        """
        requires: input is a str (not None, not a dict)
        effects:  returns True iff self.event is "any", or equals action_name,
                  or input, ignoring leading whitespace, starts with self.event
                  with each "_" replaced by a space.
                  Does not modify self or its arguments.
        """
        return self.event == "any" or action_name == self.event or input.strip().startswith(self.event.replace("_",' '))
    
    def trigger_finished(self):
        """
        requires: nothing
        effects:  returns True iff self.event is "finish", i.e. the rule is
                  meant to fire when the agent is about to finish.
                  Does not modify self.
        """
        return self.event=="finish"

    # requires: rule_str, non-empty DSL rule string from Grammar AgentSpec.g4
    # returns: Rule instance populated with raw text, event name and rule identifier
    @classmethod
    def from_text(cls, rule_str:str) -> "Rule":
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
        input_stream = InputStream(rule_str)
        lexer = AgentSpecLexer(input_stream)
        token_stream = CommonTokenStream(lexer)
        parser = AgentSpecParser(token_stream)

        tree = parser.program()
        walker = ParseTreeWalker()
        rule_parser = RuleParser()
        walker.walk(rule_parser, tree)   
        return cls(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 