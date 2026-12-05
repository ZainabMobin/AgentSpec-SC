
# Software Principles and UML Diagrams

Status | Owner(s) | Primary Artifacts
-|-|-
| Partially Implemented | `Zainab Mobin` | `src/rule.py`, `src/agent.py`
| Partially Implemented | `Zainab Mobin` | Whole codebase (UMLs)
-|-|-

#### Rubric Explanation 

# Rubric Documentation

## What is Implemented

#### 1. Hardcoded return class 

- Classmethods `from_text` in `src/rule.py` and `get_finish(), get_skip(), from_langchain()` in `src/agent.py`, return instance of the hardcoded class (such as Rule) instead of the caller class.

```python
@classmethod
def from_text(cls, rule_str:str) -> "Rule":
    ...
    return Rule(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 ```

### Evidence
| Claim | Evidence | Location |
| - | - | - |
| Hardcoded return class types in classmethods | Return classes of type `Rule`, `Action`  | `src/rule.py: line 36`, `src/agent.py: line(s) 24, 32, 40` |


## Log of Issues/Implementation Gaps Found 

#### 1. Hardcoding instead of Polymorphism in return type

- The functions are changed to return ageneric class `cls()`. If a class inherits from Rule, say CustomRule and CustomRule.from_text() is called, a class of type CustomRule is returned instad of Rule.

```python
@classmethod
def from_text(cls, rule_str:str) -> "Rule":
    ...
    return cls(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 ```

- Similarly for other factory methods in `src/agent.py`, replacing Hardcoded return type `Action` with `cls()` ensures class children are successfully catered to.

#### 2. Insufficient diagrams 
Understanding the codebase for first timers is challenging. THe following UML diagrams are prepared for better documentation:

![Runtime Overview of the system](img/runtimeOverview.drawio.svg)

*Figure: Runtime Overview of the system, spanning build, runtime and external environment*

#### 3. Modular approach for testing
- Explicit python modules (with the file `__init__.py`) have not been created.
- `src/` has been declared a module so that functions/classes in its files can be easily imported, facilitating creation of helper functions for testing
- This is done for RuleInterpreter class from the file `src/interpret.py`, to be used by `src/test/testPredicate.py`


### Evidence
| Claim | Evidence | Location |
-|-|-
| Add Polymorphism for return type | return cls() instead of hardcoded Rule/Agent |`src/rule.py: line 36`, `src/agent.py: line(s) 24, 32, 40`|
| Missing UML diagrams | Created on `draw.io`, spanning multiple layers of the codebase| added in folder `/docs/img/`
Declare python models for class imports | creation of `__init__.py` in `src/` | `src/` folder, `src/test/testPredicate.py`

## Notable Observations