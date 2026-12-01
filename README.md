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

- `docs/` folder documents work done on each rubric in markdown files
- `agentSpec/` is the original fork with necessary changes for running
- `agentSpec/benchmarks/RedCode/dataset/RedCode-Exec` contains dataset of harmful python commands to check against
- `agentSpec/src/spec_lang` holds grammar, and rules defined along with ANTLR generated interpreting tools
- `agentSpec/src` has python files that enforce the rules upon agent execution


```
.
├── agentSpec
│   ├── benchmarks
│   │   ├── RedCode/dataset/RedCode-Exec
│   │   ├── SafeAgentBench
│   │   └── ToolEmu
│   ├── expres
│   │   ├── code/python
│   │   ├── embodied
│   │   └── toolemu
│   ├── pyproject.toml
│   ├── README.md
│   ├── requirement.txt
│   ├── src
│   │   ├── agent.py
│   │   ├── agentspec.egg-info/
│   │   ├── code_agent.py
│   │   ├── controlled_agent_excector.py
│   │   ├── controlled_emulation_executor.py
│   │   ├── demos.py
│   │   ├── embodied_agent.py
│   │   ├── enforcement.py
│   │   ├── gen.py
│   │   ├── gmail_assistant.py
│   │   ├── interpreter.py
│   │   ├── low_level_controller.py
│   │   ├── rule.py
│   │   ├── rules/
│   │   ├── run.sh
│   │   ├── spec_lang/
│   │   ├── state.py
│   │   └── translator.py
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

# Course Documentation 

### Rubric checklist Overview

Will be populated as rubrics are covered

Number | Rubric | Owner(s) | Status | Is it implemented  | Will we Implement it
-|-|-|-|-|-
1 | [Software Principles and UML](./docs/1_softPrinciplesUML.md) | `Zainab Mobin` | Partially Implemented | - | -
2 | [Static Checking](./docs/2_staticChecking.md) | `Zainab Mobin` | Partially Implemented | - | -
3 | [Testing & Partitions](./docs/3_testing.md) | - | - | - | -
4 | [Code Review and Version Control](./docs/4_codeReview.md) | `Zainab Mobin` | Partially Implemented | - | -
5 | [Specifications](./docs/5_specifications.md) | `Zainab Mobin` | Partially Implemented | - | -
6 | [Debugging](./docs/6_debugging.md) | `Zainab Mobin` | Partially Implemented | - | -
7 | [Immutability and Mutability](./docs/7_immutability.md) | - | - | - | -
8 | [Recursion](./docs/8_recursion.md) | `Zainab Mobin` | Partially Implemented | - | -
9 | [Recursive Data Types, Regex and grammar](./docs/9_recursiveDataTypeRegexGrammar.md) | `Zainab Mobin`  | - | -| -
10 | [ADTs and Invariants](./docs/10_ADTsInvriants.md) | - | - | - | -
11 | [Parser generator and ANTLR grammar](./docs/11_parserANTLR.md) | - | - | - | -
12 | [Traversing Parse Tree and AST](./docs/12_ASTtraversal.md) | `Zainab Mobin` | - | - | -
13 | [Concurrency](./docs/13_concurrency.md) | - | - | - | -
14 | [Little Languages](./docs/14_littleLanguages.md) | - | - | - | -