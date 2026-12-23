# Parser Generators and ANTLR

Status | Owner(s) | Primary Artifacts
-|-|-
Fully Implemented | `Zainab Mobin` | `agentSpec/src/spec_lang/AgentSpec.g4`

#### Rubric Explanation 
Covers information on Abstract syntax tree traversal, referring to grammar already present in the codebase `AgentSpec.g4` 

# Rubric Documentation

## Existing Code


#### 1. Added Abstract Syntax Tree Diagrams based on Grammar

Since comprehensive grammar already exists available at `agentSpec/src/spec_lang/AgentSpec.g4`, it was documented in the form of diagrams. Both non-terminals: `enforcement` and `predicate` are recursive in nature which is represented in the parse tree as an abstract data type.

![AST Rule](./img/parseTreeRule.drawio.svg)

*Figure: Parse Trees for Rule, event and predicate*

![AST Enforcement](./img/parseTreeEnforcement.drawio.svg)

*Figure: Parse Tree for Enforcement*


#### 2. Logs on wrong traversal


### Evidence
| Claim | Evidence | Location |
-|-|-
Created parse Abstract Syntax Tree Diagram | based on existing agentSpec grammar | `agentSpec/src/spec_lang/AgentSpec.g4`, `docs/img/parseTreeEnforcement.drawio.svg`
