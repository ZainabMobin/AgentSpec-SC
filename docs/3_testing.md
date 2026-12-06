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

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Added test suite with partitioning | 5 partitions with give way to 2 combined test cases | `src/test/test_inspect_remote_download.py` |

## Notable Observations