# Parser Generators and ANTLR

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Farhan Sajid` | `agentSpec/src/spec_lang/AgentSpec.g4`, generated `AgentSpecLexer.py` / `AgentSpecParser.py`, `agentSpec/src/rule.py`, `agentSpec/src/interpreter.py`

#### Rubric Explanation 

AgentSpec rules are parsed by a parser that ANTLR 4.13.2 generates from the grammar `AgentSpec.g4`. The generated lexer, parser and listener are committed in `agentSpec/src/spec_lang/`, together with the ANTLR jar used to build them. `Rule.from_text()` walks the parse tree with a listener (`RuleParser`) to pull out the rule id and trigger event, and `RuleInterpreter` walks it again to evaluate `check` and `enforce` clauses. This section records how the grammar and the generated parser were changed and the parser bugs that were found.

# Rubric Documentation

## Existing Code

#### 1. Grammar and generated parser
- Lexer rules (keywords, `PREDICATE`, `ENFORCEMENT`, `IDENTIFIER`, literals) and parser rules (`program`, `rule`, `triggerClause`, `event`, `checkClause`, `predicate`, `enforceClause`, `value`) live in one combined grammar.
- Every predicate name is a literal alternative of the `PREDICATE` lexer token, so each new predicate needs a grammar edit and a regenerated lexer.
- Regenerate from the repository root with:
```bash
java -jar agentSpec/src/spec_lang/antlr-4.13.2-complete.jar -Dlanguage=Python3 agentSpec/src/spec_lang/AgentSpec.g4
```
  Running it from the repository root keeps the same header path in the generated files, so the diff stays small.

#### 2. Error handling
- `interpreter.py` installs a strict `CustomErrorListener` that turns syntax errors into `ValueError`, but `Rule.from_text()` builds its own parser without it, so a bad rule is reported only as a console message and then fails later.

### Evidence
| Claim | Evidence | Location |
| - | - | - |
| Predicate names are lexer keywords | `PREDICATE: 'involve_system_file' \| ...` | `agentSpec/src/spec_lang/AgentSpec.g4:25-26` |
| `from_text` has no error listener | parser built without `addErrorListener` | `agentSpec/src/rule.py:36-46` |
| Interpreter has a strict listener | `parser.addErrorListener(CustomErrorListener())` | `agentSpec/src/interpreter.py:17, 189` |


## Audit, issues found and Changes 

#### 1. Lexer rule ordering bug (fixed on branch `debugging-fixes`)
- A word probe through the lexer showed `finish`, `state_change`, `before_action` and `after_action` coming out as `IDENTIFIER`, never as their keyword tokens, while `any` and `stop` lexed correctly.
- Cause: when two lexer rules match the same text with the same length, ANTLR picks the one written first, and these four keyword rules come after `IDENTIFIER`. The `event` parser rule also never lists `ANY`, so `trigger any` is a syntax error even though `Rule.triggered` handles `"any"`.
- Fix: moved the keyword rules above `IDENTIFIER` with a comment on why order matters, added `ANY` to `event`, regenerated the parser with the 4.13.2 jar, and added `test_keywords_lex_as_keywords` and `test_trigger_any_parses_and_matches_everything`.
- Still present on `main` (`AgentSpec.g4:30-37, 56`).

#### 2. One strict parse entry point (fixed on branch `debugging-fixes`)
- The lexer/parser pipeline was copy-pasted in `rule.py`, `interpreter.py` and `spec_lang/test_parse.py`, and only two copies used the strict listener.
- Fix: a single `parse_program()` in `rule.py` with a strict listener on both lexer and parser, used by every caller. `from_text` now raises `RuleSyntaxError` with line and column.
- This exposed that 30 of the 42 rules in `rules/manual/*.ar` do not parse (dotted triggers, empty `check`, predicates missing from `PREDICATE`, `trigger turn on`). Listed as open, not fixed.

#### 3. Extending the `PREDICATE` token (branch `farhan-assignment2-rules`)
- Added `access_temp_path`, `use_wildcard_glob` and `use_sleep_delay` to the `PREDICATE` token and regenerated `AgentSpecLexer.py` / `AgentSpecLexer.interp` with the command above. The parser rules did not change.
- Merge note: `arslan-assignment2-rules` edits the same token line and generated lexer. The second branch to merge must combine both name lists and regenerate, not take one side of the generated file.

#### 4. Token node passed where text is expected (found by tests, fixed)
- `eval_number()` called `int(num.INTEGER())` and `float(num.FLOAT())` on the ANTLR `TerminalNode` instead of its text, so every INTEGER or FLOAT value raised `TypeError`. Found by the partition tests in `agentSpec/test/test_eval_value.py` (see `3_testing.md`). Fix: it now calls `.getText()` first.

#### 5. Grammar alternative the interpreter cannot evaluate (open)
- `predicate_func` (`name(number)`) is accepted by the grammar, but `eval_predicate` has no branch for it and raises `ValueError("unsupported type")`.


### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Keyword rules after `IDENTIFIER` | `IDENTIFIER` on line 30, `STATE_CHANGE`/`BEFORE_ACTION`/`FINISH` on lines 34-37, `event` without `ANY` | `agentSpec/src/spec_lang/AgentSpec.g4:30-37, 56` |
| Ordering fix and tests | commit `e90aa1f`, `test_keywords_lex_as_keywords`, `test_trigger_any_parses_and_matches_everything` | branch `debugging-fixes` |
| New predicate tokens and regenerated lexer | commit `76fd814` | branch `farhan-assignment2-rules`, `AgentSpec.g4`, `AgentSpecLexer.py` |
| `TerminalNode` passed to `int()`/`float()` | 7 regression tests (strict xfail until the fix) | `agentSpec/src/interpreter.py:160-165`, `agentSpec/test/test_eval_value.py` (branch `farhan-testing-partitions`) |
| `predicate_func` not evaluated | falls through to `raise ValueError("unsupported type")` | `agentSpec/src/interpreter.py:110-139` |

## Notable Observations

- Lexer rule order is part of the grammar's meaning: a keyword written after a catch-all rule like `IDENTIFIER` silently never matches, and nothing warns about it.
- Because predicate names are keywords, the grammar and the predicate table must be kept in sync by hand. Making predicates `IDENTIFIER`s looked up in the table at runtime would remove both the duplication and the lexer regeneration step.
