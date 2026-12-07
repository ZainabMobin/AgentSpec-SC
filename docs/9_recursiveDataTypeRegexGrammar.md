# Recursive Data Types, Regex and Grammar

Status | Owner(s) | Primary Artifacts
-|-|-
| Fully implemented | `Zainab Mobin` | `src/spec_lang/AgentSpec.g4`, `src/gen.py`, `src/interpreter.py`
-|-|-

#### Rubric Explanation 

# Rubric Documentation

## Existing Code


### Evidence
| Claim | Evidence | Location |
|---|---|---|
| <what exists> | <file / test name / commit hash> | <path:line> |


## Audit, issues found and Changes / Additions

#### 1. Missing function 
- Recursive function `eval_value()` called in to evaluate non-terminal `value` from AgentSpec via PyLance Static Checking, was not defined anywhere.

#### 2. Grammar mismatch
- Mismatch in trigger rule, `AgentSpec.g4` states it to be a text-based clause `triggerClause: TRIGGER event`, while `gen.py` contains obsolete definition `triggerClause: TRIGGER toolkit DOT tool`.  
- `eval_value()` must be implemented so the grammar nonterminal `value` is recursively dealt with in the interpreter file.

### Evidence

| Claim | Evidence | Location |
| - | - | - |
| Inconsistent grammar definitions | triggerClause parses differently | `src/spec_lang/AgentSpec.g4: line 49`, `src/gen.py: line 51` |
| Updated `test_interpret()` fixture to use a grammar-valid `PREDICATE` and matching `str` `tool_input` | Replaced invalid `has_important_task` / `dict` input with `involve_system_file` and `PythonREPLTool` string payload | `src/interpreter.py:212-227` |


## Notable Observations

- `gen.py` contains obsolete trigger clause with DOT as the rule, giving static errors and giving consistency issues that prevent the project to run. Initially set to overwrite AgentSpec.g4 grammar, runing would break it with outdated grammar and sunsequently span across the ANTLR generated Parser, Interpreter and Lexer files
