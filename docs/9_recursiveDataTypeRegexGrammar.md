
Mismatch in trigger rule, AgentSpec.g4 states it to be a text-based clause, the other considers it to be 

| Current Rule | Outdated |
| - | - |
| ![alt text](./img/9-trigger-rule.png) | ![alt text](./img/9-trigger-rule-outdated.png) |
| Figure: Trigger rule in AgentSpec | Figure: outdate rule causing inconsistencies |


`gen.py` contains obsolete trigger clause with DOT as the rule, giving static errors and giving consistency issues that prevent the project to run. Initially set to overwrite AgentSpec.g4 grammar, runing would break it with outdated grammar and sunsequently span across the ANTLR generated Parser, Interpreter and Lexer files
