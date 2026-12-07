# Specifications

Status | Owner(s) | Primary Artifacts
|-|-|-|
| Partially Implemented | `Zainab Mobin` | `src/interpreter.py`, `src/rule.py`, `src/agent.py`
|-|-|-|

#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Audit, issues found and Changes 

#### 1. Specifications for added function `eval_value()`
- A function `eval_value()` written in `src/interpreter.py` parsed the non-terminal **value** from the grammar.
- Parameter and return types were declared as well as `@requires`, `@returns` clauses in specifications


#### 2. Specifications for classmethods

Type declarations and Specifications with `@requires`, `@returns` clauses were written for classmethods:

-  `from_text()` from `src/rule.py`, used to return `Rule` instance populated with raw text, event name and rule identifier
- `get_finish()` from `src/agent.py`, that builds a terminal finish `Action` instance wrapping a LangChain `AgentFinish` object as payload.
- `get_skip()` from `src/agent.py` that builds a nop 'skip' `Action` instance to bypass an agent step.
- `from_langchain()` from `src/agent.py` that converts the LangChain `AgentAction`/`AgentFinish` in an `Action` instance.


### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Added specs for function `eval_value()` | `@requires`, `@returns` clauses added with type declaration in PyLance | `src/interpreter.py: line 42` |
| Added specs for classmethods `from_text()` and `get_finish(), get_skip(), from_langchain()` | `@requires`, `@returns` clauses added with type declaration in PyLance | `src/rule.py: line 36`,  `src/agent.py: line 24, 32, 41`|

## Notable Observations
