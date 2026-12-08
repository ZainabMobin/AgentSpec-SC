# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Zainab Mobin` | `src/test/test_inspect_remote_download.py`
Implemented | `Arslan Ali` | `src/test_assignment2_rules.py`


#### Rubric Explanation 

# Rubric Documentation

## Existing Code

#### 1. Observation 1
#### 2. Observation 2

### Evidence
| Claim | Evidence | Location |
| - | - | - |


## Audit, issues found and Changes 

#### 1. Fix 1

#### 2. Fix 2

### Evidence
| Claim | Evidence | Location |
|-|-|-|

## Notable Observations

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
