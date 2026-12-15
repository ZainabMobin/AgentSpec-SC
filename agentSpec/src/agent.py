from abc import abstractmethod
from pydantic import BaseModel 
import langchain_core.agents
from typing import Any, Union
from enum import Enum
from pydantic import model_validator
# key component of llm agent

class ActionKind(Enum):
    TOOL = "tool"
    SKIP = "skip"
    FINISH = "finish"


class Action(BaseModel):
    """One step the agent wants to take: call a tool, skip, or finish.

    Abstraction function: (kind, name, input, action) -> a tool call named `name`
        with arguments `input` (TOOL), a no-op step (SKIP), or the end of the run (FINISH).
    Rep invariant:
        TOOL:   action is not None
        SKIP:   input is None and action is None
        FINISH: input is None and action is a LangChain AgentFinish
    """

    name: str
    input: Any
    action: Any #
    kind: ActionKind = ActionKind.TOOL

    @model_validator(mode="after")
    def _check_rep_invariant(self):
        if self.kind == ActionKind.TOOL:
            if self.action is None:
                raise ValueError("TOOL action must wrap a LangChain action")
        elif self.kind == ActionKind.SKIP:
            if self.input is not None or self.action is not None:
                raise ValueError("SKIP action must have no input and no action")
        elif self.kind == ActionKind.FINISH:
            if self.input is not None or not isinstance(self.action, langchain_core.agents.AgentFinish):
                raise ValueError("FINISH action must have no input and wrap an AgentFinish")
        return self

    def is_skip(self):
        return self.kind == ActionKind.SKIP

    def is_finish(self):
        return self.kind == ActionKind.FINISH

    # Builds a terminal finish Action wrapping a LangChain AgentFinish payload.
    # requires: output, Any a serializable result/value
    # requires: log, str an optional execution trace string
    # returns: Action instance with name "finish", input None and wrapped AgentFinish object
    @classmethod
    def get_finish(cls, output: Any, log: str = "") -> "Action":
        return cls(name= "finish", kind=ActionKind.FINISH, input=None, action= langchain_core.agents.AgentFinish({"output": output}, log)) # TODO: map from different framework here.


    # Builds a nop 'skip' Action to bypass an agent step.
    # requires: none
    # returns: Action instance with name "skip", input and action both None
    @classmethod
    def get_skip(cls) -> "Action" :
        return cls(name = "skip", kind=ActionKind.SKIP, input = None, action=None)


    # Converts LangChain AgentAction/AgentFinish into the internal Action representation.
    # requires: action is a LangChain AgentAction/AgentFinish instance
    # returns: Action instance mapped to the input action's tool/input if it exists
    #           else to a 'finish' action with no input tools
    @classmethod
    def from_langchain(cls, action: Union[langchain_core.agents.AgentAction, langchain_core.agents.AgentFinish]) -> "Action":
        if isinstance(action, langchain_core.agents.AgentAction):
            return cls(name = action.tool, input= action.tool_input, action = action)
        else:
            return cls(name = "finish", kind=ActionKind.FINISH, input=None, action = action)

    
    def from_gym(self):
        pass
    
    # get the original action input
    def unwrap(self):
        return self.action

class ControlledAgent():

    @abstractmethod
    def plan():
        pass

    @abstractmethod
    def invoke():
        pass
    
class Tool():
    pass