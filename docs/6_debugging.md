# Debugging

Status | Owner(s) | Primary Artifacts
-|-|-
| Partially implemented | `Zainab Mobin` | `agentSpec/src/interpreter.py`, `agentSpec/src/rules/manual/pythonrepl.py`, `agentSpec/src/spec_lang/AgentSpec.g4`
| Implemented | `Farhan Sajid` | `src/rule.py`, `src/interpreter.py`, `src/enforcement.py`, `src/spec_lang/AgentSpec.g4`, `tests/test_debugging_regressions.py`, `docs/DEBUGGING.md` (branch `debugging-fixes`, commit `e90aa1f`, old `src/` layout)
| Implemented | `Zainab Mobin` | `frontend/trace_ui.py`, `src/telemetry_adapter.py`, `expres/traces/index*_res_docstore.jsonl`
-|-|-

#### Rubric Explanation 

# Rubric Documentation


## Existing Code

#### 1. Custom Error Logger
- Custom error listener class to log syntax errors.

### Evidence
| Claim | Evidence | Location |
| - | - | - |
| Custom ANTLR error listener surfaces syntax errors as `ValueError` | class `CustomErrorListener` has function `syntaxError()` gives descriptive line/column errors | `src/interpreter.py:16-19` |


## Audit, issues found and Changes 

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

#### 3. Systematic debugging of the rule core, following Reading 13 (Farhan Sajid)

First done on branch `debugging-fixes` in the old `src/` layout, then redone on top of `main` in the `agentSpec/` layout. The full write-up with an audit trail (hypothesis, experiment, prediction, observation) for every bug is [`docs/DEBUGGING.md`](DEBUGGING.md).

Process used, step by step from the reading:

| Step from the reading | What was done |
|-|-|
| Reproduce with a small, repeatable test | Every bug was cut down to a 1-5 line rule or call (for example `check !!true`) |
| Scientific method | Hypothesis, experiment, prediction and observation written down for each bug |
| Probes, not fixes, during the search | Throwaway print/assert probes, removed afterwards; two leftover debug `print`s in `interpreter.py` removed |
| Delta debugging | Compare an almost identical passing and failing case (`!true` works, `!!true` does not) |
| One bug at a time, keep a bug list | Problems noticed on the way went on a bug list instead of being fixed mid-search |
| Check the plug | The existing test `spec_lang/test_parse.py` could never pass, so it was fixed before being trusted |
| Fix the cause, then regression test | Root-cause fixes; every reduced case kept in `agentSpec/test/test_debugging_regressions.py` |

Bugs found and fixed:

| # | Bug | Reading category | How it was found | Fix |
|-|-|-|-|-|
| 1 | `!!true` evaluated to false (`eval_predicate`) | special-case logic bug, plus a code clone (`false` branch rationale says "JUST TRUE") | delta debugging: `!true` vs `!!true` | `!p` is always `not eval(p)` (also merged separately in PR #11) |
| 2 | A rule for `rm` also fired on `rmdir`; crash on dict tool input (`Rule.triggered`) | boundary bug, input type not read from its spec | paired inputs `"rm -rf x"` / `"rmdir x"`, then a dict input | match whole words, only when the input is a string |
| 3 | Invalid rules silently accepted by `Rule.from_text` | code clone (parse pipeline copied 3 times, only 2 copies strict) and no fail fast | probe with garbage input; compare the 3 copies | one strict `parse_program()`; `RuleSyntaxError`; immutable `Rule` with `check_rep()` |
| 4 | `finish`, `state_change`, `before_action`, `after_action` lexed as `IDENTIFIER`; `trigger any` rejected | ordering bug (ANTLR picks the first matching lexer rule) | lexer probe, word by word | keyword rules moved above `IDENTIFIER`, `ANY` added to `event`, parser regenerated |
| 5 | `LLMSelfReflect` appended critiques to the shared prompt dict | aliasing bug | call `apply()` twice and count critique blocks | build a new dict instead of mutating; wrap the return in `Action.from_langchain` |
| 6 | The only existing test could never pass | check the plug | ran the test first | fixed imports and rewrote the stale example rules |

Result: 42 regression tests, all pass (`cd agentSpec && python -m pytest test`, Python 3.13 or older). On `main` before the fix, 20 of them fail.

Bug list (found, not fixed, one bug at a time):
- 30 of the 49 rules in `agentSpec/src/rules/manual/*.ar` do not parse (empty `check`, dotted triggers like `Toolkit.Tool`, predicates missing from the grammar, `trigger turn on`). This only became visible once parse errors stopped being silent.
- `gen.py` reads `Rule.from_text(...).tool`, but `Rule` has no `tool` field.
- `LLMSelfReflect` returns `SKIP` for a finish action, so the agent can never finish while a reflect rule is active.
- Regex strings like `"\.recv"` in `rules/manual/pythonrepl.py` are not raw strings (`SyntaxWarning: invalid escape sequence`).
- `initialize_controlled_agent(..., rules: List[Rule] = [])` uses a mutable default argument.
- The grammar's `predicate_func` form parses but the interpreter cannot evaluate it.
- The predicate name `destuctive_os_inst` is misspelled (left as is, renaming breaks existing rules).

#### 4. Status of these bugs on `main` (checked 2026-12-09)

`debugging-fixes` is not merged into `main`, and the two layouts conflict, so the fixes would have to be ported by hand. Bugs 2 to 5 are still present in `agentSpec/src/`. Bug 1 has changed: `eval_predicate` on `main` now returns `self.eval_predicate(inner)` for `!p` without negating it, so `!p` evaluates the same as `p` (`agentSpec/src/interpreter.py:118-122`). Any rule that uses `!` currently means the opposite of what it says.

#### 5. Telemetry and Dashboard
- Event Schema `TelemetryEvent` carries run_id, seq, timestamp, stage, step, and payload, serialized as JSON lines (to_json()).
- `TelemetrySink.emit(event)` is hooked at executor/agent seams (invoke, _iter_next_step, validate_and_enforce, UserInspection.apply / LLMSelfReflect.apply, and benchmark execution).
- Dashboard reads `*_trace.jsonl` with JSONDecodeError guards.
- Evaluated steps logged in `llm-runs/latest-run.log` and also displayed in realtime on telemetry dashboard.

![Telemetry Dashboard](./img/loggerDashboard.png)
*Figure: Logger dashboard showing evaluation for rule involving predicate `read_env_vars`*

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Bad input caught by parse tree exception | <file / test name / commit hash> | `src/interpreter.py: line 212` |
| Type error expected string for regex checking | <file / test name / commit hash> | `src/interpreter.py:line 223`, `src/rules/manual/pythonrepl.py:line 93` |
| Double negation `!!p` evaluated as `!p` | `test_negation` (branch `debugging-fixes`, `e90aa1f`) | `src/interpreter.py` (`eval_predicate`) |
| Trigger prefix match and dict-input crash | `test_trigger_matches_whole_words` | `src/rule.py` (`Rule.triggered`) |
| Silent parse errors, fixed with one strict parser and an immutable `Rule` | `test_from_text_rejects_invalid_rules`, `test_from_text_rejects_two_rules`, `test_rule_is_immutable`, `test_rule_rep_invariant_checked` | `src/rule.py` (`parse_program`, `Rule.check_rep`) |
| Lexer keyword ordering, `trigger any` | `test_keywords_lex_as_keywords`, `test_trigger_any_parses_and_matches_everything`, `test_finish_rule_still_triggers_on_finish` | `src/spec_lang/AgentSpec.g4` |
| Aliasing in `LLMSelfReflect` | `test_self_reflect_does_not_mutate_shared_user_input`, `test_self_reflect_returns_wrapped_action`, `test_self_reflect_accepts_plain_string_input` | `src/enforcement.py` |
| Broken existing test fixed | `src/spec_lang/test_parse.py` now runs one test per example file | `src/spec_lang/test_parse.py`, `src/spec_lang/rule_examples/*.ar` |
| `!p` no longer negates on `main` | `return self.eval_predicate(inner)` in the `NOT` branch | `agentSpec/src/interpreter.py:118-122` |


## Notable Observations

- Making parse errors fail fast exposed 30 rule files that had always been broken without anyone knowing, which is the reading's argument for fail fast.
- The `!` handling has now been wrong in two different ways on two branches. A small regression test like `test_negation` on `main` would catch both.