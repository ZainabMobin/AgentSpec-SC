# Recursion

Status | Owner(s) | Primary Artifacts
-|-|-
| Partially implemented | `Zainab Mobin` | `src/interpreter.py`
| -|-|-

#### Rubric Explanation 

# Rubric Documentation

## What is Implemented

#### 1. Observation 1

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Log of Issues Found 

#### 1. Missing function for grammar evaluation
- Found missing recursive function `eval_value()` to evaluate non-terminal `value` from AgentSpec via PyLance Static Checking, in the grammar interpretation layer `src/interpreter.py`.
- `eval_value()` is implemented so the grammar nonterminal `value` is recursively dealt with.


### Evidence
| Claim | Evidence | Location |
| - | - | - |
|Missing function `eval_value()`| Static error: `Cannot access attribute eval_value() for class RuleInterpreter` |`src/interpreter.py: line 45`|

## Notable Observations