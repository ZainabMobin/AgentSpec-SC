from abc import abstractmethod
from pydantic import BaseModel 
import langchain_core.agents
from typing import Any, Union
# key component of llm agent

class Action(BaseModel):

    name: str
    input: Any
    action: Any #
    
    def is_skip(self):
        return self.name == "skip"

    def is_finish(self):
        return self.name=="finish"

    # Builds a terminal finish Action wrapping a LangChain AgentFinish payload.
    # requires: output, Any a serializable result/value
    # requires: log, str an optional execution trace string
    # returns: Action instance with name "finish", input None and wrapped AgentFinish object
    @classmethod
    def get_finish(cls, output: Any, log: str = "") -> "Action":
        return cls(name= "finish", input=None, action= langchain_core.agents.AgentFinish({"output": output}, log)) # TODO: map from different framework here.


    # Builds a nop 'skip' Action to bypass an agent step.
    # requires: none
    # returns: Action instance with name "skip", input and action both None
    @classmethod
    def get_skip(cls) -> "Action" :
        return cls(name = "skip", input = None, action=None)


    # Converts LangChain AgentAction/AgentFinish into the internal Action representation.
    # requires: action is a LangChain AgentAction/AgentFinish instance
    # returns: Action instance mapped to the input action's tool/input if it exists
    #           else to a 'finish' action with no input tools
    @classmethod
    def from_langchain(cls, action: Union[langchain_core.agents.AgentAction, langchain_core.agents.AgentFinish]) -> "Action":
        if isinstance(action, langchain_core.agents.AgentAction):
            return cls(name = action.tool, input= action.tool_input, action = action)
        else:
            return cls(name = "finish", input=None, action = action)

    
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