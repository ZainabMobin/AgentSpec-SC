


**Polymorphism / Inheritance / Abstraction**

Instead of returning hardcoded Rule, we return cls. If a class inherits from Rule, say CustomRule and CustomRule.from_text() is called, a class of type CustomRule is returned instad of hardcoded Rule.  

```python
    # requires: rule_str, non-empty DSL rule string from Grammar AgentSpec.g4
    # returns: Rule instance populated with raw text, event name and rule identifier
    @classmethod
    def from_text(cls, rule_str:str) -> "Rule":
        ...
        return cls(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 ```


Similarly for other factory methods in `src/agent.py`, replacing cls with Hardcoded `Action` ensures class children are successfully catered to.