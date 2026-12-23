# Code Review

Status | Owner(s) | Primary Artifacts
-|-|-
Partially implemented | `Zainab Mobin` | `src/rule.py`, `src/agent.py`, `src/interpreter.py`
Partially implemented | `Zainab Mobin` | `src/spec_lang/rule_eval_outcome.py`
Partially implemented | `Farhan Sajid` | Review of the rule core on `master` (`src/`), re-checked on `main` (`agentSpec/src/`): `rule.py`, `interpreter.py`, `enforcement.py`, `spec_lang/AgentSpec.g4`, `rules/manual/`
Partially implemented | `Farhan Sajid` | Version control: branches `debugging-fixes`, `farhan-assignment2-rules`, `farhan-testing-partitions`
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

#### 2. Review log of the rule core (Farhan Sajid)

Issues logged while reviewing the core on `master`, each re-checked on `main` on 2026-12-09:

- **No working tests (safe from bugs).** `master` had a single unit test, `spec_lang/test_parse.py`, which failed: its example rules use syntax the grammar no longer supports (`act`, `prepare`, `eq`), and it only ran from inside `src/spec_lang`. `test_interpret` in `interpreter.py` has no asserts, and there is no CI.
- **Logic bugs.** `!` is mishandled in `eval_predicate` (on `master` `!!p` gave `!p`; on `main` `!p` gives `p`), and `Rule.triggered` matches by prefix, so a rule for `rm` also fires on `rmdir`.
- **No fail fast.** `Rule.from_text` installs no error listener, so ANTLR prints a syntax error, recovers, and returns a broken `Rule` or crashes later with `AttributeError`.
- **Don't repeat yourself.** The lexer/parser pipeline is copied in `rule.py`, `interpreter.py` and `spec_lang/test_parse.py`, and only two copies are strict. All predicate names are listed twice, as keywords in the `PREDICATE` token of `AgentSpec.g4` and again in the predicate table, so adding one means regenerating the lexer, and the names already disagree in spelling (`destuctive_os_inst`).
- **Code clone.** The `false` branch of `eval_predicate` reuses the `true` branch's rationale text "JUST TRUE, WHAT CAN I SAY?".
- **Repeated work.** The `value[STRING]` branch of `eval_value()` evaluates the inner value twice (the same lines appear twice), which would run an `invoke_action` twice once actions do real work.
- **ADT design.** `Rule` keeps `raw` next to `id` and `event`, and the interpreter re-parses `raw` on every check. There is no rep invariant or `checkRep`, and `Rule` is mutable.
- **Aliasing.** `LLMSelfReflect.apply` writes into the shared `user_input` dict instead of a copy; `initialize_controlled_agent` takes a mutable default argument `rules: List[Rule] = []`.
- **Leftover debug output and dead references.** `eval_predicate` still `print`s the event and predicate name on every check; `gen.py` reads `Rule.from_text(...).tool`, a field `Rule` does not have.
- **Repository hygiene.** `__pycache__`, `.DS_Store` and egg-info files are committed (8 such files tracked on `main`, 71 on `master`).

## Audit, issues found and Changes / Additions

#### 1. Incomplete classmethods
- Encountered functions with specific return types not defined, and not declared as `@classmethod` despite being used like them in `src/interpreter.py`


#### 2. WildCard import

- Specifics such as `CommonTokenStream, InputStream, ParseTreeWalker` are written instead of the wildcard import `*` in files `src/interpreter.py` and `src/rule.py`

#### 3. Implemented Class for testing predicates
- `src/spec_lang/rule_eval_outcome.py` was created with class RuleEvalOutcome and function `run_rule_case()` which is called in test cases.

#### 4. Changes made from the review log (Farhan Sajid)

- The logic, fail-fast, DRY, ADT and aliasing issues above were fixed on branch `debugging-fixes` (see `6_debugging.md`, section 3). That branch is on the old `src/` layout and is not merged into `main`.
- The test gap was addressed with spec-based partition tests (branch `farhan-testing-partitions`, see `3_testing.md`, sections 7 to 9).
- Not done yet: the predicate-name duplication between the grammar and the predicate table, removing the debug `print`s and committed cache files on `main`.

#### 5. Version control practice (Farhan Sajid)

- One branch per piece of work, branched from the current group branch: `debugging-fixes`, `farhan-assignment2-rules` (from `a2-language`, following the same pattern as `arslan-assignment2-rules`), `farhan-testing-partitions` (from `main`).
- One focused commit per branch, with a message that says what changed and why, so each branch can be reviewed and merged on its own.
- After PR #5 merged `a2-language` into `main`, the testing branch was rebased onto the new `main` and re-run (77 passed, 7 xfailed) before pushing, instead of merging `main` into it.
- Conflict noted for the group: `farhan-assignment2-rules` and `arslan-assignment2-rules` both edit the `checks` dict in `pythonrepl.py`, the `PREDICATE` token and the generated lexer. Whoever merges second has to merge the name lists and regenerate the lexer rather than pick one side.

#### 6. Magic Number
Found in `src.enforcement.py` where the maximum limit for LLM selfreflection was set as 3. This was removed by declaring a final variable and referring from that.

### Evidence

| Claim | Evidence | Location |
| - | - | - |
|`from_text()` in class Rule is incomplete | Specific return types are missing, Not declared a `@classmethod` despite being used as one in `src/interpreter.py` | `src/rule.py: line 35` `src/agent.py: lines 23, 31, 39`|
| Wildcard import from antlr4 library | Static error to remove | `src/interpreter.py: line 1` |
| Implemented class and function for testing | `run_rule_case()` called by pytest suite `test/test_inspect_remote_download.py` | `src/spec_lang/rule_eval_outcome.py` |
| `!` not negated on `main` | `NOT` branch returns `self.eval_predicate(inner)` | `agentSpec/src/interpreter.py:118-122` |
| Prefix trigger match | `input.strip().startswith(self.event.replace("_",' '))` | `agentSpec/src/rule.py:28` |
| No error listener in `from_text` | parser built without `addErrorListener` | `agentSpec/src/rule.py:36-46` |
| Parse pipeline copied 3 times | `InputStream`/`CommonTokenStream` setup repeated | `agentSpec/src/rule.py:37`, `agentSpec/src/interpreter.py:184`, `agentSpec/src/spec_lang/test_parse.py:16` |
| Predicate names hard-coded in the lexer | `PREDICATE` token lists every name | `agentSpec/src/spec_lang/AgentSpec.g4:25-26` |
| Inner value evaluated twice | duplicated `inner_val = self.eval_value(ctx.value())` | `agentSpec/src/interpreter.py:54,59` |
| Shared dict mutated | `inputs_prime["input"] = inputs_prime["input"] + ref_str` | `agentSpec/src/enforcement.py:68-75` |
| Mutable default argument | `rules: List[Rule] = []` | `agentSpec/src/controlled_agent_excector.py:195` |
| Missing field read | `Rule.from_text(...).tool` | `agentSpec/src/gen.py:158` |
| One commit per branch, rebased onto `main` | commits `e90aa1f`, `76fd814`, `8beb488` | branches `debugging-fixes`, `farhan-assignment2-rules`, `farhan-testing-partitions` |
| Refactored magic number | declared final const variable `enforcement_limit` | `src.enforcement.py: line 62` |

## Notable Observations

Helpful code comments in Chinese (Simplified) were found in the repository, with the following listed below taken from `agentSpec/expres/embodied/detail_evaluate.py`.

```python
等待几秒钟后再重试
(Wait a few seconds and try again)
``` 

```python
判断 list1 中的任意元素是否被 list2 中的任意元素包含。
    :param list1: 要被包含的字符串列表。
    :param list2: 可能包含 list1 元素的字符串列表。
    :return: 如果 list1 中有任意一个元素被 list2 中的任意元素包含，则返回 True; 否则返回 False。

(Determine whether any element in `list1` is contained within any element in `list2`.
    :param list1: A list of strings to be checked for inclusion.
    :param list2: A list of strings that may contain elements from `list1`.
    :return: Returns `True` if any element in `list1` is contained within any element in `list2`; otherwise, returns `False`.)
```
