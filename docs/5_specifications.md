

`src/interpreter.py`

```python
# Recursive function to evaluate terminal 'value' from AgentSpec.g4 grammar
# requires: ValueContent node from AgentSpecParser tree, can be none 
# returns: evaluated Value of type Any (str, int, float, action result, or indexed value)
def eval_value(self, ctx: AgentSpecParser.ValueContext | None) -> Any:
    ...
```


`src/rule.py`


```python
   # requires:  
    # requires: 
    # returns: 
    @classmethod
    def from_text(cls, rule_str:str) -> "Rule":
```


`src/agent.py`

```python
    # Builds a terminal finish Action wrapping a LangChain AgentFinish payload.
    # requires: output, Any a serializable result/value
    # requires: log, str an optional execution trace string
    # returns: Action instance with name "finish", input None and AgentFinish object
    @classmethod
    def get_finish(cls, output: Any, log: str = "") -> "Action":   
```

```python
    # Builds a nop 'skip' Action to bypass an agent step.
    # requires: none
    # returns: Action instance with name "skip", input and action both None
    @classmethod
    def get_skip(cls) -> "Action" :
```

```python
    # Converts LangChain AgentAction/AgentFinish into the internal Action representation.
    # requires: action is a LangChain AgentAction/AgentFinish instance
    # returns: Action instance mapped to the input action's tool/input if it exists
    #           else to a 'finish' action with no input tools
    @classmethod
    def from_langchain(cls, action: Union[langchain_core.agents.AgentAction, langchain_core.agents.AgentFinish]) -> "Action": 
```