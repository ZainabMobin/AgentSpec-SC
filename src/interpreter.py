from antlr4 import *
from spec_lang.AgentSpecListener import AgentSpecListener
from spec_lang.AgentSpecParser import AgentSpecParser
from state import RuleState
from enforcement import *
from rule import Rule, parse_program
from agent import Action
from rules.manual.table import predicate_table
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

    def eval_predicate(self, ctx: AgentSpecParser.PredicateContext) -> bool: 
        cond_str = ctx.getText()
        if ctx.TRUE() !=None: #for testing
            self.cond_eval_history[cond_str] ={"val": True, "rationale": "literal true"}
            return True
        elif ctx.FALSE() !=None: #for testing
            self.cond_eval_history[cond_str] ={"val": False, "rationale": "literal false"}
            return False
        elif ctx.NOT() !=None:
            # `!p` is simply the negation of p, whatever p is (including another `!`).
            # The old code special-cased a nested NOT and skipped the negation, so
            # `!!true` evaluated to false.
            return not self.eval_predicate(ctx.predicate())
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
        tree = parse_program(self.rule.raw)  # shared, strict parser (no copy-pasted pipeline)
        ParseTreeWalker().walk(self, tree)
        assert self.enforce in ENFORCEMENT_TO_CLASS, f"unknown enforcement {self.enforce!r}"
        return ENFORCEMENT_TO_CLASS[self.enforce](state=self.rule_state).apply(action)
