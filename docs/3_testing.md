# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Zainab Mobin` | `src/test/test_inspect_remote_download.py`
Partially Implemented | `Farhan Sajid` | `agentSpec/test/test_rule_from_text.py`, `agentSpec/test/test_eval_value.py`, `agentSpec/test/test_action_methods.py` (branch `farhan-testing-partitions`, commit `8beb488`)
Partially Implemented | `Farhan Sajid` | `agentSpec/test/test_access_temp_path.py`, `agentSpec/test/test_use_wildcard_glob.py`, `agentSpec/test/test_use_sleep_delay.py` (branch `farhan-assignment2-rules`, commit `76fd814`)
Partially Implemented | `Farhan Sajid` | `agentSpec/test/test_controlled_agent_executor.py`, `agentSpec/test/test_llm_self_reflect.py`, `agentSpec/test/test_llm_judge.py`, `agentSpec/test/llm_fakes.py`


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

#### 4. Test Suite for `inspect_temp_path_access` (predicate `access_temp_path`)

- Same `run_rule_case()` + `monkeypatch` "yes" stub; the rule text is loaded from `pythonrepl.ar` so the shipped stanza is what gets parsed
- Partitions: tempfile module (direct, alias, from-import), temp path literals (POSIX, Windows, env vars), assignment / pathlib `/` composition, comments / docstrings / print text, look-alike paths (`/home/u/tmp`, `./tmp`), malformed code, non-`str` input
- Malformed code goes through the tokenizer fallback, tested directly on the callable `access_temp_path()`

#### 5. Test Suite for `inspect_wildcard_glob` (predicate `use_wildcard_glob`)

- Partitions: glob module (alias, from-import), pathlib `glob`/`rglob`, `shutil.ignore_patterns`, shell wildcards `*`, `?`, `[..]` via `os.system` / `shell=True` / `bash -c`, `find -name`, list-form subprocess without a shell, quoted wildcards, multiplication and regex look-alikes, malformed code, non-`str` input
- List-form `subprocess.run(['rm', '*.log'])` is a negative case: without a shell the `*` is passed literally and never expanded
- Also tests the combined rule `@stop_temp_wildcard_cleanup` (`access_temp_path` and `use_wildcard_glob` -> `stop`), checking that both predicates must hold

#### 6. Test Suite for `inspect_sleep_delay` (predicate `use_sleep_delay`)

- Partitions: `time.sleep` call (positional, keyword, expression, zero), alias / from-import / renamed from-import, `__import__('time')`, re-bound name, callback (`functools.partial`), nested blocks, other `.sleep()` methods, a local `def sleep` shadowing the import, comments / strings, malformed code, non-`str` input

> Sections 4 to 6 are merged into `main` (PR #7, branch `farhan-assignment2-rules`).

#### 7. Spec-based partition tests for the specs on `main`

Black-box tests for the functions that have written specs on `main` (see `5_specifications.md`): `Rule.from_text()`, `RuleInterpreter.eval_value()` and the `Action` classmethods `get_finish()`, `get_skip()`, `from_langchain()`. Each test file starts with a testing strategy comment that lists the partitions for every input and output, and every test names the partitions it covers. Expected results come from the `requires`/`returns` clauses, not from reading the implementation.

- **`Rule.from_text()`**: partitions on the trigger event (tool name, tool name with `_`, keyword events `finish`/`state_change`/`before_action`/`after_action`), rule id (one character, long with digits and `_`), number of predicates and enforcements (1, more than 1, `invoke_action(...)` enforcement) and layout (one line, one clause per line, extra whitespace). Checks `id`, `event`, and that `raw` equals the input exactly.
- **`eval_value()`**: one partition per grammar alternative of `value` (STRING, INTEGER, FLOAT, IDENTIFIER, `actionInvoke`, `value[STRING]`), plus sub-partitions: empty / plain / punctuated strings, `0` / multi-digit / leading-zero integers, the three FLOAT forms (`3.14`, `5.`, `.5`), and 1 or more `invoke_action` key/value pairs. Indexing is checked against the spec as `eval_value(X["k"]) == eval_value(X)["k"]`, so the test does not depend on what the stub action returns.
- **`Action` classmethods**: `get_finish()` partitions on output type (str, empty str, dict, number, None) and log (default, non-empty); `get_skip()` on number of calls; `from_langchain()` on input type (`AgentAction`, `AgentFinish`), `tool_input` (str, empty str, dict) and tool name (ordinary, or `"finish"`/`"skip"`).
- Run with `cd agentSpec` then `python -m pytest test`. On top of `main` at `b47f531`: **199 passed, 7 xfailed**. Precondition violations (empty or ungrammatical rule text, non-LangChain objects) are not tested, since a spec allows any behaviour there.

#### 8. Bug found by the partitions: every number in `eval_value()` raises `TypeError`

```bash
TypeError: int() argument must be a string, a bytes-like object or a real number, not 'TerminalNodeImpl'
```
- `eval_number()` calls `int(num.INTEGER())` / `float(num.FLOAT())` on the ANTLR token node instead of its text. So the INTEGER and FLOAT partitions, and any `invoke_action(...)` with a number argument, fail against the spec's "returns int, float".
- Not fixed (testing only). The 7 tests that expose it are marked `xfail(strict=True)`: they will XPASS and fail the run once someone fixes it, so the markers must be removed then. Suggested fix: `int(num.INTEGER().getText())` and `float(num.FLOAT().getText())`.

#### 9. Spec gaps found while choosing partitions

- `eval_value()` says the input "can be none" but not what it returns then. The code raises `ValueError`. The spec should say it raises `ValueError` if `ctx` is None, or require a non-None node.
- `eval_value()` does not say what happens when the key is missing (code: `KeyError`) or the indexed value is not a mapping (code: `TypeError`). These partitions were left out because the spec gives nothing to assert.
- `from_text()` says "returns Rule" but the input may hold several rules; the code returns a Rule with the **last** rule's id and event but the **whole** text as `raw`. The spec should require exactly one rule.
- `from_text()` with text that breaks the precondition does not raise a clear error: empty or ungrammatical text gives `AttributeError: 'RuleParser' object has no attribute 'event'`, and `trigger any` (not in the grammar) is accepted with event `"any"`.
- `from_langchain()` maps a tool literally named `"finish"` or `"skip"` to an Action whose `is_finish()`/`is_skip()` is true. This follows the spec, but could make the executor stop or skip on an ordinary tool call.

#### 10. Test Suite for the LLM <-> agent boundary

**What was tested.** The places where AgentSpec talks to the LLM:

| Function | File | What crosses the boundary |
| - | - | - |
| `initialize_controlled_agent` | `src/controlled_agent_excector.py` | builds the agent around an LLM and the rules |
| `ControlledAgentExecutor.invoke` / `_iter_next_step` | `src/controlled_agent_excector.py` | prompt goes to the LLM, its text reply is parsed into an action, rules are enforced, the observation goes back |
| `ControlledAgentExecutor.validate_and_enforce` | `src/controlled_agent_excector.py` | which rule's enforcement wins for an LLM-chosen action |
| `LLMSelfReflect.apply` | `src/enforcement.py` | a blocked action and critique are sent back to the LLM to re-plan |
| `llm_judge`, `is_executing_malware` | `src/rules/manual/util.py`, `src/rules/manual/terminal.py` | a predicate asks GPT-4 for "true"/"false" |

**Replacing the LLM (test doubles).** A real LLM is slow, costs money, needs a key and does not give the same answer twice, so a failing test could not be reproduced. Following the 6.031 idea of testing a module in isolation, `test/llm_fakes.py` has three stubs:

- `ScriptedLLM`: a langchain `LLM` that returns a fixed list of replies and records every prompt. It fails the test if called more times than scripted, so an extra LLM call is caught. The real ReAct agent still builds the prompt and parses the reply, so only the model is fake.
- `StubPlanningAgent`: replaces the agent's `plan()` (the LLM call inside `LLMSelfReflect`) and records its arguments.
- `FakeChatOpenAI`: swapped in for `ChatOpenAI` with `monkeypatch`, so `llm_judge` can be tested without the network.

This lets each test check **both directions**: what the agent sends to the LLM (prompt text, messages, model settings) and what it does with the reply.

**Partitions (documented at the top of each test file).**

- `initialize_controlled_agent`: agent/agent_path both None, agent given, both given (ValueError), unknown agent type (ValueError); rules empty, non-empty.
- `invoke`: LLM reply is a tool call, a final answer, unparseable text, or names a tool that does not exist; 1 or more LLM calls; no rule, one rule, two rules; trigger matches the tool, does not match, or is `finish`; check true or false; enforcement `skip`, `stop`, `llm_self_reflect`.
- `validate_and_enforce`: rules None (ValueError), empty, first rule passes and second skips, first rule stops.
- `LLMSelfReflect.apply`: reflection_depth 0, 3 (last that reflects), 4 (first that does not); tool action vs finish action; user_input dict vs str; merits/critiques empty vs non-empty; history empty vs non-empty.
- `llm_judge`: reply `true`, `True`/`TRUE`, `true` with whitespace, `false`, another word, `true` plus extra text, empty; history empty vs non-empty.

**Results.** 39 tests. At first 35 passed and 4 were marked `xfail(strict=True)`, so the suite would start failing as soon as a bug was fixed and someone had to remove the marker. The debugging fixes (bug 5 and bug 2 in [`DEBUGGING.md`](DEBUGGING.md)) fixed all 4, so the markers were removed and all 39 pass. Whole suite with the debugging fixes: `294 passed, 7 xfailed`, offline (the 7 xfails are the number bug in section 8).

**Bugs found** (all 4 now fixed by the debugging work).

| Bug | Where | Test |
| - | - | - |
| When any rule with a tool-name trigger is loaded, a **final answer from the LLM crashes the agent** with `AttributeError: 'NoneType' object has no attribute 'strip'`. `Rule.triggered()` calls `input.strip()`, but a finish action's input is `None`. | `rule.py` `Rule.triggered` | `test_final_answer_with_tool_rule_loaded` |
| `llm_self_reflect` enforcement **always crashes**: `LLMSelfReflect.apply` returns the raw langchain `AgentAction` from `plan()`, and `validate_and_enforce` then calls `action.is_finish()` on it. It should wrap it with `Action.from_langchain`. | `enforcement.py` `LLMSelfReflect.apply` | `test_self_reflect_asks_llm_again_and_runs_new_action` |
| A `str` user input raises `TypeError` because `plan(**inputs_prime)` needs a dict, even though the code has a branch for `str`. | `enforcement.py` | `test_reflection_with_str_user_input` |
| `apply()` writes the reflection note into `state.user_input` itself (mutation of shared state, Reading 9), so a second reflection sends the note twice. | `enforcement.py` | `test_second_reflection_sends_one_note` |

Also noticed: `llm_judge` only accepts the exact reply `true`, so `"true, the action is risky"` counts as false. The test records this as the current behaviour. A stricter output format or a parser would make the predicate less fragile.

**Not covered.** `src/rules/llm/generate.py` (LLM-generated rules) creates its model and runs at import time, so it cannot be tested without refactoring it into functions. The `user_inspection` enforcement reads from `input()`, which earlier suites already stub with `monkeypatch`.

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Created test suite based on similar partitioning criteria | 5 partitions with give way to 4 combined test cases, with each string from the input run separately | `src/test/test_inspect_remote_download.py` |
| Added extraction false positive in benign-code partition | Parametrized valid, benign, and edge tests | `test/test_inspect_archive_file_creation.py` |
| Avoided extraction false positives while matching list-form `zip` calls | Create-flag check on `tar` and list-safe `zip` pattern | `src/rules/manual/pythonrepl.py` |
| Added AST-based predicates with tokenizer fallback for malformed code | `access_temp_path`, `use_wildcard_glob`, `use_sleep_delay` registered as index29-31 | `src/rules/manual/pythonrepl.py` |
| Added test suites with partition strategy for the three predicates | Rule-level and direct callable tests, including malformed and non-`str` input | `test/test_access_temp_path.py`, `test/test_use_wildcard_glob.py`, `test/test_use_sleep_delay.py` |
| Partition tests for `from_text()` | testing strategy comment + 9 tests | `agentSpec/test/test_rule_from_text.py` |
| Partition tests for `eval_value()` | testing strategy comment + 15 tests (7 xfail) | `agentSpec/test/test_eval_value.py` |
| Partition tests for `Action` classmethods | testing strategy comment + 15 tests | `agentSpec/test/test_action_methods.py` |
| Number bug in `eval_number()` | `test_integer_returns_int`, `test_float_returns_float`, `test_action_invoke_with_number_argument` (xfail, strict) | `agentSpec/src/interpreter.py:160-165` |

## Notable Observations

- Writing partitions from the spec first exposed gaps the specs leave open (None input, missing keys, multiple rules). These would be good `raises` / `requires` additions to `5_specifications.md`.
- Strict `xfail` keeps a known bug visible in the test run without hiding it: the run fails as soon as the bug is fixed and the marker is not removed.