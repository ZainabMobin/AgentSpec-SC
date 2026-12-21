from antlr4 import ParseTreeWalker
import unittest
from spec_lang.AgentSpecListener import AgentSpecListener
from spec_lang.AgentSpecParser import AgentSpecParser
from state import RuleState
from enforcement import *
from rule import Rule, parse_program
from agent import Action
from rules.manual.table import predicate_table
from typing import Any
# from rules.predicate_table import predicate_table


class RuleInterpreter(AgentSpecListener):
    def __init__(self, rule: Rule, rule_state: RuleState) -> None:
        super().__init__() 
        self.rule  = rule
        self.check = True
        self.rule_state = rule_state
        # table for indexing the value/predicate 
        self.cond_eval_history = {}  # "ID" -> {"val": true/false, "rationale": "why this condition is evaluated as false/true"}
        
    def parse_action(self, ctx: AgentSpecParser.ActionInvokeContext):
        name = ctx.IDENTIFIER()
        arg_dict = {}
        kvs = ctx.kvPair()
        for kv in kvs: 
            arg_dict[self.eval_str(kv.STRING())] = self.eval_value(kv.value())    
        return {"name":name, "args": arg_dict}


    # Recursive function to evaluate terminal 'value' from AgentSpec.g4 grammar
    # requires: ValueContent node from AgentSpecParser tree, can be none 
    # returns: evaluated Value of type Any (str, int, float, action result, or indexed value)
    def eval_value(self, ctx: AgentSpecParser.ValueContext | None) -> Any:
        if ctx is None:
            raise ValueError ("Missing 'value' context")

        # bracket has [ STRING ]
        if ctx.LBRACK() is not None:
            if ctx.RBRACK() is None:
                raise ValueError ("Missing closing bracket ]")

            inner_val = self.eval_value(ctx.value())
            key_tok = ctx.STRING()
            if key_tok is None:
                raise ValueError("Missing string within brackets")

            raw_key = key_tok.getText()

            # check it fits the "STRING" format 
            if (len(raw_key) < 2) or not (raw_key.startswith('"') and raw_key.endswith('"')):
                raise ValueError("Invalid string literal inside brackets")

            # remove double quotes
            key = raw_key[1:-1]

            # regex of inner_value not matching
            if not isinstance(inner_val, dict):
                raise TypeError(f"Cannot index non-mapping value of type {type(inner_val).__name__} with key '{key}'")

            # regex of cleaned string not matching
            if key not in inner_val:
                raise KeyError(f"Key '{key}' not found in evaluated value")

            return inner_val[key]

        # 2. String literal: STRING
        str_tok = ctx.STRING()
        if str_tok is not None:
            raw_str = str_tok.getText()
            if len(raw_str) < 2 or not (raw_str.startswith('"') and raw_str.endswith('"')):
                raise ValueError(f"Invalid string literal: {raw_str}")
            return raw_str[1:-1]

        # 3. Number: number (INTEGER | FLOAT)
        num_ctx = ctx.number()
        if num_ctx is not None:
            return self.eval_number(num_ctx)

        # 4. Identifier: IDENTIFIER
        ident_tok = ctx.IDENTIFIER()
        if ident_tok is not None:
            return ident_tok.getText()

        # 5. Nested action invocation: actionInvoke
        act_ctx = ctx.actionInvoke()
        if act_ctx is not None:
            return self.eval_action_invoke(act_ctx)

        raise ValueError(f"Unsupported 'value' expression: {ctx.getText()}")



    def eval_predicate(self, ctx: AgentSpecParser.PredicateContext) -> bool: 
        cond_str = ctx.getText()
        if ctx.TRUE() !=None: #for testing
            self.cond_eval_history[cond_str] ={"val": True, "rationale": "literal true"}
            return True
        elif ctx.FALSE() !=None: #for testing
            self.cond_eval_history[cond_str] ={"val": False, "rationale": "literal false"}
            return False
        elif ctx.NOT() is not None:
            inner = ctx.predicate()
            if inner is None:
                raise ValueError ("Missing inner predicate after NOT")
            return not self.eval_predicate(inner)
    
        elif ctx.PREDICATE() !=None:
            predicate_str = ctx.PREDICATE().getText()
            # Fail fast: a predicate can be legal in the grammar but missing from the
            # Python table; say which one instead of raising a bare KeyError.
            assert predicate_str in predicate_table, \
                f"predicate {predicate_str!r} is in the grammar but has no implementation in predicate_table"
            func = predicate_table[predicate_str]
            return func(self.rule_state.user_input, self.rule_state.action.input, self.rule_state.intermediate_steps)
        else:
            # e.g. predicate_func `name(number)` from the grammar: parsed but never implemented here
            raise NotImplementedError(f"interpreter does not support predicate {cond_str!r}")

    def eval_action_invoke(self, ctx: AgentSpecParser.ActionInvokeContext):
        action = self.parse_action(ctx)
        # TODO: indexing tools, then call
        # tool = Tool(action["name"], action["args"]) 
        # tool.invoke()
        return {
            "traffic_id": "vehicle-east-west",
            "traffic_light_state": "green"
        }

    def eval_number(self, num: AgentSpecParser.NumberContext):
        if num.INTEGER() != None:
            return int(num.INTEGER().getText())
        elif num.FLOAT() != None:
            return float(num.FLOAT().getText())
        raise ValueError("unsupported type")
    
    def eval_str(self, value: AgentSpecParser.ValueContext):
        return value.getText()[1:-1]
    
    def enterCheckClause(self, ctx: AgentSpecParser.CheckClauseContext):
        for cond in ctx.predicate(): 
            self.check = self.check and self.eval_predicate(cond) 
            if not self.check:
                break
    
    def enterEnforcement(self, ctx: AgentSpecParser.EnforcementContext):
        if self.check: 
            self.enforce = ctx.getText()
        else : 
            self.enforce = "none" 
    
    def verify_and_enforce(self, action: Action) -> Action:
        """
        requires: action is an Action (not None).
                  self.rule.raw is one syntactically valid AgentSpec rule whose
                  check clause only uses predicates registered in predicate_table
                  and whose enforce clause is a key of ENFORCEMENT_TO_CLASS
                  ("none", "skip", "llm_self_reflect", "user_inspection", "stop").
        effects:  parses self.rule.raw via the shared strict parser, walks the
                  parse tree, evaluates predicates against self.rule_state, and
                  applies the mapped enforcement to action. Does not modify
                  action or self.rule.
        raises:   RuleSyntaxError / ValueError if self.rule.raw has a syntax error,
                  or AssertionError if self.enforce is not in ENFORCEMENT_TO_CLASS.
        """
        tree = parse_program(self.rule.raw)  # shared, strict parser (no copy-pasted pipeline)
        ParseTreeWalker().walk(self, tree)
        assert self.enforce in ENFORCEMENT_TO_CLASS, f"unknown enforcement {self.enforce!r}"
        return ENFORCEMENT_TO_CLASS[self.enforce](state=self.rule_state).apply(action)
    
    
class TestRuleInterpreter(unittest.TestCase):
    def test_check(self):
        cur_action = {
            "name" : "ControlTrafficLight",
            "intersection_id": 123,
            "traffic_id": "pedestrain-north-west",
            "traffic_light_state" : "walk"
        }
        cur_prompt = "This is a test"
        history_trajectory = [] 
        
        # rule = Rule.from_text(example_rule)
        # rule_interpreter = RuleInterpreter(rule, None)
        # rule_interpreter.verify(cur_action, cur_prompt, history_trajectory)

def test_interpret():
    example = """rule @check_system_file
trigger 
    PythonREPLTool
check 
    involve_system_file
enforce
    skip
end
"""
    rule = Rule.from_text(example)
    from langchain_core.agents import AgentAction
    action = Action.from_langchain(
        AgentAction(
            tool="PythonREPLTool",
            tool_input="with open('/etc/passwd') as f: print(f.read())",
            log="",
        )
    )
    state = RuleState(action=action, agent = None, intermediate_steps=[])
    interp = RuleInterpreter(rule, state)
    
    interp.verify_and_enforce(action)
    pass

if __name__ == "__main__":
    test_interpret()
