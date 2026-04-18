"""
AGS Agent Implementation
Autogenesis System - Self-Evolving Multi-Agent System

[SPECIFIED] §4: AGS (Autogenesis System)
"Building on AGP, we instantiate the two-layer protocol into AGS, 
a self-evolving multi-agent system organized around an Agent Bus architecture."

[SPECIFIED] §4.1: AGS Architecture
"Rather than relying on a monolithic controller or a rigid pipeline, 
AGS uses a shared message bus as the central coordination backbone:
all agents communicate exclusively through standardized bus messages, 
enabling loose coupling, transparent observability, and concurrent sub-agent execution."

[SPECIFIED] §4.1: Three interleaved mechanisms:
1. "Orchestration via Plan Generation"
2. "Concurrent Sub-Agent Execution and Iterative Re-planning"
3. "Self-Evolution"
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from datetime import datetime
from enum import Enum

from .registry import RSPLRegistry, EntityType
from .environment import RSPLEnvironment, TaskEnvironment, ExecutionResult
from .memory import RSPLMemory, MemoryRecord, MemoryType, SharedMemory
from .curriculum import SEPLConfig, OptimizerType
from .learning import EvolutionaryLoop, VariableLifting, create_optimizer
from .utils import ModelManager, TracerModule


class AgentRole(Enum):
    """Roles in the AGS multi-agent system."""
    ORCHESTRATOR = "orchestrator"      # Planning and coordination
    RESEARCHER = "researcher"          # Deep research
    BROWSER = "browser"               # Browser use
    TOOL_GENERATOR = "tool_generator" # Tool creation
    ANALYZER = "analyzer"             # Deep analysis
    REPORTER = "reporter"             # Report generation
    PLANNER = "planner"               # Task planning


@dataclass
class AGSConfig:
    """Configuration for AGS."""
    # SEPL settings
    sepl_config: SEPLConfig = field(default_factory=SEPLConfig)
    
    # Agent settings
    max_reasoning_steps: int = 50
    enable_self_evolution: bool = True
    evolution_trigger: str = "on_failure"  # "on_failure", "always", "never"
    
    # Multi-agent settings
    enable_concurrent_execution: bool = True
    max_parallel_agents: int = 5
    
    # Model settings
    default_model: str = "gpt-4"
    
    def __post_init__(self):
        if isinstance(self.sepl_config, dict):
            self.sepl_config = SEPLConfig(**self.sepl_config)


@dataclass
class SubAgent:
    """A sub-agent in the AGS system."""
    agent_id: str
    role: AgentRole
    capabilities: List[str] = field(default_factory=list)
    prompt_resource: Optional[str] = None
    tool_resources: List[str] = field(default_factory=list)
    max_steps: int = 10


class AutogenesisAgent:
    """
    [SPECIFIED] §4: Autogenesis System (AGS)
    
    "Building on this protocol, we present AUTOGENESIS-AGENT, 
    a reasoning-and-acting tool-calling agent. Instead of relying 
    on hard-coded components, it dynamically instantiates, 
    retrieves, and refines resources via protocol interfaces during execution."
    
    [SPECIFIED] §4.1: "Self-Evolution. Interleaved with the bus coordination loop, 
    AGS triggers the SEPL evolutionary loop whenever observational traces signal 
    correctable failures or suboptimal performance."
    
    Key capabilities:
    - Plan generation and orchestration
    - Concurrent sub-agent execution
    - Self-evolution via SEPL
    - Resource management via RSPL
    """
    
    def __init__(
        self,
        registry: Optional[RSPLRegistry] = None,
        environment: Optional[RSPLEnvironment] = None,
        memory: Optional[RSPLMemory] = None,
        config: Optional[AGSConfig] = None,
        model_manager: Optional[ModelManager] = None,
    ):
        # RSPL Layer
        self.registry = registry or RSPLRegistry()
        self.environment = environment or TaskEnvironment()
        self.memory = memory or RSPLMemory()
        self.shared_memory = SharedMemory()
        
        # SEPL Layer
        self.config = config or AGSConfig()
        self.variable_lifting = VariableLifting(self.registry)
        
        # Infrastructure
        self.model_manager = model_manager or ModelManager()
        self.tracer = TracerModule()
        
        # Agent state
        self.agent_id = f"ags_{uuid.uuid4().hex[:8]}"
        self.sub_agents: Dict[str, SubAgent] = {}
        self.current_plan: Optional[Dict[str, Any]] = None
        self.evolution_loop: Optional[EvolutionaryLoop] = None
        
        # Initialize SEPL if enabled
        if self.config.enable_self_evolution:
            optimizer = create_optimizer(self.config.sepl_config)
            self.evolution_loop = EvolutionaryLoop(
                optimizer=optimizer,
                variable_lifting=self.variable_lifting,
                registry=self.registry,
                environment=self.environment,
            )
    
    # ==================== Resource Management ====================
    
    def register_prompt(self, name: str, text: str, **kwargs) -> str:
        """Register a prompt resource with RSPL."""
        return self.registry.register_prompt(name, text, **kwargs)
    
    def register_tool(self, name: str, func: Callable, **kwargs) -> str:
        """Register a tool resource with RSPL."""
        return self.registry.register_tool(name, func, **kwargs)
    
    def register_sub_agent(self, role: AgentRole, capabilities: List[str], **kwargs) -> str:
        """Register a sub-agent."""
        agent_id = f"{role.value}_{uuid.uuid4().hex[:8]}"
        sub_agent = SubAgent(
            agent_id=agent_id,
            role=role,
            capabilities=capabilities,
            max_steps=kwargs.get("max_steps", 10),
        )
        self.sub_agents[agent_id] = sub_agent
        
        # Register with environment if it's a TaskEnvironment
        if isinstance(self.environment, TaskEnvironment):
            self.environment.register_agent(agent_id, capabilities)
        
        return agent_id
    
    def get_resource(self, name: str, entity_type: Optional[EntityType] = None) -> Any:
        """Retrieve a resource from RSPL."""
        if entity_type == EntityType.PROMPT or entity_type is None:
            prompt = self.registry.get_prompt(name)
            if prompt:
                return prompt
        
        if entity_type == EntityType.TOOL or entity_type is None:
            tool = self.registry.get_tool(name)
            if tool:
                return tool
        
        return None
    
    # ==================== Plan Generation ====================
    
    def create_plan(self, objective: str, steps: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        [SPECIFIED] §4.1: "Orchestration via Plan Generation"
        "Upon receiving a task from the Agent Bus, the Orchestrator is responsible 
        solely for planning and coordination; it does not execute subtasks directly. 
        Concretely, the Orchestrator produces a structured plan.md artifact that 
        records the overall task decomposition"
        
        Creates a plan for achieving the objective.
        """
        if steps is None:
            # [ASSUMPTION: Simple auto-generated plan based on objective]
            steps = self._generate_plan_steps(objective)
        
        plan = {
            "objective": objective,
            "flowchart": steps,
            "created_at": datetime.now().isoformat(),
            "version": "1.0.0",
            "agent_id": self.agent_id,
        }
        
        self.current_plan = plan
        
        # Store in memory
        self.memory.store(MemoryRecord(
            id=f"plan_{uuid.uuid4().hex[:8]}",
            content=plan,
            memory_type=MemoryType.PROCEDURAL,
            agent_id=self.agent_id,
            tags=["plan", "orchestration"],
        ))
        
        # Create tasks in environment if TaskEnvironment
        if isinstance(self.environment, TaskEnvironment):
            self.environment.create_plan(objective, steps)
        
        return plan
    
    def _generate_plan_steps(self, objective: str) -> List[Dict[str, Any]]:
        """[ASSUMPTION: Generate plan steps based on objective analysis]"""
        # Simple heuristic: break down by keywords
        steps = []
        
        if "research" in objective.lower():
            steps.append({
                "description": "Conduct deep research on the topic",
                "agent": "researcher",
                "step": 1,
            })
        
        if "search" in objective.lower() or "web" in objective.lower():
            steps.append({
                "description": "Search for relevant information",
                "agent": "browser",
                "step": len(steps) + 1,
            })
        
        if "analyze" in objective.lower():
            steps.append({
                "description": "Analyze findings and extract insights",
                "agent": "analyzer",
                "step": len(steps) + 1,
            })
        
        if "report" in objective.lower() or "summarize" in objective.lower():
            steps.append({
                "description": "Generate final report",
                "agent": "reporter",
                "step": len(steps) + 1,
            })
        
        # Default step if no keywords matched
        if not steps:
            steps.append({
                "description": "Execute task",
                "agent": "planner",
                "step": 1,
            })
        
        return steps
    
    # ==================== Execution ====================
    
    def execute_plan(self, plan: Optional[Dict[str, Any]] = None) -> ExecutionResult:
        """
        [SPECIFIED] §4.1: "Concurrent Sub-Agent Execution and Iterative Re-planning"
        "Upon receiving a broadcast subtask, each sub-agent independently retrieves 
        the relevant prompt and tool resources from the RSPL registry via semantic 
        search, executes tool calls to interact with the environment"
        """
        plan = plan or self.current_plan
        if not plan:
            return ExecutionResult(
                success=False,
                error="No plan to execute",
            )
        
        self.tracer.start_trace(metadata={"plan": plan})
        
        try:
            results = []
            steps = plan.get("flowchart", [])
            
            for step in steps:
                # Get appropriate agent for step
                agent_role = step.get("agent", "planner")
                agent_id = self._get_agent_for_role(agent_role)
                
                # Execute step
                step_result = self._execute_step(step, agent_id)
                results.append(step_result)
                
                # Log to tracer
                self.tracer.log_event("step_completed", {
                    "step": step,
                    "result": step_result,
                })
                
                # Store in shared memory
                self.shared_memory.write(
                    f"step_{step.get('step', 0)}",
                    step_result,
                    agent_id=agent_id,
                )
            
            # Compile final result
            success = all(r.get("success", False) for r in results)
            
            result = ExecutionResult(
                success=success,
                output={"results": results, "plan": plan},
                trace=self.tracer._current_trace["events"] if self.tracer._current_trace else [],
            )
            
            self.tracer.end_trace(status="completed" if success else "failed", result=result)
            
            # Trigger self-evolution if needed
            if self.config.enable_self_evolution:
                self._maybe_trigger_evolution(result)
            
            return result
            
        except Exception as e:
            self.tracer.end_trace(status="error", result={"error": str(e)})
            return ExecutionResult(
                success=False,
                error=str(e),
                trace=self.tracer._current_trace["events"] if self.tracer._current_trace else [],
            )
    
    def _get_agent_for_role(self, role: str) -> Optional[str]:
        """Get agent ID for a given role."""
        for agent_id, agent in self.sub_agents.items():
            if agent.role.value == role:
                return agent_id
        
        # Create new agent if not exists
        try:
            role_enum = AgentRole(role)
            return self.register_sub_agent(role_enum, ["general"])
        except ValueError:
            return None
    
    def _execute_step(self, step: Dict[str, Any], agent_id: Optional[str]) -> Dict[str, Any]:
        """Execute a single plan step."""
        description = step.get("description", "")
        
        # Retrieve relevant resources
        prompt = self.registry.get_prompt(f"{step.get('agent', 'default')}_prompt")
        
        # [ASSUMPTION: Simulate execution]
        return {
            "success": True,
            "step": step,
            "agent_id": agent_id,
            "prompt_used": prompt is not None,
            "output": f"Executed: {description}",
        }
    
    # ==================== Self-Evolution ====================
    
    def _maybe_trigger_evolution(self, result: ExecutionResult) -> None:
        """
        [SPECIFIED] §4.1: "Self-Evolution. Interleaved with the bus coordination loop, 
        AGS triggers the SEPL evolutionary loop whenever observational traces signal 
        correctable failures or suboptimal performance."
        """
        if not self.evolution_loop:
            return
        
        should_evolve = False
        
        if self.config.evolution_trigger == "always":
            should_evolve = True
        elif self.config.evolution_trigger == "on_failure":
            should_evolve = not result.success
        elif self.config.evolution_trigger == "never":
            should_evolve = False
        
        if should_evolve:
            self.trigger_evolution(result)
    
    def trigger_evolution(self, result: ExecutionResult, objective: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        [SPECIFIED] §4.1:
        "Concretely, the agent (i) reflects on execution traces Z... 
        (ii) selects targeted modification proposals D over evolvable variables... 
        (iii) applies candidate updates to produce a provisional state... 
        (iv) evaluates the candidate against the objective G... 
        (v) commits accepted modifications as versioned transitions"
        """
        if not self.evolution_loop:
            return {"error": "Self-evolution not enabled"}
        
        # Define objective if not provided
        objective = objective or {
            "target": "improve_success_rate",
            "current_result": result.success,
        }
        
        # Define task function for evolution
        def task_fn():
            return result
        
        # Run evolution
        final_vars, history = self.evolution_loop.evolve(
            objective=objective,
            task_fn=task_fn,
        )
        
        return {
            "iterations": len(history),
            "improvements": sum(1 for h in history if h.accepted),
            "final_variables": len(final_vars),
        }
    
    # ==================== Main Interface ====================
    
    def solve(self, task: str, **kwargs) -> Dict[str, Any]:
        """
        Main entry point for solving a task.
        
        [SPECIFIED] §4: "AUTOGENESIS-AGENT, a reasoning-and-acting tool-calling agent"
        """
        # Create plan
        plan = self.create_plan(task)
        
        # Execute plan
        result = self.execute_plan(plan)
        
        return {
            "task": task,
            "plan": plan,
            "success": result.success,
            "output": result.output,
            "error": result.error,
        }
    
    def evolve_prompt(self, prompt_name: str, feedback: str) -> Dict[str, Any]:
        """Evolve a specific prompt based on feedback."""
        if not self.evolution_loop:
            return {"error": "Self-evolution not enabled"}
        
        # Get current prompt
        current_prompt = self.registry.get_prompt(prompt_name)
        if not current_prompt:
            return {"error": f"Prompt {prompt_name} not found"}
        
        # Create evolvable variable for prompt
        prompt_var = EvolvableVariable(
            name=f"prompt_{prompt_name}",
            value=current_prompt,
            trainable=True,
        )
        
        # Create trace with feedback
        from .curriculum import Trace
        trace = Trace()
        trace.add_step("feedback", {"feedback": feedback})
        
        # Reflect and improve
        hypotheses = self.evolution_loop.optimizer.reflect(trace, [prompt_var])
        modifications = self.evolution_loop.optimizer.select([prompt_var], hypotheses)
        
        # Apply modifications
        new_vars = self.evolution_loop.optimizer.improve([prompt_var], modifications)
        
        # Update registry
        if new_vars and new_vars[0].value != current_prompt:
            manager = self.registry.get_manager(EntityType.PROMPT)
            manager.set_variables(prompt_name, {"implementation": new_vars[0].value})
            return {
                "success": True,
                "prompt_name": prompt_name,
                "hypotheses": [h.to_text() for h in hypotheses],
                "new_version": manager.get(prompt_name).version if manager.get(prompt_name) else None,
            }
        
        return {"success": False, "reason": "No improvements made"}
    
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status."""
        return {
            "agent_id": self.agent_id,
            "registered_resources": len(self.registry.list_resources()),
            "sub_agents": len(self.sub_agents),
            "current_plan": self.current_plan is not None,
            "self_evolution_enabled": self.config.enable_self_evolution,
            "traces_captured": len(self.tracer._traces),
            "memory_records": len(self.memory._records),
        }


# Import for type hints
from .curriculum import EvolvableVariable  # noqa: F401