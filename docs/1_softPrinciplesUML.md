
# Software Principles and UML Diagrams

Status | Owner(s) | Primary Artifacts
-|-|-
| Partially Implemented | `Zainab Mobin` | `src/rule.py`, `src/agent.py`
| Partially Implemented | `Zainab Mobin` | Whole codebase (UMLs)
| Partially Implemented | `Farhan Sajid` | Software principles: `src/rule.py`, `src/interpreter.py`, `src/enforcement.py` (branch `farhan-debugging-fixes`, commit `8bc722f`)
| Implemented | `Farhan Sajid` | UML sequence diagram of rule loading and rule checking (`docs/img/ruleCheckSequence.drawio.svg`)
| Partially Implemented | `Zainab Mobin` | `src/controlled_agent_executor.py`
| Implemented | `Zainab Mobin` | `src/controlled_agent_executor.py`, `expres/traces/index*_res_docstore.jsonl`, `frontend/trace_ui.py`, `src/telemetry_adapter.py`

#### Rubric Explanation 
Covers core software engineering principles that were covered in the whole codebase.

# Rubric Documentation

## Existing Code

#### 1. Hardcoded return class 

- Classmethods `from_text` in `src/rule.py` and `get_finish(), get_skip(), from_langchain()` in `src/agent.py`, return instance of the hardcoded class (such as Rule) instead of the caller class.

```python
@classmethod
def from_text(cls, rule_str:str) -> "Rule":
    ...
    return Rule(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
 ```

#### 2. Workflow diagram

While the repository has no linked system/UML diagrams iteself, some documentation is found in literature such as the [AgentSpec Research Paper](https://cposkitt.github.io/files/publications/agentspec_llm_enforcement_icse26.pdf) proposing its function.

![AgentSpec Workflow diagram](./img/AgentspecFunctionPaper.png)
*Figure: Purpose of the system, sourced from the AgentSpec research paper*

#### 3. Inheritance from Langchain Agent

The agent set in a controlled environment `ControlledAgentExecutor` is a child class of `AgentExecutor`, a langchain agent. With implementation methods overridden, the child class is able to extend and custimize the parent class's functions. 

#### 4. Modularity

Couping and Cohesion are seen in many parts, where runtime rule/enforcement classes are to be kept seperate from the executing agent framework, upholding the literature's claim of AgentSpec being **customizable** and **framework agnostic**.

#### 5. Inheritance of custom class `RuleState` with `BaseModel`


### Evidence
| Claim | Evidence | Location |
| - | - | - |
| Hardcoded return class types in classmethods | Return classes of type `Rule`, `Action`  | `src/rule.py: line 36`, `src/agent.py: line(s) 24, 32, 40` |
| AgentSpec workflow diagram explaining its main purpose | Available in literature/research paper | [AgentSpec Research Paper](https://cposkitt.github.io/files/publications/agentspec_llm_enforcement_icse26.pdf) Fig. 4 |
| Inheritance of `ControlledAgentExecutor` from `AgentExecutor`  | child class inherits from parent `AgentExecutor` | `src/controlled_agent_executor.py: line 33` |
| - | - | - |

## Log of Issues/Implementation Gaps Found 

#### 1. Hardcoding instead of Polymorphism in return type

- The functions are changed to return ageneric class `cls()`. If a class inherits from Rule, say CustomRule and CustomRule.from_text() is called, a class of type CustomRule is returned instad of Rule.

```python
@classmethod
def from_text(cls, rule_str:str) -> "Rule":
    ...
    return cls(raw=rule_str, event=rule_parser.event, id=rule_parser.getId())
```

- Similarly for other factory methods in `src/agent.py`, replacing Hardcoded return type `Action` with `cls()` ensures class children are successfully catered to.

#### 2. Insufficient diagrams 
Understanding the codebase for first timers is challenging. THe following Architecture diagram was prepared from the codebase for better documentation:

![Runtime Overview of the system](img/runtimeOverview.drawio.svg)

*Figure: Runtime Overview of the system, spanning build, runtime and external environment*

#### 3. Modular approach for testing
- Explicit python modules (with the file `__init__.py`) have not been created.
- `src/` has been declared a module so that functions/classes in its files can be easily imported, facilitating creation of helper functions for testing
- This is done for RuleInterpreter class from the file `src/interpret.py`, to be used by `src/test/testPredicate.py`


#### 4. Software principles applied to the rule core (Farhan Sajid)

The three 6.031 goals (safe from bugs, easy to understand, ready for change) were used to judge the core and to choose fixes. Work is on branch `farhan-debugging-fixes` (commit `8bc722f`, rebased on `main`, not merged yet).

- **Safe from bugs: fail fast.** `Rule.from_text` printed syntax errors and returned a broken `Rule`. It now raises `RuleSyntaxError` with line and column, and rejects text with zero or several rules. Turning this on showed that 30 of the 42 shipped `.ar` rules never parsed.
- **Safe from bugs: immutability and rep invariant.** `Rule` is now a frozen pydantic model with a documented rep invariant, abstraction function and a `check_rep()` that runs on every construction, so a rule cannot change after it has been checked.
- **Safe from bugs: no aliasing.** `LLMSelfReflect.apply` built its new prompt by mutating the shared `user_input` dict. It now builds a new dict.
- **Ready for change: DRY.** The lexer/parser setup was copy-pasted in three files and the copies disagreed about error handling. It is now one `parse_program()` that every caller uses.
- **Easy to understand.** Unknown predicates or enforcements now raise an error naming the bad value instead of a bare `KeyError`; leftover debug `print`s were removed.
- **Not changed yet (ready for change).** Every predicate name is a keyword in the `PREDICATE` lexer token and also an entry in the predicate table. Adding a predicate means editing the grammar and regenerating the lexer, and the two lists already drift (`destuctive_os_inst`). Making predicates identifiers looked up in the table at runtime would remove this.

#### 5. UML class diagrams

Class diagrams for ControlledAgentExecutor has been added

![Class diagram ControlledAgentExecutor](./img/agentClassDiagram.drawio.svg)
*Figure: Class diagram for ControlledAgentExecutor child of Langchain AgentExecutor*

Class diagram for `RuleState`


#### 6. FSM modelling for Control flow
The system goes through many states as the results sent by the LLM are parsed by the agent, which has been modelled as a Finite State Machine.

The synchronous AgentExecutor step loop is modelled with rule checks via both iterative loops (step loop and rule scan) and bounded recursion (nested `validate_and_enforce()`).

![](./img/EnforcementFSM.drawio.svg)

#### 7. UML sequence diagram of the rule core (Farhan Sajid)

The class diagram and the FSM above show the agent's structure and its states. They don't show the order of calls between `rule.py`, `interpreter.py` and `enforcement.py`, so a UML sequence diagram was drawn for that, from the code on `farhan-debugging-fixes`. It has two phases:

- **Loading a rule.** `Rule.from_text` sends the text to the shared `parse_program()`. A syntax error, or text with zero or several rules, raises `RuleSyntaxError` straight back to the caller. Otherwise a frozen `Rule` is built and `check_rep()` runs on it.
- **Checking one planned action.** `validate_and_enforce` loops over the rules. For each rule that `triggered()` matches, a new `RuleInterpreter` parses the rule again, evaluates its predicates through `predicate_table` (stopping at the first false one), looks up the enforcement in `ENFORCEMENT_TO_CLASS` and calls `apply()`. The `EnforceResult` then decides: continue with the next rule, skip, stop, or self-reflect, which calls `validate_and_enforce` again on the new action.

The yellow notes mark where the principles in section 4 act in the flow (fail fast, DRY, immutability, no aliasing).

![Sequence diagram of rule loading and rule checking](./img/ruleCheckSequence.drawio.svg)
*Figure: UML sequence diagram of rule loading (`Rule.from_text`) and rule checking (`validate_and_enforce`)*

#### 8. Adding decoupled `TelemetryEvent` in program flow 

- **Dependency Injection & Null Object:** TelemetryEmitter accepts optional sinks and falls back to NoOpSink so existing callers remain backwards-compatible and telemetry failures do not crash runs.
- **Event Sink Observer Decoupling:** TelemetryEvent decoupled from ControlledAgentExecutor.
- **Artifact & Process Isolation:** `expres/traces/index*_res_docstore.jsonl` stays untouched for evaluate() while traces write to sibling *_trace.jsonl files.

### Evidence
| Claim | Evidence | Location |
-|-|-
| Add Polymorphism for return type | return cls() instead of hardcoded Rule/Agent |`src/rule.py: line 36`, `src/agent.py: line(s) 24, 32, 40`|
| Missing Architecture diagram | Created on `draw.io`, spanning multiple layers of the codebase| Path: `docs/img/runtimeOverview.drawio.svg`
Declare python modules for class imports | creation of `__init__.py` in `src/` | `src/` folder, `src/spec_lang/`
| Fail fast on invalid rules | `RuleSyntaxError`; `test_from_text_rejects_invalid_rules`, `test_from_text_rejects_two_rules` | `src/rule.py` on `farhan-debugging-fixes` (`8bc722f`) |
| Immutable `Rule` with rep invariant | `frozen=True`, `check_rep()`; `test_rule_is_immutable`, `test_rule_rep_invariant_checked` | `src/rule.py` on `farhan-debugging-fixes` |
| Aliasing removed | `test_self_reflect_does_not_mutate_shared_user_input` | `src/enforcement.py` on `farhan-debugging-fixes` |
| One shared parser (DRY) | `parse_program()` used by `rule.py`, `interpreter.py`, `test_parse.py` | `src/rule.py` on `farhan-debugging-fixes` |
| Added UML Class diagram | Created on `draw.io` | Path: `/docs/img/agentClassDiagram.drawio.svg` |
| Added Control flow FSM model | Created on `draw.io` | Path: `docs/img/EnforcementFSM.drawio.svg` |
| Added UML sequence diagram of the rule core | Drawn from `Rule.from_text`, `validate_and_enforce`, `RuleInterpreter.verify_and_enforce`, `Enforcement.apply`; opens in `draw.io` | Path: `docs/img/ruleCheckSequence.drawio.svg` |


## Notable Observations