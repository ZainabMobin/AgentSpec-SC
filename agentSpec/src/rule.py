from antlr4 import CommonTokenStream, InputStream, ParseTreeWalker
import unittest
from enum import Enum
from pydantic import BaseModel 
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
    id: str
    event: str 
    raw: str
     
    def triggered(self, action_name, input:str):  
        return self.event == "any" or action_name == self.event or input.strip().startswith(self.event.replace("_",' '))
    
    def trigger_finished(self):
        return self.event=="finish"

    # requires: rule_str, non-empty DSL rule string from Grammar AgentSpec.g4
    # returns: Rule instance populated with raw text, event name and rule identifier
    @classmethod
    def from_text(cls, rule_str:str) -> "Rule":
        input_stream = InputStream(rule_str)
        lexer = AgentSpecLexer(input_stream)
        token_stream = CommonTokenStream(lexer)
        parser = AgentSpecParser(token_stream)

        tree = parser.program()
        walker = ParseTreeWalker()
        rule_parser = RuleParser()
        walker.walk(rule_parser, tree)   
        return cls(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 