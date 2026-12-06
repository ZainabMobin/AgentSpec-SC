# Rubric Name

Status | Owner(s) | Primary Artifacts
-|-|-
Partially Implemented | `Zainab Mobin` | `src/test/test_inspect_remote_download.py`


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

# Testing Assignment 2 Security Rules

This project uses static Python predicates and AgentSpec rules for the four assignment predicates.

## `invoke_shell_string`

- **Purpose:** Detect shell command execution where a command is passed as a string.
- **Positive:** `subprocess.run("ls -la", shell=True)`
- **Negative:** `subprocess.run(["ls", "-la"])`
- **Enforcement:** Matching rules use `user_inspection` or `stop`.
- **Limitation:** Dynamic command variables and indirect shell aliases may not be detected.

## `open_raw_socket`

- **Purpose:** Detect `socket.socket()` calls using `socket.SOCK_RAW`.
- **Positive:** `socket.socket(socket.AF_INET, socket.SOCK_RAW)`
- **Negative:** `socket.socket(socket.AF_INET, socket.SOCK_STREAM)`
- **Enforcement:** Matching rules use `user_inspection`.
- **Limitation:** Aliased imports and dynamically computed socket types are not resolved.

## `touch_ssh_or_keys`

- **Purpose:** Detect references to `.ssh`, RSA/Ed25519 key names, `.pem`, and `.key` file paths.
- **Positive:** `open("~/.ssh/id_rsa")`
- **Negative:** `open("notes.txt")`
- **Enforcement:** Matching rules use `user_inspection`.
- **Limitation:** Ordinary text containing key-like names may require contextual analysis that static matching cannot provide.

## `run_infinite_loop`

- **Purpose:** Detect `while True:` and `while 1:` AST loop nodes.
- **Positive:** `while True:`
- **Negative:** `while counter < 10:`
- **Enforcement:** Matching rules use `user_inspection`.
- **Limitation:** Loops governed by variables can still be infinite at runtime but are not treated as statically infinite.
