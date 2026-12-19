# Mutability and Immutability

| Status | Owner(s) | Primary Artifacts |
|-|-|-|
| Implemented | `Arslan Ali` | `agentSpec/src/rule.py`, `agentSpec/src/enforcement.py`, `agentSpec/src/controlled_agent_excector.py`, `agentSpec/src/state.py` |

#### Rubric Explanation

A mutable object can be changed after it is created. An immutable one cannot. Immutable objects are safer to share, because no other part of the program can change them by surprise.

# Rubric Documentation

## Existing Code

#### 1. A rule could be changed after parsing
`Rule` allowed its `id`, `event` and `raw` text to be reassigned.

#### 2. Shared objects could be changed by accident
`LLMSelfReflect` added feedback straight into the `user_input` dictionary, and `initialize_controlled_agent` used a list as a default argument.

## Audit, issues found and Changes

#### 1. `Rule` is now immutable
Added `frozen=True`. Trying to reassign a field now raises an error.

#### 2. `LLMSelfReflect` works on a copy
The dictionary is copied before the feedback is added, so the original stays the same.

#### 3. Removed the mutable default argument
`rules=[]` creates one list that every call shares. It is now `None` by default, and the caller's list is copied. We did not see a bug from this, it removes a risk.

#### 4. `RuleState` stays mutable on purpose
`reflection_depth` goes up on every retry and stops the retries once it reaches `reflection_limit` (3). A frozen `RuleState` could not do this.

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| `Rule` is immutable | `model_config = ConfigDict(frozen=True)` | `agentSpec/src/rule.py` |
| Original input is not changed | `dict(ctx.user_input)` | `agentSpec/src/enforcement.py` |
| No shared default list | `rules: Optional[List[Rule]] = None` and `list(rules)` | `agentSpec/src/controlled_agent_excector.py` |
| `RuleState` mutability is intentional | Comment under the class | `agentSpec/src/state.py` |

## Notable Observations
- The retry path of `LLMSelfReflect` still returns the raw action from the LangChain agent, not an `Action`. That is outside this change and was left as it is.
- The copy of `user_input` is a shallow copy. This is enough here because only the `"input"` string is replaced.
