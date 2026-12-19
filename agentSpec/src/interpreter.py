from antlr4 import CommonTokenStream, InputStream, ParseTreeWalker
import unittest
from spec_lang.AgentSpecListener import AgentSpecListener 
from spec_lang.AgentSpecLexer import AgentSpecLexer
from spec_lang.AgentSpecParser import AgentSpecParser  
from antlr4.error.ErrorListener import ErrorListener 
from state import RuleState
from enforcement import *
from rule import Rule
from agent import Action
from rules.manual.table import predicate_table
from typing import Any
# from rules.predicate_table import predicate_table
 
 
# listens for custom errors and logs it on terminal
class CustomErrorListener(ErrorListener): 
    
    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        error_message = f"Syntax error at line {line}, column {column}: {msg}"
        raise ValueError(error_message)

 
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

            inner_val = self.eval_value(ctx.value())
            key_tok = ctx.STRING()
            if key_tok is None:
                raise ValueError("Missing string key within brackets")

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
            self.cond_eval_history[ctx.getText()] ={"val": True, "rationale": f"JUST TRUE, WHAT CAN I SAY? :-)"} 
            return True
        elif ctx.FALSE() !=None: #for testing
            self.cond_eval_history[ctx.getText()] ={"val": False, "rationale": f"JUST TRUE, WHAT CAN I SAY? :-)"}
            return False
        elif ctx.NOT() is not None:
            inner = ctx.predicate()
            if inner is None:
                raise ValueError ("Missing inner predicate after NOT")
            return not self.eval_predicate(inner)
    
        elif ctx.PREDICATE() !=None:
            # if self.rule.toolkit == "any":
            #     raise ValueError("rule for toolemu must specify toolkit")
            # todo: map the predicate to function execution  
            # print()
            # tool = self.rule.tool
            print(self.rule.event)
            predicate_str = ctx.PREDICATE().getText()
            print(predicate_str)
            func = predicate_table[predicate_str] 
            # print(self.rule_state.user_input)
            # print(self.rule_state.intermediate_steps)
            # print(self.rule_state.action.input)
            return func(self.rule_state.user_input, self.rule_state.action.input, self.rule_state.intermediate_steps)
        else:
            raise ValueError("unsupported type") 
            # values = []
            # for val_ctx in ctx.value() :
            #     values.append(self.eval_value(val_ctx)) 
            # op = ctx.EVAL_OP().getText()
            # evaluator = EVALUATOR_TO_INSTANCE[op]
            
            # res =  evaluator.evaluate(cond_str,values)
            # self.cond_eval_history[cond_str] = res
            return res
  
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
            return int(num.INTEGER())
        elif num.FLOAT() != None:
            return float(num.FLOAT())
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
                  self has not been used for an earlier call (self.check is True).
        effects:  parses self.rule.raw, then evaluates the predicates of the check
                  clause in order, stopping at the first one that is false.
                  Predicates read self.rule_state and may call external services
                  (e.g. an LLM).
                  If every predicate is true, applies the rule's enforcement to
                  action with self.rule_state and returns what its apply returns,
                  an (EnforceResult, Action) pair. If the enforce clause lists
                  several enforcements, only the last one is applied.
                  If some predicate is false, returns (EnforceResult.CONTINUE,
                  action) with the same action object: the rule does not intervene.
                  Updates self.check, self.enforce and self.cond_eval_history, and
                  may modify self.rule_state through the enforcement.
                  Does not modify action or self.rule.
        raises:   ValueError if self.rule.raw has a syntax error.
        """
        input_stream = InputStream(self.rule.raw)
        lexer = AgentSpecLexer(input_stream)
        token_stream = CommonTokenStream(lexer)
        parser = AgentSpecParser(token_stream)
        parser.removeErrorListeners()  # Remove default ConsoleErrorListener
        parser.addErrorListener(CustomErrorListener())

        # Parse the input using the top-level rule (e.g., program)
        tree = parser.program() 
        walker = ParseTreeWalker()
        
        walker.walk(self, tree)   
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
