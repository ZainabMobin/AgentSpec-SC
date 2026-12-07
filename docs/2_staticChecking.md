# Static Checking

Status | Owner(s) | Primary Artifacts
-|-|-
| Fully Implemented | `Zainab Mobin` | `src/interpreter.py`, `src/rule.py`, `src/agent.py` 
-|-|-

#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Audit, issues found and Changes 

#### 1. Missing function
- Missing `eval_value` function in `src/interpreter.py`, requires writing it
```bash
Cannot access attribute "eval_value" for class "RuleInterpreter" Pylance(ReportAttributeAccessIssue)
```
- Resolved by implementing the recursive function in `src/interpreter.py`

#### 2. Parameter type mismatch

- Missing classmethod declaration in `src/rule.py` and self `cls` cause passed parameter rule to be resolved as type "String" instead of "Rule" when called in `src/interpreter.py` gave the error:

```bash
Argument of type String literal cannot be assigned to parameter of type "Rule" Pylance(ReportArgumentType)
```

- Similarly other factory methods in `src/agent.py` suffer from parameter and return type declaration.
- Explicitly declared types so static errors are resolved: 

```python
@classmethod
def from_text(cls, rule_str:str) -> "Rule":
    ...
```

#### 3. Unknown attributes for empty class `TerminalNode`

- Upon function calls from TerminalNode, we get the following error:
```bash
Cannot access attribute "getText" for class "TerminalNode" PyLance(reportAttributeAcrossIssue)
```
- In static analysis (Pylance): Because TerminalNode in Tree.py is just class TerminalNode(ParseTree): pass without a getText stub or method signature on TerminalNode itself, Pylance only sees TerminalNode (not TerminalNodeImpl) and flags getText as unknown.

- At runtime: addTokenNode in ParserRuleContext.py creates a TerminalNodeImpl(token) instance and attaches it as a child of the rule context. When code calls .getText() on child, Python looks up getText on TerminalNodeImpl (which inherits from TerminalNode and defines getText(self) directly) and returns self.symbol.text.

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Missing function | Static error PyLance attribute not found | `src/interpreter.py: line 45` |
| Input parameter type mismatch | Classmethod has no self param, others have no type declared | `src/rule.py: line 36` |
|Unknown attributes for empty `terminalNode` | Inherited class attributes and functions from runtime `TerminalNodeImpl` |`/venv/lib/python3.12/site-packages/antlr4/tree/Tree.py: line 26, 82`|

## Notable Observations