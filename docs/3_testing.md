# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Zainab Mobin` | `src/test/test_inspect_remote_download.py`


#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Audit, issues found and Changes 

#### 1. Test Suite for predicate `inspect_remote_download`

- Ran pytest test suite, where the function written matches different verisons of code download, such as by standard python APIs, terminal commands or subprocess list of parameters. 
- Since triggered enforcement called input() for user-inspection defined in the rule, an OSError was raised under pytest's captured stdin. 

```bash
FAILED test/test_inspect_remote_download.py:: - OSError: pytest: reading from stdin while output is captured!  Consider using `-s`.
```
- This was resolved by mocking builtins.input with the help of monkeypatch, setting it to "yes"
- Broadened `curl`/`wget` matching to support `subprocess` argument lists alongside string commands
-  separated direct non-`str`/`None` checks for the callable function, from `run_rule_case()` dict edge cases as the Agent accepts input as type str or dict only, while the callable functions have checks against other types.

#### 2. Test Suite for `inspect_archive_creation` (predicate `create_archive_file`)

- Uses the same partitioning and `monkeypatch` with "yes" stub
- Separates `run_rule_case()` from callable `create_archive_file()` 
- Covers false positive on extraction commands that matched compressed files. The regex is adjusted to match a specific create flag as `-c`, `--create` etc.

#### 3. Test Suite for `inspect_env_variable_access` (predicate `read_env_vars`)

- Uses the same partitioning and `monkeypatch` with "yes" stub
- Similar seperation of agent-invoking function and direct callable `read_env_vars()`

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Created test suite based on similar partitioning criteria | 5 partitions with give way to 4 combined test cases, with each string from the input run separately | `src/test/test_inspect_remote_download.py` |
| Added extraction false positive in benign-code partition | Parametrized valid, benign, and edge tests | `test/test_inspect_archive_file_creation.py` |
| Avoided extraction false positives while matching list-form `zip` calls | Create-flag check on `tar` and list-safe `zip` pattern | `src/rules/manual/pythonrepl.py` |

## Notable Observations