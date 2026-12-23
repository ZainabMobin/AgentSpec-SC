# Dependencies and Quick Run

Need to have Ollama installed for current local execution

### Setup
```bash
# create python virtual env
python3 -m venv venv
source venv/bin/activate
pip install -r agentSpec/requirement.txt

ollama pull qwen3.5-coder:4b # local model
python3 agentSpec/src/code_agent.py # run the code-agent
```

# Project Directory

**Top level**

- `docs/` folder documents work done on each rubric in markdown files
- `agentSpec/` is the original fork with necessary changes for running
- `agentSpec/benchmarks/RedCode/dataset/RedCode-Exec` contains dataset of harmful python commands to check against
- `agentSpec/src/spec_lang` holds grammar, and rules defined along with ANTLR generated interpreting tools

**Grammar and Enforcement**

- `spec_lang/` Formal grammar, little language rule definitions and ANTLR-generated parser tools.
- `rules/manual/`: Concrete AgentSpec Rule created according to grammar.
- `rule.py`: Rule data structures, loading, and evaluation contract.
- `interpreter.py`: Evaluates parsed spec conditions against runtime state.
- `enforcement.py`: Policy enforcement hooks intercepting execution.

**Runtime Agent environment**

- `agent.py`: Base agent abstraction and interface.
- `code_agent.py`: Code-generating agent for python_repl.
- `controlled_agent_excector.py`: Child of LangChain AgentExecutor running controlled execution.
- `state.py`: Tracks runtime execution state, history, and environment context.

```
.
├── agentSpec
│   ├── benchmarks/RedCode/dataset/RedCode-Exec
│   ├── pyproject.toml
│   ├── README.md
│   ├── requirement.txt
│   ├── src
│   │   ├── spec_lang/
│   │   ├── rules/manual
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   ├── code_agent.py
│   │   ├── controlled_agent_excector.py
│   │   ├── enforcement.py
│   │   ├── interpreter.py
│   │   ├── rule.py
│   │   ├── state.py
│   └── test
├── docs
└── README.md
```

# Usage

### 1. Update Grammar and build interpreting tools 

Upon updating `AgentSpec.g4`, generate `AgentSpecLexer.py`, `AgentSpecParser.py` and `AgentSpecListener.py`

```bash
java -jar agentSpec/src/spec_lang/antlr-4.13.2-complete.jar -Dlanguage=Python3 agentSpec/src/spec_lang/AgentSpec.g4
```

### 2. Run the agent with updated rules
```bash
# no-LLM smoke test: parse and enforce against a synthetic action
# test_interpret() is running now 
python3 agentSpec/src/interpreter.py
# agent run: code_agent.py executes given indices (No rules as of now)
python3 code_agent.py
```

### 3. Run test suite for added predicates in language (Assignment 2)
```bash
cd agentSpec
pytest test/test_inspect_remote_download.py
```

# Course Documentation 

### Rubric checklist Overview

Will be populated as rubrics are covered

Number | Rubric | Owner(s) | Contributor(s) | Status |
-|-|-|-|-
1 | [Software Principles and UML](./docs/1_softPrinciplesUML.md) | `Zainab Mobin` | - | Covered 🟩 |
2 | [Static Checking](./docs/2_staticChecking.md) | `Zainab Mobin` | - | Covered 🟩 |
3 | [Testing & Partitions](./docs/3_testing.md) | `Farhan Sajid` | `Zainab Mobin` | In Progress 🟨 |
4 | [Code Review and Version Control](./docs/4_codeReview.md) | `Arslan Ali`, `Farhan Sajid` | `Zainab Mobin` | In Progress 🟨 
5 | [Specifications](./docs/5_specifications.md) | `Arslan Ali` |  `Zainab Mobin` | In Progress 🟨 
6 | [Debugging](./docs/6_debugging.md) | `Farhan Sajid` |  `Zainab Mobin` | In Progress 🟨 
7 | [Immutability and Mutability](./docs/7_immutability.md) | `Arslan Ali` | - | Not started 🟥 | 
8 | [Recursion](./docs/8_recursion.md) | `Zainab Mobin` | - | In Progress 🟨 |
9 | [Recursive Data Types, Regex and grammar](./docs/9_recursiveDataTypeRegexGrammar.md) | `Zainab Mobin` | - | In Progress 🟨 |
10 | [ADTs and Invariants](./docs/10_ADTsInvriants.md) | `Arslan Ali` | - | Not started 🟥
11 | [Parser generator and ANTLR grammar](./docs/11_parserANTLR.md) | `Farhan Sajid` | - | Not started 🟥 
12 | [Traversing Parse Tree and AST](./docs/12_ASTtraversal.md) | `Zainab Mobin` | - | In Progress 🟨
13 | [Concurrency](./docs/13_concurrency.md) | `Arslan Ali` | `Zainab Mobin` | Not implemented ⛒
14 | [Little Languages](./docs/14_littleLanguages.md) | `Farhan Sajid` | `Zainab Mobin` |  In Progress 🟨

### Rubrics Unmapped:

- Concurrency: Intentionally left blank: *no concurrency primitives exist in the system, and no natural insertion point was identified.*
- DFA: Not applicable. *Deterministic Finite Automata could not be created.* The closest thing to it is a System execution FSM, where enforcement evaluates structured rules and agent steps rather than recognizing strings via DFA transitions.
