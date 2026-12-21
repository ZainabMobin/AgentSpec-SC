# Specifications

Status | Owner(s) | Primary Artifacts
|-|-|-|
| Partially Implemented | `Zainab Mobin` | `src/interpreter.py`, `src/rule.py`, `src/agent.py`
| Implemented | `Arslan Ali` | `agentSpec/src/rule.py`, `agentSpec/src/interpreter.py`, `agentSpec/src/enforcement.py`, `agentSpec/src/controlled_agent_excector.py`
|-|-|-|

#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence (Zainab Mobin)
| Claim | Evidence | Location |
| - | - | - |


## Audit, issues found and Changes 

### Zainab Mobin

#### 1. Specifications for added function `eval_value()`
- A function `eval_value()` written in `src/interpreter.py` parsed the non-terminal **value** from the grammar.
- Parameter and return types were declared as well as `@requires`, `@returns` clauses in specifications


#### 2. Specifications for classmethods

Type declarations and Specifications with `@requires`, `@returns` clauses were written for classmethods:

-  `from_text()` from `src/rule.py`, used to return `Rule` instance populated with raw text, event name and rule identifier
- `get_finish()` from `src/agent.py`, that builds a terminal finish `Action` instance wrapping a LangChain `AgentFinish` object as payload.
- `get_skip()` from `src/agent.py` that builds a nop 'skip' `Action` instance to bypass an agent step.
- `from_langchain()` from `src/agent.py` that converts the LangChain `AgentAction`/`AgentFinish` in an `Action` instance.


### Arslan Ali

#### 1. Specifications for the core rule-checking functions

Docstring specs (`requires:` / `effects:`, as in the 6.102 specifications lecture) were added to the functions below. Only docstrings changed, no behaviour was modified.

- `Rule.triggered`, `Rule.trigger_finished` and `Rule.from_text` in `agentSpec/src/rule.py`
- `RuleInterpreter.verify_and_enforce` in `agentSpec/src/interpreter.py`
- `Enforcement.apply` (the general contract), plus `Skip.apply`, `Stop.apply`, `UserInspection.apply` and `LLMSelfReflect.apply` in `agentSpec/src/enforcement.py`
- `ControlledAgentExecutor.validate_and_enforce` in `agentSpec/src/controlled_agent_excector.py`

Each spec says what the caller must provide (`requires`) and what the function does and does not change (`effects`). The specs state mutation explicitly, for example that `LLMSelfReflect.apply` builds the extended input on a copy and only changes `reflection_depth`.

### Evidence (Zainab Mobin)
| Claim | Evidence | Location |
|-|-|-|
| Added specs for function `eval_value()` | `@requires`, `@returns` clauses added with type declaration in PyLance | `src/interpreter.py: line 42` |
| Added specs for classmethods `from_text()` and `get_finish(), get_skip(), from_langchain()` | `@requires`, `@returns` clauses added with type declaration in PyLance | `src/rule.py: line 36`,  `src/agent.py: line 24, 32, 41`|


### Evidence (Arslan Ali)
| Claim | Evidence | Location |
|-|-|-|
| Specs for the rule trigger and parsing functions | `requires:` / `effects:` docstrings | `agentSpec/src/rule.py` (`triggered`, `trigger_finished`, `from_text`) |
| Spec for rule evaluation | `requires:` / `effects:` docstring | `agentSpec/src/interpreter.py` (`verify_and_enforce`) |
| Specs for all enforcement actions | one general contract on `Enforcement.apply` and one spec per subclass | `agentSpec/src/enforcement.py` |
| Spec for the executor's enforcement loop | `requires:` / `effects:` docstring | `agentSpec/src/controlled_agent_excector.py` (`validate_and_enforce`) |

## Notable Observations
- The specs were written from how the code behaves today and were the base for the partition tests (see `3_testing.md`). Writing them showed that `from_text()` takes the last rule when the text holds several, and that `triggered()` needs a `str`, not a dict.
