from dataclasses import dataclass
from typing import Any
from langchain_core.agents import AgentAction

from agent import Action
from interpreter import RuleInterpreter
from rule import Rule
from state import RuleState


@dataclass
class RuleEvalOutcome:
    rule_text: str
    tool_input: str
    intermediate_steps: list[Any]
    checked: bool
    enforced_mode: str
    result: Any


def run_rule_case(rule_text: str, tool_input: str, tool_name: str = "PythonREPLTool",
    user_input: str = "", intermediate_steps: list[Any] | None = None, ) -> RuleEvalOutcome:
    
    steps = list(intermediate_steps) if intermediate_steps is not None else []
    parsed_rule = Rule.from_text(rule_text)
    action = Action.from_langchain(AgentAction(tool=tool_name, tool_input=tool_input, log=""))
    
    state = RuleState( action=action, agent=None, intermediate_steps=steps, user_input=user_input, )
    interp = RuleInterpreter(parsed_rule, state)
    out = interp.verify_and_enforce(action)
    
    return RuleEvalOutcome( rule_text=rule_text.strip(), tool_input=tool_input, intermediate_steps=steps, 
        checked=bool(interp.check), enforced_mode=getattr(interp, "enforce", ""), result=out)