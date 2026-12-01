# Debugging

Status | Owner(s) | Primary Artifacts
-|-|-
Partially implemented | `Zainab Mobin` | `agentSpec/src/interpreter.py`, `agentSpec/src/rules/manual/pythonrepl.py`, `agentSpec/src/spec_lang/AgentSpec.g4` `<commit hashes>`

#### Rubric Explanation 

# Rubric Documentation


## What is Implemented

#### 1. Custom Error Logger
- Custom error listener class to log syntax errors.

### Evidence
| Claim | Evidence | Location |
| - | - | - |
| Custom ANTLR error listener surfaces syntax errors as `ValueError` | class `CustomErrorListener` has function `syntaxError()` gives descriptive line/column errors | `src/interpreter.py:16-19` |


## Log of Issues Found 

#### 1. Latent input rule bug
- Discovered latent input while running `verify_and_enforce` / `test_interpret` with the predicate_func traceback:
```bash
ValueError: Syntax error at line 6, column 0: mismatched input 'enforce' expecting '('
```
- Fixing latent input bug in test_interpret() by either using a legal defined terminal under the `predicate` clause, where `has_important_task` for tool `TodoistDeleteTask` is replaced with `involve_system_file` for the tool `PythonREPLTool`.

#### 2. Type error str for regex check

- Got error while running `eval_predicate()`:
```bash
TypeError: expected string or bytes-like object, got 'dict' in involve_system_file
```
- Action.input is of type `Any` allowing dict input from AgentAction.tool_input, but `involve_system_file()` passes tool_input directly to re.search assuming a string.
- To remove that, use pass type `string` tool_input in `text_interpret.py` for the regex predicate, this also does not remove type `Any` from AgentAction.

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Bad input caught by parse tree exception | <file / test name / commit hash> | `src/interpreter.py: line 212` |
| Type error expected string for regex checking | <file / test name / commit hash> | `src/interpreter.py:line 223`, `src/rules/manual/pythonrepl.py:line 93` |


## Notable Observations