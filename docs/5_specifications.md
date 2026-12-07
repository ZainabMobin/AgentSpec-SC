# Specifications

| Status | Owner(s) | Primary Artifacts |
|-|-|-|
| Partially Implemented | `Zainab Mobin` | `src/interpreter.py`, `src/rule.py`, `src/agent.py` |
| Implemented | `Arslan Ali` | `src/rule.py`, `src/interpreter.py`, `src/enforcement.py`, `src/controlled_agent_excector.py`, `src/rules/manual/terminal.py` |

#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence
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

Docstring specs (`requires:` / `effects:`, as in the 6.102 specifications lecture) were added to the functions below. Only docstrings changed; no code was modified. Tests are written from these specs.

- `Rule.triggered`, `Rule.from_text`, `Rule.trigger_finished` in `src/rule.py`
- `RuleInterpreter.verify_and_enforce` in `src/interpreter.py`
- `Enforcement.apply` (general contract), plus `Skip.apply`, `Stop.apply`, `UserInspection.apply`, `LLMSelfReflect.apply` in `src/enforcement.py`
- `ControlledAgentExecutor.validate_and_enforce` in `src/controlled_agent_excector.py`
- `is_destructive` in `src/rules/manual/terminal.py` (template for the other predicates)

### Evidence

#### Zainab Mobin
| Claim | Evidence | Location |
|-|-|-|
| Added specs for function `eval_value()` | `@requires`, `@returns` clauses added with type declaration in PyLance | `src/interpreter.py: line 42` |
| Added specs for classmethods `from_text()` and `get_finish(), get_skip(), from_langchain()` | `@requires`, `@returns` clauses added with type declaration in PyLance | `src/rule.py: line 36`,  `src/agent.py: line 24, 32, 41`|

#### Arslan Ali
| Claim | Evidence | Location |
|-|-|-|
| Added specs for the core functions listed above | `requires:` / `effects:` docstrings under each function | `src/rule.py`, `src/interpreter.py`, `src/enforcement.py`, `src/controlled_agent_excector.py`, `src/rules/manual/terminal.py` |
| Only docstrings were changed | Diff of original vs edited files shows added docstring lines only (plus one old one-line docstring replaced on `UserInspection.apply`) | all files above |

## Notable Observations

### Arslan Ali

Found while writing the specs, by reading the code (it was not run). The specs describe the intended behaviour, so tests may fail on these until the code is fixed.

1. **`LLMSelfReflect.apply` modifies `state.user_input`.** It changes the caller's dict in place instead of a copy. Fix: copy the dict first.
2. **`validate_and_enforce` passes bad input to `Rule.triggered`.** `triggered` needs a `str`, but `action.input` is `None` for finish actions and often a dict for tool calls, which crashes on `.strip()`.
3. **The `SELF_REFLECT` path returns a LangChain object, not an `Action`.** `validate_and_enforce` then calls `.is_finish()` on it and fails.
