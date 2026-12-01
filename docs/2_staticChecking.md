

Missing `eval_value` function in `arc/interpreter.py`, requires writing it


Got these static errors: 

[](./img/2-getText-error.png)

[](./img/2-missing-eval_value.png)

[](./img/2-empty-Tree.png)

[](./img/2-TerminalNodeImpl.png)


At runtime: addTokenNode in ParserRuleContext.py creates a TerminalNodeImpl(token) instance and attaches it as a child of the rule context. When your code calls .getText() on that child node, Python looks up getText on TerminalNodeImpl (which inherits from TerminalNode and defines getText(self) directly) and returns self.symbol.text.

In static analysis (Pylance): Because TerminalNode in Tree.py is just class TerminalNode(ParseTree): pass without a getText stub or method signature on TerminalNode itself, Pylance only sees TerminalNode (not TerminalNodeImpl) and flags getText as unknown.


![alt text](./img/2-missing-classmethod.png)
Figure: 

Missing classmethod declaration in `src/rule.py`, causing parameter passed rule to be resolved as type String instead of Rule when called in `src/interpreter.py` 

 Old Declaratio | new Declaration
-|-
` def from_text(rule_str): ` | `@classmethod `
`...` | `def from_text(cls, rule_str:str) -> "Rule":`


Similarly for other factory methods in `src/agent.py`