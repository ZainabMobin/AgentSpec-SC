# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
 Partially Implemented| `Zainab Mobin` |`src/spec_lang/AgentSpec.g4`, `src/rules/manual/pythonrepl.ar`, `src/rules/manual/pythonrepl.py`, `src/rules/manual/table.py`

#### Rubric Explanation 

Instead of expanding core grammar production rules in AgentSpec.g4, the little language (meta) was extended at the predicate terminal level. The new predicate symbol was added in the rule stanza `pythonrepl.ar`, callable function as well as runtime check registry in `pythonrepl.py`, which is later populated in the predicate lookup table `table.py`.


# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Audit, issues found and Changes / Additions

#### 1. 
- Added `@inspect_remote_file_download` rule in `pythonrepl.ar` targeting PythonREPL and checking the download_remote_file predicate terminal with user_inspection enforcement.
- Implemented `download_remote_file()` in `pythonrepl.py` to detect remote download patterns.


### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Added predicate `remote_file_download` | added in grammar, implmented callable function and defined ruleset | `src/spec_lang/AgentSpec.g4: line 25`, `src/rules/manual/pythonrepl.ar: line 277`, `src/rules/manual/pythonrepl.py: 573` |

## Notable Observations