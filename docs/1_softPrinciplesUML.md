
# Software Principles and UML Diagrams

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Zainab Mobin` | `src/rule.py`, `src/agent.py`

#### Rubric Explanation 

# Rubric Documentation

## What is Implemented

#### 1. Observation 1

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Log of Issues/Implementation Gaps Found 

#### 1. Hardcoding instead of Polymorphism in return type

- Classmethods return instance of of the hardcoded class (such as Rule) instead of the caller class.
- The functions are changed to return ageneric class `cls()`. If a class inherits from Rule, say CustomRule and CustomRule.from_text() is called, a class of type CustomRule is returned instad of Rule.

```python
@classmethod
def from_text(cls, rule_str:str) -> "Rule":
    ...
    return cls(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 ```

- Similarly for other factory methods in `src/agent.py`, replacing Hardcoded return type `Action` with `cls()` ensures class children are successfully catered to.

### Evidence
| Claim | Evidence | Location |
-|-|-
| Add Polymorphism for return type | return cls() instead of hardcoded Rule/Agent |`src/rule.py: line 36`, `src/agent.py: line(s) 24, 32, 40`|

## Notable Observations