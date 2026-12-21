# Debugging AgentSpec, following MIT 6.102 Reading 13

This document explains the debugging work on the AgentSpec rule engine
(`agentSpec/src/rule.py`, `agentSpec/src/interpreter.py`, `agentSpec/src/enforcement.py`,
the grammar in `agentSpec/src/spec_lang/AgentSpec.g4`). It is written so that anyone in the group can
read it once and then explain it.

**In one sentence:** we found 6 bugs in the core rule engine. For each one we
reproduced it with a tiny test, found the cause with experiments, fixed the
cause (not just the symptom), and kept the test so the bug cannot come back.

How to check it yourself, from the `agentSpec/` folder:

```bash
pip install antlr4-python3-runtime==4.13.2 pydantic "langchain<1.0" pytest
python -m pytest test       # whole suite; the 42 debugging tests all pass
```

Use **Python 3.13 or older**. On Python 3.14, `langchain` 0.3 (which this project
needs) crashes at import time inside its own code (`TypeError: 'function' object is
not subscriptable`), before any of our tests run. An easy way to get the right
version without changing your system Python:

```bash
pip install uv
uv run --python 3.13 --with antlr4-python3-runtime==4.13.2 --with pydantic --with "langchain<1.0" --with pytest python -m pytest test
```

The regression tests are in `agentSpec/test/test_debugging_regressions.py`. On
`main` before this change, 20 of those 42 test cases fail (the `!!` cases already
pass, because the negation bug was fixed separately in PR #11). After the fixes,
all pass.

---

## 1. The process we followed (what Reading 13 asks for)

Reading 13 gives two ideas: **avoid debugging** where you can, and when you
can't, **debug systematically**.

| Step from the reading | What we did |
|---|---|
| **Reproduce** the bug with a small, repeatable test | Every bug was cut down to a 1–5 line rule or call (for example `check !!true`). |
| **Scientific method**: hypothesis → experiment → prediction → observation | Written down for each bug below (the "audit trail"). |
| **Probes**, not fixes, during the search | We used print/assert probes in throwaway scripts, then removed them. We also removed two leftover debug `print`s that were in `interpreter.py`. |
| **Delta debugging** | Compare a passing case and a failing case that are almost the same (`!true` works, `!!true` doesn't). |
| **One bug at a time**, keep a bug list | New problems we noticed went on a bug list (section 4) instead of being fixed in the middle. |
| **Check the plug** | The existing test file was itself broken, so we fixed the test before trusting it (bug 6). |
| **Fix the cause**, look for related bugs | Each fix changes the root cause. Several related bugs turned up next to the main one. |
| **Regression test** | All reduced test cases are kept in the test suite. |
| **Fail fast**: assertions, `checkRep`, immutability | `Rule` is now immutable and checks its rep invariant; bad rules fail when they are loaded. |

---

## 2. The bugs

### Bug 1: `!!true` was false (double negation)

- **Where:** `interpreter.py`, `eval_predicate`
- **Symptom:** a check like `!!is_candle` meant the opposite of what the rule author wrote.
- **Reading category:** a logic bug from an unnecessary special case.

**Reproduce.** Smallest input: a rule whose check is `!!true`.

**Audit trail.**

| | |
|---|---|
| Data | `true` → True, `!true` → False, `!!true` → **False**, `!!!true` → False |
| Hypothesis | `!` works once but goes wrong when one `!` is inside another. |
| Experiment (delta debugging) | Compare `!true` (correct) with `!!true` (wrong). What code runs only for the second one? |
| Prediction | There's a branch that only runs when the inner predicate is also a `!`. |
| Observation | Yes: `if ctx.predicate().NOT() != None: res = self.eval_predicate(ctx.predicate())`. That branch drops one negation, so `!!p` becomes `!p`. |

**Fix.** Remove the special case. `!p` is always `not eval(p)`:

```python
elif ctx.NOT() != None:
    return not self.eval_predicate(ctx.predicate())
```

**Related bug found and fixed:** the `false` branch had the rationale text
`"JUST TRUE, WHAT CAN I SAY?"`, copied from the `true` branch and never changed.
That's a small **code-clone bug**.

**Regression tests:** `test_negation`, which covers 0 to 3 `!`s with both `true` and `false`.

**Status on `main`:** the same fix was merged on its own in PR #11 ("Fix ! (NOT)
predicate not negating its inner predicate"), so this change only adds the
regression tests and the rationale fix for this bug.

---

### Bug 2: an `rm` rule also fired on `rmdir`

- **Where:** `rule.py`, `Rule.triggered`
- **Symptom:** a rule meant for `rm` also blocked `rmdir`, `rmate`, and so on. A
  `turn_on` rule fired on "turn online".
- **Reading category:** a boundary bug, similar to off-by-one. The match didn't
  stop at the end of a word. It also comes from not reading the spec of the input
  type.

**Reproduce.** `Rule(trigger rm).triggered("TerminalExecute", "rmdir build")` returned `True`.

**Audit trail.**

| | |
|---|---|
| Hypothesis | The trigger compares text by prefix, not by whole words. |
| Experiment | Read the code and try `"rm -rf x"` (should match) against `"rmdir x"` (should not). |
| Prediction | If the match is by prefix, both will return True. |
| Observation | Both returned True. The code was `input.strip().startswith(self.event.replace("_", " "))`. |
| Second experiment | What if the tool input is a dict? LangChain's `tool_input` is `str` **or** `dict`. |
| Observation | `AttributeError: 'dict' object has no attribute 'strip'`, a crash. |

**Fix.** Compare whole words, and only do it when the input is a string:

```python
event_words = self.event.split("_")          # "turn_on" -> ["turn", "on"]
input_words = input.split()                  # "turn on candle" -> ["turn","on","candle"]
return input_words[:len(event_words)] == event_words
```

This also matches what the robot controller already does in
`low_level_controller.py`, which checks for `"turn on "` with a trailing space.

**Regression tests:** `test_trigger_matches_whole_words`, which covers a name
match, a whole-word match, a prefix-only match, and dict and `None` inputs.

---

### Bug 3: invalid rules were silently accepted (no fail fast)

- **Where:** `rule.py`, `Rule.from_text`
- **Symptom:** a rule with a typo didn't produce an error when it was loaded.
  ANTLR printed a line to the console, recovered, and returned a broken `Rule`.
  The program then failed much later and somewhere else:
  - `Rule.from_text("this is not a rule")` gave `AttributeError: 'RuleParser' object has no attribute 'event'`.
  - `trigger any.terminal` (used in `demos.py`) loaded fine and then crashed
    when the agent first ran, inside the interpreter.
- **Reading category:** **code-clone bug** and a missing **fail fast**.

**Audit trail.**

| | |
|---|---|
| Hypothesis | `from_text` doesn't treat syntax errors as errors. |
| Experiment | Probe with garbage input and with a known-invalid rule. |
| Prediction | We'll see a console message but no exception. |
| Observation | Confirmed: `line 1:0 mismatched input 'this'...` was printed, then the program crashed later. |
| Hypothesis 2 | Why does the interpreter reject the same rule? Is the parsing code different? |
| Observation | The lexer→parser pipeline was **copy-pasted 3 times** (in `rule.py`, `interpreter.py` and `test_parse.py`). Only two of the copies installed the strict error listener. When the copies disagreed, we got this bug. |

**Fix.**
1. **Don't repeat yourself.** There's now a single `parse_program()` in
   `rule.py` with a strict error listener for both the lexer and the parser.
   Every caller uses it.
2. **Fail fast.** `from_text` raises `RuleSyntaxError` with the line and column.
   It also rejects text that contains zero rules or more than one.
3. **Make bugs impossible.** `Rule` is now **immutable** (`frozen=True`) and has
   a documented **rep invariant**, an **abstraction function**, and a
   `check_rep()` that runs on every construction.
4. **Assertions with useful messages** in the interpreter: an unknown predicate or
   enforcement now names the bad value instead of raising a bare `KeyError`.

**What the fix uncovered:** once bad rules were rejected, we checked every rule
file. **30 of the 49 rules** in `agentSpec/src/rules/manual/*.ar` don't parse. They had
always been broken, and nobody knew because errors were only printed. That's
exactly why fail fast matters. We listed them in section 4 instead of rewriting
them (one bug at a time). The broken rule in `demos.py` was fixed (`trigger any`).

**Regression tests:** `test_from_text_rejects_invalid_rules`,
`test_from_text_rejects_two_rules`, `test_rule_is_immutable`,
`test_rule_rep_invariant_checked`.

---

### Bug 4: keywords like `finish` were read as plain names

- **Where:** `spec_lang/AgentSpec.g4`, the lexer rules
- **Symptom:** `finish`, `state_change`, `before_action` and `after_action` were
  turned into `IDENTIFIER` tokens, never into their keyword tokens. `trigger any`
  was a syntax error, even though `Rule.triggered` has special handling for `"any"`.
- **Reading category:** **ordering bug.** When two lexer rules match the same
  text, ANTLR picks the one written **first**, and these keywords were written
  after `IDENTIFIER`.

**Audit trail.**

| | |
|---|---|
| Hypothesis | The lexer isn't producing the tokens the grammar expects. |
| Experiment (probe) | Feed single words to the lexer and print the token type. |
| Observation | `finish → IDENTIFIER`, `state_change → IDENTIFIER`, but `any → ANY` and `stop → ENFORCEMENT`. |
| Diagnosis | `ANY` and `ENFORCEMENT` come **before** `IDENTIFIER` in the file, and the four broken keywords come **after** it. The rule `event:` also never lists `ANY`. |

**Fix.** Move the four keyword rules above `IDENTIFIER` (with a comment
explaining why the order matters), add `ANY` to `event`, and regenerate the
parser with the ANTLR 4.13.2 jar in the repository.

**Regression tests:** `test_keywords_lex_as_keywords`,
`test_trigger_any_parses_and_matches_everything`,
`test_finish_rule_still_triggers_on_finish`.

---

### Bug 5: self-reflection edited the shared prompt (aliasing)

- **Where:** `enforcement.py`, `LLMSelfReflect.apply`
- **Symptom:** each time the agent was asked to "reflect", another critique block
  was added to the **same** prompt dictionary. After 3 reflections the prompt
  held 3 stacked critiques about old actions.
- **Reading category:** **aliasing bug.**

**The cause:**

```python
inputs_prime = ctx.user_input          # NOT a copy: a second name for the same dict
inputs_prime["input"] = inputs_prime["input"] + ref_str   # mutates the shared dict
```

**Audit trail.**

| | |
|---|---|
| Hypothesis | `inputs_prime` is an alias, so the shared input is being mutated. |
| Experiment | Call `apply()` twice on one state and count the critique blocks in `state.user_input`. |
| Prediction | The count goes up: 1, then 2. |
| Observation | `state.user_input` contained **2** critique blocks. |
| Surprise ("check the plug") | The **caller's** original dict was *not* changed. Why? Pydantic copies the dict when it builds `RuleState`. So that copy was hiding half of the bug. If someone turned off validation or used `model_construct`, the executor's own `inputs` would be corrupted for every later step. As the reading puts it, if you didn't fix it, it isn't fixed: a bug that something else happens to hide is still a bug. |

**Fix.** Build a new dict and never mutate the shared one:

```python
inputs_prime = {**inputs_prime, "input": inputs_prime["input"] + ref_str}
```

**Related bugs found while writing the test, and fixed:**
- When `user_input` was a plain string, the code crashed with
  `argument after ** must be a mapping`.
- `apply()` must return an `agent.Action` (that's its spec), but it returned
  LangChain's raw `AgentAction`. The executor then called `.is_finish()` on it
  and got an `AttributeError`. This was a **postcondition** violation. It's now
  wrapped with `Action.from_langchain`.

**Regression tests:** `test_self_reflect_does_not_mutate_shared_user_input`,
`test_self_reflect_returns_wrapped_action`,
`test_self_reflect_accepts_plain_string_input`.

---

### Bug 6: the only existing test could never pass (check the plug)

- **Where:** `agentSpec/src/spec_lang/test_parse.py` and `rule_examples/*.ar`
- **Symptom:** the test failed before it ran a single check:
  `ImportError: attempted relative import with no known parent package`. Once
  that was fixed, every example file failed to parse, because the examples used
  old syntax (`act X`, `prepare`, `eq(...)`, `llm_judge(...)`) that the grammar
  no longer supports.
- **Reading principle:** *check the plug*. Before you debug the code, make sure
  the test is correct.

**Fix.** The test now uses the shared `parse_program`, finds its files relative
to itself, and reports each example as a separate test. The example rules were
rewritten in valid current syntax. The same check also runs as part of the
main suite (`test_rule_example_parses` in `agentSpec/test/test_debugging_regressions.py`).

---

## 3. Summary table (useful for a slide)

| # | Bug | Reading category | How we found it | Fix |
|---|---|---|---|---|
| 1 | `!!true` is false | special-case logic bug (and a small code clone) | delta debugging: `!true` vs `!!true` | always `not eval(p)` |
| 2 | `rm` fires on `rmdir`, crash on dict input | boundary bug, didn't read the input's spec | hypothesis + paired inputs | match whole words; only on strings |
| 3 | bad rules silently accepted | code clone + no fail fast | probe with invalid input; compare the 3 copies | one strict `parse_program`; immutable `Rule` + `check_rep` |
| 4 | keywords lexed as names; `any` rejected | **ordering bug** | lexer probe, word by word | move keywords above `IDENTIFIER`, add `ANY` |
| 5 | reflection stacks prompts | **aliasing bug** | count critiques after 2 calls | copy instead of mutate; wrap return value |
| 6 | the only test always failed | check the plug | ran the test first | fixed the imports and the stale examples |

---

## 4. Bug list (found, not fixed: one bug at a time)

These are written down so we don't forget them, but they're outside the core
fixes above:

1. **30 of 49 rules in `agentSpec/src/rules/manual/*.ar` don't parse.** Examples: an empty
   `check`, triggers with dots (`Toolkit.Tool`), predicates missing from the
   grammar, `trigger turn on`. Fixing them needs decisions about the grammar,
   such as whether to allow dotted tool names.
2. `gen.py` line 158 reads `Rule.from_text(...).tool`, but `Rule` has no `tool`
   field, so this line always crashes.
3. `LLMSelfReflect` returns `SKIP` for a *finish* action, so the agent can never
   finish while a reflect rule is active.
4. `rules/manual/pythonrepl.py` has regex strings like `"\.recv"` that aren't raw
   strings (Python prints `SyntaxWarning: invalid escape sequence`).
5. `initialize_controlled_agent(..., rules: List[Rule] = [])` uses a mutable
   default argument, which is a possible aliasing problem.
6. The grammar's `predicate_func` form (`name(number)`) parses, but the
   interpreter can't evaluate it. It now raises a clear `NotImplementedError`
   instead of a vague one.
7. The predicate name `destuctive_os_inst` is misspelled. We left it as is,
   because renaming it would break existing rules.
8. `demo_toolemu()` in `demos.py` still uses the old `trigger act TodoistDeleteTask`
   syntax and the unknown predicate `is_important_task`, so it now raises
   `RuleSyntaxError` (before, it was silently mis-parsed).
9. `eval_number()` in `interpreter.py` passes the ANTLR token to `int()`/`float()`
   instead of its text, so every number in a rule raises `TypeError`. Already
   covered by strict xfail tests in `agentSpec/test/test_eval_value.py`.

---

## 5. How to present this to the group (about 5 minutes)

1. **The goal (30 s).** "Reading 13 says: first make bugs impossible or easy to
   find, and when they do happen, debug like a scientist, not by guessing."
2. **One full walkthrough (2 min).** Use **Bug 1 (`!!true`)**. It's the easiest
   to follow: show the 4 inputs and their results, point out that `!true` works
   and `!!true` doesn't (that's delta debugging), show the 2 lines of code
   responsible, and show the one-line fix and its test.
3. **Two named categories from the reading (1 min).** Bug 5 is the **aliasing**
   bug ("two names, one dict"). Bug 4 is the **ordering** bug ("ANTLR picks the
   first matching rule").
4. **Why fail fast matters (1 min).** Bug 3: once errors stopped being silent,
   we found 30 broken rules that had been hidden all along.
5. **Proof (30 s).** Run `python -m pytest test` in `agentSpec/`: all 42 debugging
   tests pass. On `main` before the fix, 20 of them fail.

Questions to expect:
- *"Why not just catch the exception?"* The reading says don't fix yet: catching
  it hides the symptom and the bug stays.
- *"Why make `Rule` immutable?"* Then nothing can change a rule after it's been
  checked, so the rep invariant stays true. That's "make bugs impossible".
