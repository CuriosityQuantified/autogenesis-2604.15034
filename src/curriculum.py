"""
SEPL Curriculum and Optimizer Implementation
Self-Evolution Protocol Layer - Operator Algebra and Optimization Strategies

[SPECIFIED] §3.2.2, Operator Algebra:
"Reflect (ρ). Defined as ρ : Z × Vevo → ℘(H), this operator bridges the gap 
between raw observation and optimization direction."

[SPECIFIED] §3.2.2:
"Select (σ). Formulated as σ : Vevo × ℘(H) → ℘(D), this operator acts as the generative policy."

[SPECIFIED] §3.2.2:
"Improve (ι). The mutation operator, ι : Vevo × ℘(D) → V'evo, executes the physical state transition."

[SPECIFIED] §3.2.2:
"Evaluate (ε). Specified as ε : V'evo × G → S, this operator serves as the objective function."

[SPECIFIED] §3.2.2:
"Commit (κ). Operating as κ : V'evo × S → Vevo, this function acts as a conditional gating mechanism."

[SPECIFIED] §3.2.3, Algorithm 1: SEPL Evolutionary Loop
"Starting from an initial state V^(0)_evo, SEPL iteratively executes the system to 
generate observational traces (Z), derives causal failure hypotheses (H), and 
synthesizes modification primitives (D)."
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union
from enum import Enum
import random
import math


class OptimizerType(Enum):
    """[SPECIFIED] §4.2: Supported optimizer types"""
    REFLECTION = "reflection"
    TEXTGRAD = "textgrad"
    REINFORCE_PLUS_PLUS = "reinforce++"
    GRPO = "grpo"


@dataclass
class SEPLConfig:
    """
    [SPECIFIED] §3.2: SEPL Configuration
    Configuration for the Self-Evolution Protocol Layer.
    """
    max_iterations: int = 3
    optimizer: OptimizerType = OptimizerType.REFLECTION
    
    # Reflection optimizer settings
    reflection_temperature: float = 0.7
    
    # TextGrad settings
    textgrad_learning_rate: float = 0.1
    textgrad_optimizer_model: str = "gpt-4"
    
    # RL settings (Reinforce++ and GRPO)
    rl_clip_epsilon: float = 0.2
    rl_beta_penalty: float = 0.1
    rl_num_candidates: int = 4  # K for GRPO
    
    # Commit settings
    accept_threshold: float = 0.0  # Minimum improvement to accept
    safety_check: bool = True
    
    def __post_init__(self):
        if isinstance(self.optimizer, str):
            self.optimizer = OptimizerType(self.optimizer)


@dataclass
class Trace:
    """
    [SPECIFIED] §3.2.2: Trace Space Z
    "guarantees system observability"
    """
    execution_log: List[Dict[str, Any]] = field(default_factory=list)
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    intermediate_decisions: List[Dict[str, Any]] = field(default_factory=list)
    tool_interactions: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    latencies: List[float] = field(default_factory=list)
    reward_signals: List[float] = field(default_factory=list)
    
    def add_step(self, step_type: str, data: Dict[str, Any]) -> None:
        """Add a step to the execution trace."""
        self.execution_log.append({
            "type": step_type,
            "timestamp": len(self.execution_log),
            "data": data,
        })
    
    def to_text(self) -> str:
        """Convert trace to text for LLM processing."""
        text_parts = []
        for log in self.execution_log:
            text_parts.append(f"[{log['type']}] {log['data']}")
        return "\n".join(text_parts)


@dataclass
class Hypothesis:
    """
    [SPECIFIED] §3.2.2: Hypothesis Space H
    "provides the basis for semantic error attribution"
    """
    description: str
    affected_variables: List[str] = field(default_factory=list)
    severity: float = 0.5  # 0-1 scale
    category: str = "general"  # e.g., "prompt", "tool", "logic", "syntax"
    
    def to_text(self) -> str:
        """Convert hypothesis to text for LLM processing."""
        return f"[{self.category}] {self.description} (severity: {self.severity:.2f})"


@dataclass
class Modification:
    """
    [SPECIFIED] §3.2.2: Modification Space D
    "formalizes the modification primitives"
    """
    target_variable: str
    operation: str  # "append", "replace", "delete", "insert"
    content: str
    reason: str = ""
    
    def apply(self, current_value: str) -> str:
        """Apply modification to current value."""
        if self.operation == "replace":
            return self.content
        elif self.operation == "append":
            return current_value + "\n" + self.content
        elif self.operation == "prepend":
            return self.content + "\n" + current_value
        elif self.operation == "delete":
            return current_value.replace(self.content, "")
        elif self.operation == "insert_after":
            # [ASSUMPTION: Simple string insertion]
            return current_value + self.content
        else:
            return self.content


@dataclass
class EvaluationResult:
    """
    [SPECIFIED] §3.2.2: Evaluation Space S
    "encapsulates performance metrics and safety status"
    """
    score: float = 0.0
    safety_passed: bool = True
    metrics: Dict[str, float] = field(default_factory=dict)
    feedback: str = ""
    
    def is_better_than(self, other: EvaluationResult) -> bool:
        """Compare if this result is better than another."""
        if not self.safety_passed:
            return False
        if not other.safety_passed:
            return True
        return self.score > other.score


@dataclass
class EvolvableVariable:
    """
    [SPECIFIED] §3.2.1, Definition 3.4: Evolvable Variable
    "each variable v ∈ Vevo is associated with a binary learnability constraint gv"
    """
    name: str
    value: Any
    trainable: bool = True  # g_v ∈ {0, 1}
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def is_trainable(self) -> bool:
        """Check if variable is in trainable subspace Θ."""
        return self.trainable


class SEPLMathOptimizer(ABC):
    """
    [SPECIFIED] §3.2: SEPL Optimizer Base Class
    "any procedure that conforms to the five-operator SEPL interface (ρ, σ, ι, ε, κ) 
    can serve as the evolutionary engine"
    
    Implements the five atomic operators:
    - Reflect (ρ): Maps execution traces to causal failure hypotheses
    - Select (σ): Translates hypotheses to modification proposals  
    - Improve (ι): Applies updates via RSPL interfaces
    - Evaluate (ε): Maps candidate state to evaluation space
    - Commit (κ): Conditional gating with safety invariants
    """
    
    def __init__(self, config: SEPLConfig):
        self.config = config
        self.history: List[Dict[str, Any]] = []
    
    # ==================== Operator Algebra ====================
    
    @abstractmethod
    def reflect(self, trace: Trace, variables: List[EvolvableVariable]) -> List[Hypothesis]:
        """
        [SPECIFIED] §3.2.2: Reflect operator ρ
        "ρ : Z × Vevo → ℘(H), this operator bridges the gap between raw observation 
        and optimization direction. It approximates the 'semantic gradient' of the 
        system by mapping high-dimensional execution traces to specific, causal 
        failure hypotheses within the variable space."
        """
        pass
    
    @abstractmethod
    def select(self, variables: List[EvolvableVariable], hypotheses: List[Hypothesis]) -> List[Modification]:
        """
        [SPECIFIED] §3.2.2: Select operator σ
        "σ : Vevo × ℘(H) → ℘(D), this operator acts as the generative policy. 
        It translates diagnostic hypotheses into concrete update proposals, sampling 
        candidate modifications D designed to minimize the identified error signal 
        subject to structural constraints."
        """
        pass
    
    def improve(self, variables: List[EvolvableVariable], modifications: List[Modification]) -> List[EvolvableVariable]:
        """
        [SPECIFIED] §3.2.2: Improve operator ι
        "ι : Vevo × ℘(D) → V'evo, executes the physical state transition. 
        It applies discrete updates D via standardized RSPL interfaces to yield 
        a provisional candidate state."
        
        [ASSUMPTION: Default implementation applies modifications directly]
        """
        new_variables = []
        
        for var in variables:
            new_var = EvolvableVariable(
                name=var.name,
                value=var.value,
                trainable=var.trainable,
                metadata=var.metadata.copy(),
            )
            
            # Apply modifications targeting this variable
            for mod in modifications:
                if mod.target_variable == var.name and var.is_trainable():
                    if isinstance(var.value, str):
                        new_var.value = mod.apply(var.value)
                    else:
                        # [ASSUMPTION: Non-string values are replaced]
                        new_var.value = mod.content
            
            new_variables.append(new_var)
        
        return new_variables
    
    @abstractmethod
    def evaluate(self, candidate_variables: List[EvolvableVariable], objective: Dict[str, Any]) -> EvaluationResult:
        """
        [SPECIFIED] §3.2.2: Evaluate operator ε
        "ε : V'evo × G → S, this operator serves as the objective function. 
        It maps the candidate state and goal specification to the evaluation 
        space S (comprising quantitative scores and strict safety invariants)."
        """
        pass
    
    def commit(self, candidate_variables: List[EvolvableVariable], evaluation: EvaluationResult, 
               current_variables: List[EvolvableVariable]) -> List[EvolvableVariable]:
        """
        [SPECIFIED] §3.2.2: Commit operator κ
        "κ : V'evo × S → Vevo, this function acts as a conditional gating mechanism. 
        It utilizes the evaluation signals in S to govern state transition, rigorously 
        enforcing safety invariants and performance monotonicity by accepting the 
        candidate V'evo only when specific success criteria are met."
        """
        if not evaluation.safety_passed:
            return current_variables
        
        if evaluation.score < self.config.accept_threshold:
            return current_variables
        
        # Accept candidate
        return candidate_variables
    
    # ==================== Evolutionary Loop ====================
    
    def optimize(self, initial_variables: List[EvolvableVariable], 
                 objective: Dict[str, Any],
                 execute_fn: Callable[[List[EvolvableVariable]], Trace]) -> Tuple[List[EvolvableVariable], List[Dict]]:
        """
        [SPECIFIED] §3.2.3, Algorithm 1: SEPL Evolutionary Loop
        
        Starting from an initial state V^(0)_evo, SEPL iteratively:
        1. Executes the system to generate observational traces (Z)
        2. Derives causal failure hypotheses (H) via Reflect
        3. Synthesizes modification primitives (D) via Select
        4. Applies updates via Improve
        5. Evaluates via Evaluate
        6. Commits or rolls back via Commit
        """
        variables = initial_variables
        history = []
        
        for t in range(self.config.max_iterations):
            # Phase 0: Execute
            trace = execute_fn(variables)
            
            # Phase 1: Diagnosis & Proposal
            hypotheses = self.reflect(trace, variables)
            modifications = self.select(variables, hypotheses)
            
            # Phase 2: Mutation & Verification
            candidate_variables = self.improve(variables, modifications)
            evaluation = self.evaluate(candidate_variables, objective)
            
            # Phase 3: Gating & Transition
            new_variables = self.commit(candidate_variables, evaluation, variables)
            accepted = new_variables is candidate_variables
            
            # Record history
            history.append({
                "iteration": t,
                "hypotheses": [h.to_text() for h in hypotheses],
                "modifications": len(modifications),
                "evaluation_score": evaluation.score,
                "safety_passed": evaluation.safety_passed,
                "accepted": accepted,
            })
            
            variables = new_variables
            
            # Check convergence
            if accepted and evaluation.score >= 1.0:
                break
        
        return variables, history


class ReflectionOptimizer(SEPLMathOptimizer):
    """
    [SPECIFIED] §4.2: Reflection Optimizer
    "The default optimizer in our experiments implements the SEPL loop through 
    natural-language reflection. Given an execution trace Z(t) and the current 
    evolvable state V(t)_evo, the Reflect operator ρ prompts the backbone LLM 
    to analyze failures and generate structured diagnostic hypotheses H(t) 
    in natural language."
    
    [SPECIFIED] §C.2.4, Algorithm 2: Reflection Optimizer Evolutionary Loop
    """
    
    def __init__(self, config: SEPLConfig, llm_client: Optional[Any] = None):
        super().__init__(config)
        self.llm_client = llm_client
    
    def reflect(self, trace: Trace, variables: List[EvolvableVariable]) -> List[Hypothesis]:
        """
        [SPECIFIED] §C.2.4:
        "Reflect (ρ). Defined as ρ : Z × Vevo → ℘(H), this operator bridges the gap 
        between raw observation and optimization direction."
        
        [ASSUMPTION: Uses rule-based reflection when LLM not available]
        """
        hypotheses = []
        
        # Analyze trace for common failure patterns
        trace_text = trace.to_text().lower()
        
        # Pattern-based hypothesis generation
        error_patterns = {
            "syntax": ["syntax error", "parse error", "invalid syntax"],
            "logic": ["incorrect", "wrong answer", "mismatch"],
            "tool": ["tool error", "execution failed", "timeout"],
            "prompt": ["unclear", "ambiguous", "missing instruction"],
        }
        
        for category, patterns in error_patterns.items():
            for pattern in patterns:
                if pattern in trace_text:
                    # Find trainable variables that might be related
                    affected = [v.name for v in variables if v.is_trainable()]
                    
                    hypotheses.append(Hypothesis(
                        description=f"Detected {category} issue: {pattern}",
                        affected_variables=affected[:3],  # Top 3 candidates
                        severity=0.7,
                        category=category,
                    ))
                    break
        
        # If no errors found but low reward, suggest improvement
        if not hypotheses and trace.reward_signals:
            avg_reward = sum(trace.reward_signals) / len(trace.reward_signals)
            if avg_reward < 0.8:
                hypotheses.append(Hypothesis(
                    description="Low reward signal suggests room for improvement",
                    affected_variables=[v.name for v in variables if v.is_trainable()],
                    severity=0.5,
                    category="optimization",
                ))
        
        return hypotheses if hypotheses else [Hypothesis(
            description="No specific issues detected; general refinement may help",
            affected_variables=[v.name for v in variables if v.is_trainable()][:1],
            severity=0.3,
            category="general",
        )]
    
    def select(self, variables: List[EvolvableVariable], hypotheses: List[Hypothesis]) -> List[Modification]:
        """
        [SPECIFIED] §C.2.4:
        "Select (σ). Formulated as σ : Vevo × ℘(H) → ℘(D), this operator acts 
        as the generative policy. It translates diagnostic hypotheses into concrete 
        update proposals."
        """
        modifications = []
        
        for hypothesis in hypotheses:
            for var_name in hypothesis.affected_variables:
                var = next((v for v in variables if v.name == var_name), None)
                if not var or not var.is_trainable():
                    continue
                
                # Generate modification based on hypothesis category
                if hypothesis.category == "syntax":
                    modifications.append(Modification(
                        target_variable=var_name,
                        operation="replace",
                        content=f"# Fixed syntax based on: {hypothesis.description}\n{var.value}",
                        reason=hypothesis.description,
                    ))
                elif hypothesis.category == "prompt":
                    modifications.append(Modification(
                        target_variable=var_name,
                        operation="append",
                        content=f"\n# Additional instruction to address: {hypothesis.description}",
                        reason=hypothesis.description,
                    ))
                elif hypothesis.category == "tool":
                    modifications.append(Modification(
                        target_variable=var_name,
                        operation="append",
                        content=f"\n# Error handling for: {hypothesis.description}",
                        reason=hypothesis.description,
                    ))
                else:
                    modifications.append(Modification(
                        target_variable=var_name,
                        operation="append",
                        content=f"\n# Refined based on: {hypothesis.description}",
                        reason=hypothesis.description,
                    ))
        
        return modifications
    
    def evaluate(self, candidate_variables: List[EvolvableVariable], objective: Dict[str, Any]) -> EvaluationResult:
        """
        [SPECIFIED] §C.2.4:
        "Evaluate (ε). Specified as ε : V'evo × G → S, this operator serves as 
        the objective function."
        """
        # [ASSUMPTION: Simple heuristic evaluation; production would use actual execution]
        score = 0.5  # Base score
        
        # Check safety (basic validation)
        safety_passed = True
        for var in candidate_variables:
            if isinstance(var.value, str):
                # Check for dangerous patterns
                dangerous = ["exec(", "eval(", "__import__", "os.system"]
                for pattern in dangerous:
                    if pattern in var.value and var.name not in ["tool", "executor"]:
                        safety_passed = False
                        break
        
        # Calculate score based on objective
        if "target" in objective:
            # Compare candidate to target
            target = objective["target"]
            for var in candidate_variables:
                if var.name == "solution" and isinstance(var.value, str):
                    # Simple string similarity
                    if isinstance(target, str):
                        similarity = self._string_similarity(var.value, target)
                        score = similarity
        
        return EvaluationResult(
            score=score,
            safety_passed=safety_passed,
            metrics={"completeness": score, "safety": 1.0 if safety_passed else 0.0},
        )
    
    def _string_similarity(self, s1: str, s2: str) -> float:
        """[ASSUMPTION: Simple Jaccard similarity for strings]"""
        set1 = set(s1.lower().split())
        set2 = set(s2.lower().split())
        if not set1 or not set2:
            return 0.0
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / union if union > 0 else 0.0


class TextGradOptimizer(SEPLMathOptimizer):
    """
    [SPECIFIED] §4.2, §C.2.5: TextGrad Optimizer
    "TextGrad (Yuksekgonul et al., 2025) treats the natural-language feedback 
    produced by ρ as a 'textual gradient' and applies gradient-descent-like 
    updates to string-valued variables (prompts, code)."
    
    [SPECIFIED] §C.2.5, Algorithm 3: TextGrad Prompt Optimization Loop
    """
    
    def __init__(self, config: SEPLConfig, evaluator_llm: Optional[Any] = None, 
                 optimizer_llm: Optional[Any] = None):
        super().__init__(config)
        self.evaluator_llm = evaluator_llm
        self.optimizer_llm = optimizer_llm
    
    def reflect(self, trace: Trace, variables: List[EvolvableVariable]) -> List[Hypothesis]:
        """
        [SPECIFIED] §C.2.5:
        "Execute (χtg). χtg : (A, Vevo, x, f) → Z runs the agent..."
        "Loss (λtg). λtg : Z → Gtg, where Gtg is a space of natural-language critiques 
        (textual gradients)."
        
        The "reflection" in TextGrad is the textual gradient/critique.
        """
        # Generate critique based on trace
        critique = self._generate_critique(trace)
        
        return [Hypothesis(
            description=critique,
            affected_variables=[v.name for v in variables if v.is_trainable() and isinstance(v.value, str)],
            severity=0.6,
            category="textual_gradient",
        )]
    
    def _generate_critique(self, trace: Trace) -> str:
        """Generate natural language critique from trace."""
        # [ASSUMPTION: Rule-based critique generation]
        critiques = []
        
        if trace.errors:
            critiques.append(f"Execution errors: {', '.join(trace.errors[:3])}")
        
        if trace.reward_signals:
            avg_reward = sum(trace.reward_signals) / len(trace.reward_signals)
            if avg_reward < 0.5:
                critiques.append(f"Low reward signal ({avg_reward:.2f}); solution quality needs improvement")
            elif avg_reward < 0.8:
                critiques.append(f"Moderate reward ({avg_reward:.2f}); room for refinement")
        
        return "; ".join(critiques) if critiques else "No major issues detected"
    
    def select(self, variables: List[EvolvableVariable], hypotheses: List[Hypothesis]) -> List[Modification]:
        """
        [SPECIFIED] §C.2.5:
        "Improve (ιtg). ιtg : Vevo → V'evo rewrites prompt variables via a 
        textual-gradient-descent step"
        
        TextGrad applies the textual gradient to update variables.
        """
        modifications = []
        
        for hypothesis in hypotheses:
            if hypothesis.category == "textual_gradient":
                for var_name in hypothesis.affected_variables:
                    var = next((v for v in variables if v.name == var_name), None)
                    if not var:
                        continue
                    
                    # Generate improved text based on critique
                    improved = self._apply_textual_gradient(var.value, hypothesis.description)
                    
                    modifications.append(Modification(
                        target_variable=var_name,
                        operation="replace",
                        content=improved,
                        reason=f"TextGrad update based on: {hypothesis.description[:50]}...",
                    ))
        
        return modifications
    
    def _apply_textual_gradient(self, current_text: str, gradient: str) -> str:
        """Apply textual gradient to improve text."""
        # [ASSUMPTION: Simple heuristic improvement based on gradient content]
        if "error" in gradient.lower():
            return f"# Addressing errors: {gradient[:100]}...\n{current_text}"
        elif "improve" in gradient.lower() or "refine" in gradient.lower():
            return f"# Enhanced version addressing: {gradient[:100]}...\n{current_text}"
        else:
            return f"# Refined: {gradient[:50]}...\n{current_text}"
    
    def evaluate(self, candidate_variables: List[EvolvableVariable], objective: Dict[str, Any]) -> EvaluationResult:
        """Same as base class."""
        return super().evaluate(candidate_variables, objective)


class ReinforcePlusPlusOptimizer(SEPLMathOptimizer):
    """
    [SPECIFIED] §4.2, §C.2.6: Reinforce++ Optimizer
    "Reinforce++ (Hu, 2025b) adopt a reinforcement-learning perspective, 
    treating the evolvable variables as a policy and the evaluation signal 
    as a reward."
    
    [SPECIFIED] §C.2.6, Algorithm 4: Reinforce++ Optimization Loop
    """
    
    def __init__(self, config: SEPLConfig):
        super().__init__(config)
        self.previous_solution: Optional[str] = None
        self.reference_solution: Optional[str] = None
    
    def reflect(self, trace: Trace, variables: List[EvolvableVariable]) -> List[Hypothesis]:
        """
        [SPECIFIED] §C.2.6:
        "Reflection (ρrpp). ρrpp : (Z, Vtrain, r(t), A(t), J(t), ρ(t)) → H 
        produces an edit oriented diagnosis that is explicitly conditioned on 
        the RL metrics and the execution trace."
        """
        # Extract current solution from trace
        current_solution = trace.outputs.get("solution", "")
        
        # Compute RL metrics
        reward = self._compute_reward(current_solution)
        advantage = self._compute_advantage(current_solution, reward)
        ratio = self._compute_ratio(current_solution)
        objective = self._compute_clipped_objective(ratio, advantage)
        
        # Generate hypothesis based on RL signals
        if objective > 0:
            description = f"Positive RL signal (obj={objective:.3f}); policy improving"
            severity = 0.4
        else:
            description = f"Negative RL signal (obj={objective:.3f}); policy needs adjustment"
            severity = 0.8
        
        return [Hypothesis(
            description=description,
            affected_variables=[v.name for v in variables if v.is_trainable()],
            severity=severity,
            category="rl_signal",
            metadata={"reward": reward, "advantage": advantage, "objective": objective, "ratio": ratio},
        )]
    
    def _compute_reward(self, solution: str) -> float:
        """Compute task reward comparing solution to ground truth."""
        # [ASSUMPTION: Simple length-based proxy reward]
        if not solution:
            return 0.0
        return min(1.0, len(solution) / 1000)
    
    def _compute_advantage(self, solution: str, reward: float) -> float:
        """Compute advantage with penalty to reference solution."""
        # [SPECIFIED] §C.2.6:
        # "A(t) ≜ r(t) - pen(t)" where pen(t) is penalty to reference
        penalty = 0.0
        if self.reference_solution:
            similarity = self._text_similarity(solution, self.reference_solution)
            penalty = self.config.rl_beta_penalty * abs(math.log(max(similarity, 1e-6)))
        
        return reward - penalty
    
    def _compute_ratio(self, solution: str) -> float:
        """Compute policy ratio surrogate using text similarity."""
        # [SPECIFIED] §C.2.6:
        # "ρ(t) ≜ η(y(t-1), y(t))" where η is text similarity
        if not self.previous_solution:
            return 1.0
        return self._text_similarity(solution, self.previous_solution)
    
    def _compute_clipped_objective(self, ratio: float, advantage: float) -> float:
        """Compute clipped Reinforce++ objective."""
        # [SPECIFIED] §C.2.6:
        # "J(t) ≜ min(ρ(t)A(t), ρ̄(t)A(t))"
        # "ρ̄(t) ≜ clip(ρ(t), 1-ε, 1+ε)"
        clipped_ratio = max(1 - self.config.rl_clip_epsilon, 
                           min(ratio, 1 + self.config.rl_clip_epsilon))
        
        unclipped = ratio * advantage
        clipped = clipped_ratio * advantage
        
        return min(unclipped, clipped)
    
    def _text_similarity(self, s1: str, s2: str) -> float:
        """Compute text similarity between two strings."""
        if not s1 or not s2:
            return 0.0
        # Simple Jaccard similarity
        set1 = set(s1.lower().split())
        set2 = set(s2.lower().split())
        if not set1 or not set2:
            return 0.0
        return len(set1 & set2) / len(set1 | set2)
    
    def select(self, variables: List[EvolvableVariable], hypotheses: List[Hypothesis]) -> List[Modification]:
        """
        [SPECIFIED] §C.2.6:
        "Improve (ιrpp). ιrpp : (V, H) → V'evo applies RL-informed edits"
        """
        modifications = []
        
        for hypothesis in hypotheses:
            if hypothesis.category == "rl_signal":
                metadata = hypothesis.metadata
                objective = metadata.get("objective", 0)
                
                for var in variables:
                    if not var.is_trainable():
                        continue
                    
                    # Generate modification based on RL signal
                    if objective > 0:
                        # Positive signal - reinforce current direction
                        mod_content = f"\n# RL-enhanced (obj={objective:.3f}): Continue current approach"
                        operation = "append"
                    else:
                        # Negative signal - explore new direction
                        mod_content = f"\n# RL-adjusted (obj={objective:.3f}): Exploring alternative approach"
                        operation = "append"
                    
                    modifications.append(Modification(
                        target_variable=var.name,
                        operation=operation,
                        content=mod_content,
                        reason=f"Reinforce++ update: objective={objective:.3f}",
                    ))
        
        return modifications
    
    def evaluate(self, candidate_variables: List[EvolvableVariable], objective: Dict[str, Any]) -> EvaluationResult:
        """Evaluate with RL metrics."""
        # Find solution variable
        solution_var = next((v for v in candidate_variables if v.name == "solution"), None)
        if not solution_var:
            return EvaluationResult(score=0.0, safety_passed=False)
        
        solution = str(solution_var.value) if solution_var.value else ""
        
        # Update previous solution for next iteration
        self.previous_solution = solution
        if not self.reference_solution:
            self.reference_solution = solution
        
        reward = self._compute_reward(solution)
        advantage = self._compute_advantage(solution, reward)
        ratio = self._compute_ratio(solution)
        objective_value = self._compute_clipped_objective(ratio, advantage)
        
        return EvaluationResult(
            score=reward,
            safety_passed=True,
            metrics={
                "reward": reward,
                "advantage": advantage,
                "ratio": ratio,
                "objective": objective_value,
            },
        )


class GRPOOptimizer(SEPLMathOptimizer):
    """
    [SPECIFIED] §4.2, §C.2.7: GRPO Optimizer
    "GRPO (Shao et al., 2024) adopt a reinforcement-learning perspective..."
    
    [SPECIFIED] §C.2.7, Algorithm 5: GRPO Optimization Loop
    """
    
    def __init__(self, config: SEPLConfig):
        super().__init__(config)
        self.previous_solution: Optional[str] = None
        self.candidate_solutions: List[str] = []
    
    def reflect(self, trace: Trace, variables: List[EvolvableVariable]) -> List[Hypothesis]:
        """
        [SPECIFIED] §C.2.7:
        "Reflection (ρgrpo). ρgrpo : ({Zi}^K, Vtrain, {ri, Ai, Ji, ρi}^K) → H 
        produces an edit oriented diagnosis that is explicitly conditioned on 
        the multiple candidate solutions and their RL metrics."
        """
        # In GRPO, we use multiple candidates - here we simulate with current + history
        candidates = self.candidate_solutions[-self.config.rl_num_candidates:]
        
        if len(candidates) < 2:
            return [Hypothesis(
                description="Insufficient candidates for GRPO comparison",
                affected_variables=[v.name for v in variables if v.is_trainable()],
                severity=0.5,
                category="grpo",
            )]
        
        # Compute rewards for all candidates
        rewards = [self._compute_reward(c) for c in candidates]
        mean_reward = sum(rewards) / len(rewards)
        std_reward = math.sqrt(sum((r - mean_reward)**2 for r in rewards) / len(rewards)) if len(rewards) > 1 else 1.0
        
        # Group-normalized advantages
        advantages = [(r - mean_reward) / (std_reward + 1e-6) for r in rewards]
        
        # Generate hypothesis based on group statistics
        best_idx = max(range(len(rewards)), key=lambda i: rewards[i])
        worst_idx = min(range(len(rewards)), key=lambda i: rewards[i])
        
        description = (
            f"GRPO analysis: Best candidate (reward={rewards[best_idx]:.3f}, adv={advantages[best_idx]:.3f}) "
            f"vs Worst (reward={rewards[worst_idx]:.3f}, adv={advantages[worst_idx]:.3f}). "
            f"Mean reward: {mean_reward:.3f}"
        )
        
        return [Hypothesis(
            description=description,
            affected_variables=[v.name for v in variables if v.is_trainable()],
            severity=0.7 if advantages[best_idx] > 0 else 0.5,
            category="grpo",
            metadata={
                "rewards": rewards,
                "advantages": advantages,
                "best_idx": best_idx,
                "mean_reward": mean_reward,
            },
        )]
    
    def _compute_reward(self, solution: str) -> float:
        """Compute task reward."""
        if not solution:
            return 0.0
        return min(1.0, len(solution) / 1000)
    
    def select(self, variables: List[EvolvableVariable], hypotheses: List[Hypothesis]) -> List[Modification]:
        """
        [SPECIFIED] §C.2.7:
        "Improve (ιgrpo). ιgrpo : (V, H) → V'evo applies RL-informed edits"
        """
        modifications = []
        
        for hypothesis in hypotheses:
            if hypothesis.category == "grpo":
                metadata = hypothesis.metadata
                if metadata:
                    best_idx = metadata.get("best_idx", 0)
                    mean_reward = metadata.get("mean_reward", 0)
                    
                    for var in variables:
                        if not var.is_trainable():
                            continue
                        
                        mod_content = (
                            f"\n# GRPO-optimized (group mean={mean_reward:.3f}, "
                            f"best_idx={best_idx}): Leveraging group-relative advantages"
                        )
                        
                        modifications.append(Modification(
                            target_variable=var.name,
                            operation="append",
                            content=mod_content,
                            reason=f"GRPO group optimization: mean_reward={mean_reward:.3f}",
                        ))
        
        return modifications
    
    def evaluate(self, candidate_variables: List[EvolvableVariable], objective: Dict[str, Any]) -> EvaluationResult:
        """
        [SPECIFIED] §C.2.7:
        "Reward (εgrpo). εgrpo : ({yi}^K, y*, y(t-1)) → ... computes RL signals 
        for all K candidates."
        """
        # Find solution variable
        solution_var = next((v for v in candidate_variables if v.name == "solution"), None)
        if not solution_var:
            return EvaluationResult(score=0.0, safety_passed=False)
        
        solution = str(solution_var.value) if solution_var.value else ""
        self.candidate_solutions.append(solution)
        
        # Keep only recent candidates
        if len(self.candidate_solutions) > self.config.rl_num_candidates:
            self.candidate_solutions = self.candidate_solutions[-self.config.rl_num_candidates:]
        
        # Compute reward
        reward = self._compute_reward(solution)
        
        # Update previous solution
        if not self.previous_solution:
            self.previous_solution = solution
        
        # Compute ratio
        if self.previous_solution:
            ratio = self._text_similarity(solution, self.previous_solution)
        else:
            ratio = 1.0
        
        self.previous_solution = solution
        
        return EvaluationResult(
            score=reward,
            safety_passed=True,
            metrics={"reward": reward, "ratio": ratio, "num_candidates": len(self.candidate_solutions)},
        )
    
    def _text_similarity(self, s1: str, s2: str) -> float:
        """Compute text similarity."""
        if not s1 or not s2:
            return 0.0
        set1 = set(s1.lower().split())
        set2 = set(s2.lower().split())
        if not set1 or not set2:
            return 0.0
        return len(set1 & set2) / len(set1 | set2)