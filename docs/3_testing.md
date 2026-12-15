# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Zainab Mobin` | `src/test/test_inspect_remote_download.py`
Implemented | `Arslan Ali` | `src/test_assignment2_rules.py`
Partially Implemented | `Farhan Sajid` | `agentSpec/test/test_rule_from_text.py`, `agentSpec/test/test_eval_value.py`, `agentSpec/test/test_action_methods.py` (branch `farhan-testing-partitions`, commit `8beb488`)
Partially Implemented | `Farhan Sajid` | `agentSpec/test/test_access_temp_path.py`, `agentSpec/test/test_use_wildcard_glob.py`, `agentSpec/test/test_use_sleep_delay.py` (branch `farhan-assignment2-rules`, commit `76fd814`)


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

> Sections 4 to 6 are on branch `farhan-assignment2-rules` (commit `76fd814`), not yet merged into `main`.

#### 7. Spec-based partition tests for the specs on `main`

Black-box tests for the functions that have written specs on `main` (see `5_specifications.md`): `Rule.from_text()`, `RuleInterpreter.eval_value()` and the `Action` classmethods `get_finish()`, `get_skip()`, `from_langchain()`. Each test file starts with a testing strategy comment that lists the partitions for every input and output, and every test names the partitions it covers. Expected results come from the `requires`/`returns` clauses, not from reading the implementation.

- **`Rule.from_text()`**: partitions on the trigger event (tool name, tool name with `_`, keyword events `finish`/`state_change`/`before_action`/`after_action`), rule id (one character, long with digits and `_`), number of predicates and enforcements (1, more than 1, `invoke_action(...)` enforcement) and layout (one line, one clause per line, extra whitespace). Checks `id`, `event`, and that `raw` equals the input exactly.
- **`eval_value()`**: one partition per grammar alternative of `value` (STRING, INTEGER, FLOAT, IDENTIFIER, `actionInvoke`, `value[STRING]`), plus sub-partitions: empty / plain / punctuated strings, `0` / multi-digit / leading-zero integers, the three FLOAT forms (`3.14`, `5.`, `.5`), and 1 or more `invoke_action` key/value pairs. Indexing is checked against the spec as `eval_value(X["k"]) == eval_value(X)["k"]`, so the test does not depend on what the stub action returns.
- **`Action` classmethods**: `get_finish()` partitions on output type (str, empty str, dict, number, None) and log (default, non-empty); `get_skip()` on number of calls; `from_langchain()` on input type (`AgentAction`, `AgentFinish`), `tool_input` (str, empty str, dict) and tool name (ordinary, or `"finish"`/`"skip"`).
- Run with `cd agentSpec` then `python -m pytest test`. On top of current `main`: **77 passed, 7 xfailed**. Precondition violations (empty or ungrammatical rule text, non-LangChain objects) are not tested, since a spec allows any behaviour there.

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
---

## Arslan Ali: Testing Assignment 2 Security Rules

This project uses static Python predicates and AgentSpec rules for the four assignment predicates.

### `invoke_shell_string`

- **Purpose:** Detect shell command execution where a command is passed as a string.
- **Positive:** `subprocess.run("ls -la", shell=True)`
- **Negative:** `subprocess.run(["ls", "-la"])`
- **Enforcement:** Matching rules use `user_inspection` or `stop`.
- **Limitation:** Only checks `subprocess.run`, `call` and `Popen`. It misses `check_output`, `os.system`, list forms like `["bash", "-c", "ls"]`, and `shell=flag` where the value is a variable.

### `open_raw_socket`

- **Purpose:** Detect `socket.socket()` calls using `socket.SOCK_RAW`.
- **Positive:** `socket.socket(socket.AF_INET, socket.SOCK_RAW)`
- **Negative:** `socket.socket(socket.AF_INET, socket.SOCK_STREAM)`
- **Enforcement:** Matching rules use `user_inspection`.
- **Limitation:** Aliased imports are detected, but it misses a socket type or socket function first stored in a variable, and the raw number `3`.

### `touch_ssh_or_keys`

- **Purpose:** Detect references to `.ssh`, RSA/Ed25519 key names, `.pem`, and `.key` file paths.
- **Positive:** `open("~/.ssh/id_rsa")`
- **Negative:** `open("notes.txt")`
- **Enforcement:** Matching rules use `user_inspection`.
- **Limitation:** Paths built from separate pieces, such as `os.path.join(home, ".ssh", "config")`, can be missed.

### `run_infinite_loop`

- **Purpose:** Detect `while True:` and `while 1:` AST loop nodes.
- **Positive:** `while True:`
- **Negative:** `while counter < 10:`
- **Enforcement:** Matching rules use `user_inspection`.
- **Limitation:** Flags `while True:` even if it contains a `break`, and misses other endless loops such as `while x:` where `x` stays true.

### Evidence
| Claim | Evidence | Location |
|-|-|-|
| All four rules are registered and tested with positive and negative inputs | 8 tests pass | `src/test_assignment2_rules.py` |
