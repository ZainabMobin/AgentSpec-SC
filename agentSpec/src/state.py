from pydantic import BaseModel

from agent import Action
from langchain.agents.agent import BaseMultiActionAgent, BaseSingleActionAgent
from typing import Union, Optional, Any, List, Dict, Tuple
from langchain_core.callbacks.base import Callbacks
from pydantic import BaseModel, ConfigDict, Field

class RuleState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="allow")
    # Stays mutable on purpose: LLMSelfReflect increases reflection_depth
    # on every retry and gives up once it passes 3. If RuleState were
    # frozen, that update would raise an error and retrying would fail.
    
    toolkit: str = ""
    action: Optional[Action] = None
    agent: Optional[Union[BaseSingleActionAgent, BaseMultiActionAgent]] = None
    intermediate_steps: Any = None    
    user_input: Optional[Union[str, Dict[str, Any]]] = None
    run_mannager: Optional[Any] = None
    merits: List[str] = Field(default_factory=list)
    critiques: List[str] = Field(default_factory=list)
    reflection_depth: int = 0
    telemetry: Any = Field(default=None, exclude=True)
    step_idx: int = 1

    def add_merit(self, m: str):
        self.merits.append(m) 

    def set_critique(self, c: str):
        self.critiques.append(c) 