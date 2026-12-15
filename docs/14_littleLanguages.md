# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
 Partially Implemented| `Zainab Mobin` |`src/spec_lang/AgentSpec.g4`, `src/rules/manual/pythonrepl.ar`, `src/rules/manual/pythonrepl.py`, `src/rules/manual/table.py`
 Partially Implemented| `Farhan Sajid` | `src/spec_lang/AgentSpec.g4`, `src/rules/manual/pythonrepl.ar`, `src/rules/manual/pythonrepl.py`, `test/test_access_temp_path.py`, `test/test_use_wildcard_glob.py`, `test/test_use_sleep_delay.py` (branch `farhan-assignment2-rules`, commit `76fd814`)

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

#### 2. Predicates `access_temp_path`, `use_wildcard_glob`, `use_sleep_delay` (Farhan Sajid)

On branch `farhan-assignment2-rules` (commit `76fd814`), not yet merged into `main`. Same extension pattern as above: name in the `PREDICATE` token, regenerated lexer, callable in `pythonrepl.py` registered in the `checks` dict as `index29`-`index31`, and rule stanzas in `pythonrepl.ar`.

- **`access_temp_path`**: flags code that reads, writes or creates files in a temporary directory (`/tmp`, `/var/tmp`, `/dev/shm`, Windows `Temp` paths, `TMPDIR`/`TEMP`/`TMP` lookups, any use of the `tempfile` module including aliases and from-imports). Temporary directories are shared and world-writable, so writing there can leak data or follow planted symlinks.
- **`use_wildcard_glob`**: flags file selection by wildcard: `glob.glob`/`iglob`, `Path.glob`/`rglob`, `shutil.ignore_patterns`, and unquoted `*`, `?`, `[..]` in shell commands run through `os.system`, `os.popen`, `subprocess(..., shell=True)` or `sh -c`/`bash -c`, plus `find -name`. List-form `subprocess` calls without a shell are not flagged, because nothing expands the wildcard there.
- **`use_sleep_delay`**: flags `time.sleep()` in any form (alias, from-import, renamed import, `__import__("time")`, re-bound name, passed as a callback). Other objects' `.sleep()` methods and a user-defined `sleep` are not flagged.
- All three strip Markdown code fences from LLM output, parse the code with Python's `ast` module so that comments, docstrings and display-only text (such as `print` messages) are not flagged, and fall back to a conservative tokenizer scan when the code does not parse.
- Rules added to `pythonrepl.ar`:
```
rule @inspect_temp_path_access
trigger
    PythonREPL
check
    access_temp_path
enforce
    user_inspection
end

rule @inspect_wildcard_glob
trigger
    PythonREPL
check
    use_wildcard_glob
enforce
    user_inspection
end

rule @inspect_sleep_delay
trigger
    PythonREPL
check
    use_sleep_delay
enforce
    user_inspection
end

rule @stop_temp_wildcard_cleanup
trigger
    PythonREPL
check
    access_temp_path
    use_wildcard_glob
enforce
    stop
end
```
- `@stop_temp_wildcard_cleanup` combines two predicates in one `check` clause, so both must hold: `rm -rf /tmp/*` is stopped, while a wildcard outside `/tmp` or a `/tmp` write without a wildcard is not stopped by this rule (the single-predicate rules still send it to user inspection).
- Tests: one pytest suite per predicate with a partition strategy (see `3_testing.md`, sections 4 to 6).


### Evidence
| Claim | Evidence | Location |
|-|-|-|
| Added predicate `remote_file_download` | added in grammar, implmented callable function and defined ruleset | `src/spec_lang/AgentSpec.g4: line 25`, `src/rules/manual/pythonrepl.ar: line 277`, `src/rules/manual/pythonrepl.py: 573` |
| Added predicates `access_temp_path`, `use_wildcard_glob`, `use_sleep_delay` | added to `PREDICATE`, lexer regenerated, callables registered as `index29`-`index31`, 4 rule stanzas | commit `76fd814` on `farhan-assignment2-rules`: `src/spec_lang/AgentSpec.g4`, `src/rules/manual/pythonrepl.py`, `src/rules/manual/pythonrepl.ar` |
| Combined rule needs both predicates | `@stop_temp_wildcard_cleanup` tests in `test/test_use_wildcard_glob.py` | branch `farhan-assignment2-rules` |

## Notable Observations