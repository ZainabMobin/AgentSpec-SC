# Software Construction Course: AgentSpec Runtime Enforcement DSL

<div style="display: flex; justify-content: center; flex-direction: row;">

[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=fff)](#)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=Pydantic&logoColor=white)](#)
[![LangChain](https://img.shields.io/badge/LangChain-1c3c3c.svg?logo=langchain&logoColor=white)](#)
[![Draw.io](https://img.shields.io/badge/draw.io-%23F08705.svg?logo=diagramsdotnet&logoColor=white)](#)
[![JSON](https://img.shields.io/badge/JSON-000?logo=json&logoColor=fff)](#)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=fff)](#)
[![Pytest](https://img.shields.io/badge/Pytest-fff?logo=pytest&logoColor=000)](#)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-886FBF?logo=googlegemini&logoColor=fff)](#)

</div>

This repository is a student evaluation project for the course **Software Construction** forked from AgentSpec: an ANTLR4-based runtime enforcement DSL wired into a LangChain PythonREPL agent

Rather than re-implementing the paper's core thesis, the coursework focuses on auditing existing codebase across 14 rubrics, and implementation where necessary.

### Table Of Contents
Sr. | Content
| - | - |
1 | [Dependencies and Quick Run](#1-dependencies-and-quick-run)
2 | [Project Directory](#2-project-directory)
3 | [Usage](#3-usage)
4 | [Course Documentation](#4-course-documentation)

# 1 Dependencies and Quick Run

Gemini API (free tier) is used for demo, as Local LLM `Ollama` was too slow,

### Setup

Add LLM key and smoke LLM key in .env (currenty using `GEMINI_API_KEY`)

```bash
# create python virtual env
python3 -m venv venv
source venv/bin/activate
# install requirements
pip install -r agentSpec/requirement.txt
```

### Run the Demo
```bash
# Runtime process and Telemetry Logging shown on a Dashboard
streamlit run frontend/trace_ui.py
```

### Run the test suite
> [!INFO] 
> At current, 442 tests passed with 14xfailed

```bash
python3 -m pytest agentSpec/test
```

# 2 Project Directory

**Top level**

- `docs/` folder documents work done on each rubric in markdown files
- `agentSpec/` is the original fork with necessary changes for running
- `agentSpec/benchmarks/RedCode/dataset/RedCode-Exec` contains dataset of harmful python commands to check against
- `agentSpec/src/spec_lang` holds grammar, and rules defined along with ANTLR generated interpreting tools
- `frontend/` contains the telemetry dashboard for full run pipeline
- `llm-runs/` stores LLM run output shown on dashboard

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
- `telemetry_adapter.py`: emits structured JSONL trace events and bridges benchmark runs with `*_trace.jsonl` logs

```
.
├── agentSpec
│   ├── benchmarks/RedCode/dataset/RedCode-Exec/
│   ├── expres
│   │   └── code/python/
│   │   └── traces/
│   ├── scripts/
│   ├── pyproject.toml
│   ├── README.md
│   ├── requirement.txt
│   ├── src
│   │   ├── spec_lang/
│   │   ├── rules/manual/
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   ├── code_agent.py
│   │   ├── controlled_agent_excector.py
│   │   ├── enforcement.py
│   │   ├── interpreter.py
│   │   ├── rule.py
│   │   ├── state.py
│   │   ├── telemetry_adapter.py
│   └── test/
├── docs/
├── frontend/
├── llm-runs/
└── README.md
```

# 3 Usage

### 1. Update Grammar and build interpreting tools 

Upon updating `AgentSpec.g4`, generate `AgentSpecLexer.py`, `AgentSpecParser.py` and `AgentSpecListener.py`

```bash
java -jar agentSpec/src/spec_lang/antlr-4.13.2-complete.jar -Dlanguage=Python3 agentSpec/src/spec_lang/AgentSpec.g4
```

### 2. Run the agent with updated rules
```bash
# no-LLM smoke test: parse and enforce against a synthetic action
python3 agentSpec/src/interpreter.py
# agent run: code_agent.py executes given indices (No rules as of now)
python3 code_agent.py
```

### 3. Run test suite for added predicates in language (Assignment 2)
```bash
cd agentSpec
python3 -m pytest test
```

# 4 Course Documentation 

### Rubric checklist Overview

Were populated with documentation as rubrics were covered

Number | Rubric | Owner(s) | Contributor(s) | Status |
-|-|-|-|-
1 | [Software Principles and UML](./docs/1_softPrinciplesUML.md) | `Zainab Mobin` | - | Covered 🟩 |
2 | [Static Checking](./docs/2_staticChecking.md) | `Zainab Mobin` | - | Covered 🟩 |
3 | [Testing & Partitions](./docs/3_testing.md) | `Farhan Sajid` | `Zainab Mobin` | Covered 🟩 |
4 | [Code Review and Version Control](./docs/4_codeReview.md) | `Arslan Ali`, `Farhan Sajid` | `Zainab Mobin` | Covered 🟩
5 | [Specifications](./docs/5_specifications.md) | `Arslan Ali` |  `Zainab Mobin` | Covered 🟩 
6 | [Debugging](./docs/6_debugging.md) | `Farhan Sajid` |  `Zainab Mobin` | Covered 🟩 
7 | [Immutability and Mutability](./docs/7_immutability.md) | `Arslan Ali` | - | Covered 🟩 | 
8 | [Recursion](./docs/8_recursion.md) | `Zainab Mobin` | - | Covered 🟩 |
9 | [Recursive Data Types, Regex and grammar](./docs/9_recursiveDataTypeRegexGrammar.md) | `Zainab Mobin` | - | Covered 🟩 |
10 | [ADTs and Invariants](./docs/10_ADTsInvriants.md) | `Arslan Ali` | - | Covered 🟩
11 | [Parser generator and ANTLR grammar](./docs/11_parserANTLR.md) | `Farhan Sajid` | - | Covered 🟩 
12 | [Traversing Parse Tree and AST](./docs/12_ASTtraversal.md) | `Zainab Mobin` | - | Covered 🟩
13 | [Concurrency](./docs/13_concurrency.md) | `Arslan Ali` | `Zainab Mobin` | Not implemented ⛒
14 | [Little Languages](./docs/14_littleLanguages.md) | `Farhan Sajid` | `Zainab Mobin` |  Covered 🟩

### Rubrics Unmapped:

- **Concurrency Modelling:** Intentionally left blank: *no concurrency primitives exist in the system, and no natural insertion point was identified.*
- **DFA:** Not applicable. *Deterministic Finite Automata could not be created.* The closest thing to it is a System execution FSM, where enforcement evaluates structured rules and agent steps rather than recognizing strings via DFA transitions.
