"""
SEPL Learning Implementation
Self-Evolution Protocol Layer - Self-Learning Mechanisms

[SPECIFIED] §3.2.1, Definition 3.4: Evolvable Variable Set
"We define the universal set of evolvable variables, Vevo, as the union of all 
managed resource entities and execution artifacts:
Vevo = ∪_τ E_τ ∪ {y}"

[SPECIFIED] §3.2.2: Variable Lifting
"This abstraction projects discrete, heterogeneous RSPL resources onto a unified 
representation of evolvable variables."

[SPECIFIED] §3.2.3, Algorithm 1: SEPL Evolutionary Loop
"Starting from an initial state V^(0)_evo, SEPL iteratively executes the system..."

[SPECIFIED] §4.1: Self-Evolution in AGS
"Interleaved with the bus coordination loop, AGS triggers the SEPL evolutionary 
loop whenever observational traces signal correctable failures or suboptimal performance."
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from enum import Enum

from .curriculum import (
    SEPLMathOptimizer, ReflectionOptimizer, TextGradOptimizer,
    ReinforcePlusPlusOptimizer, GRPOOptimizer, SEPLConfig,
    Trace, EvolvableVariable, EvaluationResult
)
from .registry import RSPLRegistry, EntityType, ResourceEntity
from .environment import RSPLEnvironment, ExecutionResult


class VariableLifting:
    """
    [SPECIFIED] §3.2.1, Definition 3.4: Variable Lifting
    "This abstraction projects discrete, heterogeneous RSPL resources (e.g., prompts, 
    tool implementations, and memory modules) into a unified evolvable variable space."
    
    "each variable v ∈ Vevo is associated with a binary learnability constraint gv, 
    thereby strictly defining the trainable parameter subspace Θ = {v ∈ Vevo | gv = 1}"
    """
    
    def __init__(self, registry: RSPLRegistry, include_artifacts: bool = True):
        self.registry = registry
        self.include_artifacts = include_artifacts
    
    def lift(self, execution_artifacts: Optional[Dict[str, Any]] = None) -> List[EvolvableVariable]:
        """
        [SPECIFIED] §3.2.1, Equation 4:
        Vevo = (∪_τ E_τ) ∪ {y}
        
        Lift all RSPL resources and execution artifacts into evolvable variables.
        """
        variables = []
        
        # Lift resources from all entity types
        for entity_type in EntityType:
            manager = self.registry.get_manager(entity_type)
            for name in manager.list():
                record = manager.get(name)
                if record:
                    var = self._resource_to_variable(record)
                    variables.append(var)
        
        # Include execution artifacts (y)
        if self.include_artifacts and execution_artifacts:
            for key, value in execution_artifacts.items():
                variables.append(EvolvableVariable(
                    name=f"artifact_{key}",
                    value=value,
                    trainable=True,  # Execution artifacts are typically trainable
                    metadata={"type": "execution_artifact", "source": key},
                ))
        
        return variables
    
    def _resource_to_variable(self, record) -> EvolvableVariable:
        """Convert a resource registration record to an evolvable variable."""
        # Extract value based on entity type
        if record.entity.entity_type == EntityType.PROMPT:
            value = record.entity.metadata.get("text", record.implementation)
        elif record.entity.entity_type == EntityType.TOOL:
            value = record.implementation  # Source code
        elif record.entity.entity_type == EntityType.MEM:
            value = record.entity.metadata
        else:
            value = record.implementation
        
        return EvolvableVariable(
            name=f"{record.entity.entity_type.value}_{record.entity.name}",
            value=value,
            trainable=record.entity.trainable,
            metadata={
                "entity_type": record.entity.entity_type.value,
                "version": record.version,
                "description": record.entity.description,
            },
        )
    
    def unlift(self, variables: List[EvolvableVariable]) -> Dict[str, Any]:
        """
        Convert evolvable variables back to resource updates.
        
        Returns a dictionary mapping resource names to their updated values.
        """
        updates = {}
        
        for var in variables:
            # Parse variable name to extract entity type and resource name
            parts = var.name.split("_", 1)
            if len(parts) == 2:
                entity_type_str, resource_name = parts
                updates[resource_name] = {
                    "value": var.value,
                    "entity_type": entity_type_str,
                    "trainable": var.trainable,
                }
        
        return updates


@dataclass
class EvolutionStep:
    """Record of one evolution iteration."""
    iteration: int
    trace: Trace
    hypotheses: List[str]
    modifications: int
    evaluation: EvaluationResult
    accepted: bool


class EvolutionaryLoop:
    """
    [SPECIFIED] §3.2.3, Algorithm 1: SEPL Evolutionary Loop
    
    "Starting from an initial state V^(0)_evo, SEPL iteratively executes the system 
    to generate observational traces (Z), derives causal failure hypotheses (H), and 
    synthesizes modification primitives (D)."
    
    "The loop is closed via the evaluation space S and the commit operator κ. 
    This design ensures that self-evolution is not a random walk, but a directed 
    trajectory that is grounded in execution data, traceable through versioned updates, 
    and monotonically improving under strictly defined safety invariants."
    
    [SPECIFIED] §4.1: "Self-Evolution. Interleaved with the bus coordination loop, 
    AGS triggers the SEPL evolutionary loop whenever observational traces signal 
    correctable failures or suboptimal performance."
    """
    
    def __init__(
        self,
        optimizer: SEPLMathOptimizer,
        variable_lifting: VariableLifting,
        registry: RSPLRegistry,
        environment: Optional[RSPLEnvironment] = None,
    ):
        self.optimizer = optimizer
        self.variable_lifting = variable_lifting
        self.registry = registry
        self.environment = environment
        self.history: List[EvolutionStep] = []
        self.current_variables: List[EvolvableVariable] = []
    
    def initialize(self, execution_artifacts: Optional[Dict[str, Any]] = None) -> List[EvolvableVariable]:
        """
        [SPECIFIED] §3.2.3, Algorithm 1, Line 2:
        "V^(0)_evo ← VariableLifting(A)"
        """
        self.current_variables = self.variable_lifting.lift(execution_artifacts)
        return self.current_variables
    
    def execute(self, task_fn: Callable[[], ExecutionResult]) -> Trace:
        """
        [SPECIFIED] §3.2.3, Algorithm 1, Line 3:
        "Z^(0) ← Execute(A, V^(0)_evo)"
        
        Execute the agent system and collect observational traces.
        """
        result = task_fn()
        return result.to_trace()
    
    def step(self, objective: Dict[str, Any], task_fn: Callable[[], ExecutionResult]) -> Tuple[bool, EvaluationResult]:
        """
        Execute one iteration of the evolutionary loop.
        
        [SPECIFIED] §3.2.3, Algorithm 1, Lines 7-15:
        - Phase 1: Diagnosis & Proposal (Reflect, Select)
        - Phase 2: Mutation & Verification (Improve, Evaluate)
        - Phase 3: Gating & Transition (Commit)
        """
        # Execute to get trace
        trace = self.execute(task_fn)
        
        # Phase 1: Reflect (ρ)
        hypotheses = self.optimizer.reflect(trace, self.current_variables)
        
        # Phase 1: Select (σ)
        modifications = self.optimizer.select(self.current_variables, hypotheses)
        
        # Phase 2: Improve (ι)
        candidate_variables = self.optimizer.improve(self.current_variables, modifications)
        
        # Phase 2: Evaluate (ε)
        evaluation = self.optimizer.evaluate(candidate_variables, objective)
        
        # Phase 3: Commit (κ)
        new_variables = self.optimizer.commit(candidate_variables, evaluation, self.current_variables)
        accepted = new_variables is candidate_variables
        
        # Record step
        step = EvolutionStep(
            iteration=len(self.history),
            trace=trace,
            hypotheses=[h.to_text() for h in hypotheses],
            modifications=len(modifications),
            evaluation=evaluation,
            accepted=accepted,
        )
        self.history.append(step)
        
        # Update current variables
        self.current_variables = new_variables
        
        # Apply updates to registry if accepted
        if accepted:
            self._apply_to_registry(candidate_variables)
        
        return accepted, evaluation
    
    def evolve(
        self,
        objective: Dict[str, Any],
        task_fn: Callable[[], ExecutionResult],
        max_iterations: Optional[int] = None,
        convergence_fn: Optional[Callable[[EvaluationResult], bool]] = None,
    ) -> Tuple[List[EvolvableVariable], List[EvolutionStep]]:
        """
        [SPECIFIED] §3.2.3, Algorithm 1: Full Evolutionary Loop
        
        "for t = 0, 1, ..., T-1:
            H^(t) ← ρ(Z^(t), V^(t)_evo)
            D^(t) ← σ(V^(t)_evo, H^(t))
            Ṽ^(t+1)_evo ← ι(V^(t)_evo, D^(t))
            S^(t+1) ← ε(Ṽ^(t+1)_evo, G)
            V^(t+1)_evo ← κ(Ṽ^(t+1)_evo, S^(t+1))
            Z^(t+1) ← Execute(A, V^(t+1)_evo)"
        """
        max_iter = max_iterations or self.optimizer.config.max_iterations
        
        # Initialize if not already done
        if not self.current_variables:
            self.initialize()
        
        for t in range(max_iter):
            accepted, evaluation = self.step(objective, task_fn)
            
            # Check convergence
            if convergence_fn and convergence_fn(evaluation):
                break
            
            # Check if fully converged (perfect score)
            if evaluation.score >= 1.0 and evaluation.safety_passed:
                break
        
        return self.current_variables, self.history
    
    def _apply_to_registry(self, variables: List[EvolvableVariable]) -> None:
        """Apply updated variables back to the RSPL registry."""
        updates = self.variable_lifting.unlift(variables)
        
        for resource_name, update in updates.items():
            entity_type_str = update.get("entity_type")
            
            # Find the appropriate manager
            for entity_type in EntityType:
                if entity_type.value == entity_type_str:
                    manager = self.registry.get_manager(entity_type)
                    
                    # Update via set_variables operator
                    manager.set_variables(resource_name, {
                        "implementation": update["value"],
                    })
                    break
    
    def get_trainable_subspace(self) -> List[EvolvableVariable]:
        """
        [SPECIFIED] §3.2.1, Definition 3.4:
        "Θ = {v ∈ Vevo | gv = 1}"
        
        Get the trainable subspace of evolvable variables.
        """
        return [v for v in self.current_variables if v.is_trainable()]
    
    def get_history_summary(self) -> Dict[str, Any]:
        """Get summary of evolution history."""
        if not self.history:
            return {"iterations": 0, "improvements": 0}
        
        accepted_steps = [s for s in self.history if s.accepted]
        
        return {
            "iterations": len(self.history),
            "improvements": len(accepted_steps),
            "final_score": self.history[-1].evaluation.score,
            "acceptance_rate": len(accepted_steps) / len(self.history),
            "safety_violations": sum(1 for s in self.history if not s.evaluation.safety_passed),
        }


def create_optimizer(config: SEPLConfig, **kwargs) -> SEPLMathOptimizer:
    """
    Factory function to create the appropriate optimizer based on configuration.
    
    [SPECIFIED] §4.2: "The AGP protocol is agnostic to the specific optimization 
    strategy: any procedure that conforms to the five-operator SEPL interface 
    (ρ, σ, ι, ε, κ) can serve as the evolutionary engine."
    """
    if config.optimizer == OptimizerType.REFLECTION:
        return ReflectionOptimizer(config, llm_client=kwargs.get("llm_client"))
    elif config.optimizer == OptimizerType.TEXTGRAD:
        return TextGradOptimizer(
            config,
            evaluator_llm=kwargs.get("evaluator_llm"),
            optimizer_llm=kwargs.get("optimizer_llm"),
        )
    elif config.optimizer == OptimizerType.REINFORCE_PLUS_PLUS:
        return ReinforcePlusPlusOptimizer(config)
    elif config.optimizer == OptimizerType.GRPO:
        return GRPOOptimizer(config)
    else:
        raise ValueError(f"Unknown optimizer type: {config.optimizer}")


# Convenience imports for the learning module
from .curriculum import OptimizerType  # noqa: F401