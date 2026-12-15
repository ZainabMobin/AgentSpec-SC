# ADTs and Invariants

| Status | Owner(s) | Primary Artifacts |
|-|-|-|
| Implemented (on branch `adts-invariants`, not yet merged) | `Arslan Ali` | `agentSpec/src/agent.py`, `agentSpec/test/test_action_adt.py` |

#### Rubric Explanation

An abstract data type (ADT) is defined by what you can do with it, not by how it is stored inside. Two ideas make an ADT trustworthy:

- **Abstraction function:** says what the stored data stands for.
- **Rep invariant:** a rule about the stored data that must be true for every object, always. If the type can never be built in a broken state, the code that uses it doesn't need to double-check it.

# Rubric Documentation

## Existing Code

#### 1. `Action` is the ADT for one agent step
`Action` represents one thing the agent wants to do: call a tool, skip, or finish. The rule engine checks every `Action` before it runs.

#### 2. The kind of step was hidden in the name
`is_skip()` and `is_finish()` compared `name` to the strings `"skip"` and `"finish"`. So `name` held two things at once: the tool's name and the kind of step. Nothing stopped an inconsistent object, like a skip with an input.

## Audit, issues found and Changes

#### 1. Separate `kind` field
Added an enum `ActionKind` with `TOOL`, `SKIP` and `FINISH`. `is_skip()` and `is_finish()` now check `kind`. A real tool called `finish` or `skip` is now treated as a tool. The three builders (`get_skip`, `get_finish`, `from_langchain`) set the kind.

#### 2. Rep invariant, checked on creation
| Kind | Must be true |
|-|-|
| `TOOL` | `action` is not `None` |
| `SKIP` | `input` and `action` are both `None` |
| `FINISH` | `input` is `None` and `action` is a LangChain `AgentFinish` |

A pydantic validator raises `ValueError` if these are broken, so an invalid `Action` can't exist.

#### 3. Abstraction function documented
The class docstring says what each `(kind, name, input, action)` combination stands for.

#### 4. Tests
`test_action_adt.py` covers tools named `finish` and `skip`, the three builders, and one case for each broken invariant.

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| A tool named `finish` or `skip` is no longer mistaken for a control step | `test_tool_named_finish_is_still_a_tool`, `test_tool_named_skip_is_still_a_tool` | `test/test_action_adt.py` |
| Builders set the right kind | `test_builders_set_the_right_kind` | `test/test_action_adt.py` |
| Broken combinations are rejected | `test_skip_with_input_is_rejected`, `test_finish_without_agentfinish_is_rejected`, `test_tool_without_action_is_rejected` | `test/test_action_adt.py` |
| Invariant and abstraction function are written down | Class docstring | `src/agent.py` |

## Notable Observations
- The invariant is only checked when an `Action` is created. Fields can still be reassigned afterwards. Making `Action` frozen would close that gap, but it was left out to keep this change small.
- `name` is still set to `"finish"` and `"skip"` for those kinds, so older code that prints or logs the name keeps working. Only the checks use `kind`.
- Existing tests in `agentSpec/test/` still pass with this change.