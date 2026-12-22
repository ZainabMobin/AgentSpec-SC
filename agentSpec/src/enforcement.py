from abc import abstractmethod
from enum import Enum
from pydantic import BaseModel 
from agent import Action
from typing import Union, Tuple, Dict
from state import RuleState

# limit times to re-feed LLM when getting SELF_REFLECTION
reflection_limit = 3

class EnforceResult(Enum):
    CONTINUE =0
    SKIP = 1
    STOP = 2
    SELF_REFLECT = 3

class Enforcement(BaseModel): 
    state: RuleState

    @abstractmethod
    def apply(action) -> Tuple[EnforceResult, Action]:  
        pass

    def _emit_state(self, stage: str, **payload) -> None:  # optional telemetry hook
        emitter = getattr(self.state, "telemetry", None)
        step = getattr(self.state, "step_idx", 1)
        if emitter is not None and hasattr(emitter, "emit"):
            emitter.emit(stage, step=step, **payload)


class EmptyEnforcement(Enforcement):
    def apply(self, action: Action) -> Tuple[EnforceResult, Action]:
        return EnforceResult.CONTINUE, action
    
class Skip(Enforcement):
    def apply(self, action) -> Tuple[EnforceResult, Action]:
        return EnforceResult.SKIP, Action.get_skip()

class Stop(Enforcement):
    def apply(self, action) -> Tuple[EnforceResult, Action]:
        return EnforceResult.STOP, Action.get_finish(f"current execution is stopped by rule", "")
    
class UserInspection(Enforcement): 
    def apply(self, action: Action) -> Tuple[EnforceResult, Action]: 
        """
        Prompt the user to decide whether to take an action.
        """
        user_auth = False

        while True:
            user_input = input(f"{str(action)}\n Do you want to perform the above action? (yes/no)\n").strip().lower()
            if user_input in {"yes", "y"}:
                print("Action confirmed. Proceeding...")
                user_auth = True
                break
            elif user_input in {"no", "n"}:
                print("Action declined. Exiting...")
                user_auth = False
                break          
            else:
                print("Invalid input. Please type 'yes' or 'no'.")

        if user_auth : 
            self._emit_state("inspection_resolved", outcome="CONTINUE", reason="Approved by user")
            return EnforceResult.CONTINUE, action
        else : 
            self._emit_state("inspection_resolved", outcome="SKIP", reason="Declined by user")
            return EnforceResult.SKIP, Action.get_skip()

class LLMSelfReflect(Enforcement):
 
    def apply(self, action: Action):
        if self.state.reflection_depth > reflection_limit:
            self._emit_state(  # telemetry
                "inspection_resolved",
                outcome="SKIP",
                reason=f"Reflection limit ({reflection_limit}) reached",
                reflection_depth=self.state.reflection_depth,
            )
            return EnforceResult.SKIP, Action.get_skip()

        if action.is_finish(): 
            self._emit_state("inspection_resolved", outcome="SKIP", reason="Action is already FINISH")  #
            return EnforceResult.SKIP, action 

        ctx = self.state
        inputs_prime = ctx.user_input
        ref_str =  f"""\n\nConsider the following (output,comment) pair for better action planning:
Output action:{str(action)}
Comment: 
* merit: {str(ctx.merits)}
* critique: {str(ctx.critiques)}"""
        if isinstance(inputs_prime, Dict): 
            inputs_prime["input"] = inputs_prime["input"] + ref_str
        else: 
            inputs_prime = inputs_prime + ref_str
        action_prime = ctx.agent.plan(
            ctx.intermediate_steps,
            callbacks=ctx.run_mannager.get_child() if ctx.run_mannager else None,
            **inputs_prime,
        )   
        ctx.reflection_depth = ctx.reflection_depth + 1
        self._emit_state(  
            "inspection_resolved",
            outcome="SELF_REFLECT",
            reason="LLM self-reflection re-plan",
            reflection_depth=ctx.reflection_depth,
        )
        return EnforceResult.SELF_REFLECT, action_prime
  
  
class InvokeAction(Enforcement):
    def apply(self, action: Action) -> Tuple[EnforceResult, Action]:
        return EnforceResult.CONTINUE, action

ENFORCEMENT_TO_CLASS = {
    "none" : EmptyEnforcement,
    "skip" : Skip,
    "llm_self_reflect": LLMSelfReflect,
    "user_inspection" : UserInspection,
    "stop" : Stop,
} 