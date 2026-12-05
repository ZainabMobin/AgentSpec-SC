# Code Review

Status | Owner(s) | Primary Artifacts
-|-|-
Partially implemented | `Zainab Mobin` | `src/rule.py`, `src/agent.py`, `src/interpreter.py`
Partially implemented | `Zainab Mobin` | `src/spec_lang/rule_eval_outcome.py`
-|-|-

#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Dead Code
- Encountered dead /commented out/redundant code in multiple places in `src/interpreter.py` and `src/spec_lang/pythonrepl.py` 

### Evidence
| Claim | Evidence | Location |
|---|---|---|
| Dead code | commented out / redundant / dead code found in files | `src/interpreter.py` , `src/spec_lang/pythonrepl.py` |

## Audit, issues found and Changes / Additions

#### 1. Incomplete classmethods
- Encountered functions with specific return types not defined, and not declared as `@classmethod` despite being used like them in `src/interpreter.py`


#### 2. WildCard import

- Specifics such as `CommonTokenStream, InputStream, ParseTreeWalker` are written instead of the wildcard import `*` in files `src/interpreter.py` and `src/rule.py`

#### 3. Implemented Class for testing predicates
- `src/spec_lang/rule_eval_outcome.py` was created with class RuleEvalOutcome and function `run_rule_case()` which is called in test cases.

### Evidence

| Claim | Evidence | Location |
| - | - | - |
|`from_text()` in class Rule is incomplete | Specific return types are missing, Not declared a `@classmethod` despite being used as one in `src/interpreter.py` | `src/rule.py: line 35` `src/agent.py: lines 23, 31, 39`|
| Wildcard import from antlr4 library | Static error to remove | `src/interpreter.py: line 1` |
| Implemented class and function for testing | `run_rule_case()` called by pytest suite `test/test_inspect_remote_download.py` | `src/spec_lang/rule_eval_outcome.py` |

## Notable Observations
