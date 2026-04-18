"""
RSPL Environment Implementation
Resource Substrate Protocol Layer - Task/Environment Management

[SPECIFIED] §3.1.1: Environment (ENV) is one of the five core RSPL entity types
"task/world dynamics (Environment)"

[SPECIFIED] §3.1, Definition 3.1: Resource Entity for Environment
"e_τ,i = (n_τ,i, d_τ,i, φ_τ,i, g_τ,i, m_τ,i)" where τ = ENV

[SPECIFIED] §4.1: AGS Architecture
"AGS uses a shared message bus as the central coordination backbone:
all agents communicate exclusively through standardized bus messages"
"prompts, tools (including native scripts, MCP tools, and agent skills), 
and memory are treated as first-class RSPL resources"
"Environment: task/world dynamics with explicit lifecycle"
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from datetime import datetime
from enum import Enum


class TaskStatus(Enum):
    """Status of a task in the environment."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    """
    [SPECIFIED] §4.1: Task representation in AGS
    "Upon receiving a task from the Agent Bus, the Orchestrator is responsible 
    solely for planning and coordination"
    """
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    parent_id: Optional[str] = None
    subtasks: List[str] = field(default_factory=list)
    assigned_agent: Optional[str] = None
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize task to dictionary."""
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status.value,
            "parent_id": self.parent_id,
            "subtasks": self.subtasks,
            "assigned_agent": self.assigned_agent,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class ExecutionResult:
    """
    [SPECIFIED] §3.2.2: Execution artifacts
    "y encapsulates execution artifacts, specifically final outputs and reasoning traces"
    """
    success: bool
    output: Any = None
    error: Optional[str] = None
    trace: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, float] = field(default_factory=dict)
    
    def to_trace(self) -> "Trace":
        """Convert to SEPL Trace format."""
        from .curriculum import Trace
        
        trace = Trace()
        trace.outputs = {"result": self.output}
        for step in self.trace:
            trace.add_step(step.get("type", "step"), step)
        if self.error:
            trace.errors.append(self.error)
        return trace


class RSPLEnvironment(ABC):
    """
    [SPECIFIED] §3.1.1: Environment as RSPL Resource
    "Environment (ENV): task/world dynamics"
    
    [SPECIFIED] §3.1: "Resources in RSPL are passive: they encapsulate 
    no optimization logic and cannot self-modify"
    
    Abstract base class for environments in the Autogenesis protocol.
    Environments define task dynamics, state transitions, and reward signals.
    """
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self._state: Dict[str, Any] = {}
        self._history: List[Dict[str, Any]] = []
    
    @abstractmethod
    def reset(self) -> Dict[str, Any]:
        """Reset environment to initial state."""
        pass
    
    @abstractmethod
    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        """
        Execute one step in the environment.
        
        Returns:
            observation: New state observation
            reward: Reward signal
            done: Whether episode is complete
            info: Additional information
        """
        pass
    
    def get_state(self) -> Dict[str, Any]:
        """Get current environment state."""
        return self._state.copy()
    
    def set_state(self, state: Dict[str, Any]) -> None:
        """Set environment state."""
        self._state = state.copy()
    
    def render(self) -> str:
        """Render environment state as string."""
        return json.dumps(self._state, indent=2)
    
    def to_resource_entity(self) -> Dict[str, Any]:
        """
        [SPECIFIED] §3.1, Definition 3.1: Convert to Resource Entity format
        """
        return {
            "name": self.name,
            "description": self.description,
            "entity_type": "environment",
            "trainable": False,  # Environment is typically not trainable
            "metadata": {
                "state_schema": list(self._state.keys()),
                "history_length": len(self._history),
            },
        }


class TaskEnvironment(RSPLEnvironment):
    """
    [SPECIFIED] §4.1: AGS Task Environment
    "AGS uses a shared message bus as the central coordination backbone"
    "Orchestration via Plan Generation...produces a structured plan.md artifact"
    
    A concrete environment for managing tasks in a multi-agent system.
    Implements the Agent Bus pattern for coordination.
    """
    
    def __init__(self, name: str = "task_env", description: str = "Task management environment"):
        super().__init__(name, description)
        self.tasks: Dict[str, Task] = {}
        self.agents: Dict[str, Dict[str, Any]] = {}
        self.message_bus: List[Dict[str, Any]] = []
        self.plan: Optional[Dict[str, Any]] = None
    
    def reset(self) -> Dict[str, Any]:
        """Reset environment."""
        self.tasks = {}
        self.message_bus = []
        self.plan = None
        self._state = {"tasks_pending": 0, "tasks_completed": 0, "agents_active": 0}
        return self._state
    
    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        """
        Execute action in task environment.
        
        Actions:
            - create_task: Create new task
            - assign_task: Assign task to agent
            - complete_task: Mark task as complete
            - broadcast: Send message to bus
        """
        action_type = action.get("type")
        reward = 0.0
        
        if action_type == "create_task":
            task = Task(
                id=action.get("task_id", f"task_{len(self.tasks)}"),
                description=action.get("description", ""),
                parent_id=action.get("parent_id"),
                inputs=action.get("inputs", {}),
            )
            self.tasks[task.id] = task
            reward = 0.1
            
        elif action_type == "assign_task":
            task_id = action.get("task_id")
            agent_id = action.get("agent_id")
            if task_id in self.tasks:
                self.tasks[task_id].assigned_agent = agent_id
                self.tasks[task_id].status = TaskStatus.IN_PROGRESS
                reward = 0.2
                
        elif action_type == "complete_task":
            task_id = action.get("task_id")
            if task_id in self.tasks:
                self.tasks[task_id].status = TaskStatus.COMPLETED
                self.tasks[task_id].outputs = action.get("outputs", {})
                self.tasks[task_id].completed_at = datetime.now()
                reward = 1.0
                
        elif action_type == "broadcast":
            message = {
                "timestamp": datetime.now().isoformat(),
                "sender": action.get("sender"),
                "recipient": action.get("recipient"),
                "content": action.get("content"),
                "type": action.get("msg_type", "general"),
            }
            self.message_bus.append(message)
            reward = 0.05
        
        # Update state
        pending = sum(1 for t in self.tasks.values() if t.status == TaskStatus.PENDING)
        completed = sum(1 for t in self.tasks.values() if t.status == TaskStatus.COMPLETED)
        
        self._state = {
            "tasks_pending": pending,
            "tasks_completed": completed,
            "tasks_total": len(self.tasks),
            "agents_active": len(self.agents),
            "bus_messages": len(self.message_bus),
        }
        
        done = pending == 0 and len(self.tasks) > 0
        info = {"last_action": action_type, "reward": reward}
        
        return self._state, reward, done, info
    
    def create_plan(self, objective: str, steps: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        [SPECIFIED] §4.1: "produces a structured plan.md artifact that records 
        the overall task decomposition"
        """
        self.plan = {
            "objective": objective,
            "flowchart": steps,
            "created_at": datetime.now().isoformat(),
            "version": "1.0.0",
        }
        
        # Create tasks from plan steps
        for i, step in enumerate(steps):
            task = Task(
                id=f"step_{i}",
                description=step.get("description", f"Step {i}"),
                assigned_agent=step.get("agent"),
            )
            self.tasks[task.id] = task
        
        return self.plan
    
    def get_task_status(self) -> Dict[str, Any]:
        """Get status of all tasks."""
        return {
            task_id: {
                "status": task.status.value,
                "assigned_agent": task.assigned_agent,
                "completed": task.status == TaskStatus.COMPLETED,
            }
            for task_id, task in self.tasks.items()
        }
    
    def register_agent(self, agent_id: str, capabilities: List[str]) -> None:
        """Register an agent with the environment."""
        self.agents[agent_id] = {
            "capabilities": capabilities,
            "registered_at": datetime.now().isoformat(),
        }
    
    def get_bus_messages(self, since: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get messages from the bus."""
        if since:
            return [m for m in self.message_bus if m["timestamp"] > since]
        return self.message_bus.copy()


class BenchmarkEnvironment(RSPLEnvironment):
    """
    [SPECIFIED] §5: Benchmark environments for evaluation
    - GPQA-Diamond: Graduate-level STEM QA
    - AIME: Mathematical reasoning
    - GAIA: Real-world multi-step tasks
    - LeetCode: Algorithmic coding
    """
    
    def __init__(self, name: str, benchmark_type: str, data: List[Dict[str, Any]]):
        super().__init__(name, f"Benchmark environment for {benchmark_type}")
        self.benchmark_type = benchmark_type
        self.data = data
        self.current_idx = 0
        self.results: List[Dict[str, Any]] = []
    
    def reset(self) -> Dict[str, Any]:
        """Reset to first problem."""
        self.current_idx = 0
        self.results = []
        self._state = {"current_problem": 0, "total_problems": len(self.data), "score": 0.0}
        return self._state
    
    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        """
        Execute solution attempt.
        
        Action:
            - submit: Submit answer to current problem
        """
        if action.get("type") == "submit":
            answer = action.get("answer", "")
            
            if self.current_idx < len(self.data):
                problem = self.data[self.current_idx]
                correct = self._check_answer(answer, problem.get("answer"))
                
                result = {
                    "problem_id": self.current_idx,
                    "correct": correct,
                    "submitted": answer,
                    "expected": problem.get("answer"),
                }
                self.results.append(result)
                
                reward = 1.0 if correct else 0.0
                self.current_idx += 1
            else:
                reward = 0.0
        else:
            reward = 0.0
        
        # Calculate score
        correct_count = sum(1 for r in self.results if r["correct"])
        score = correct_count / len(self.results) if self.results else 0.0
        
        self._state = {
            "current_problem": self.current_idx,
            "total_problems": len(self.data),
            "score": score,
            "completed": len(self.results),
        }
        
        done = self.current_idx >= len(self.data)
        info = {"accuracy": score}
        
        return self._state, reward, done, info
    
    def _check_answer(self, submitted: Any, expected: Any) -> bool:
        """Check if submitted answer matches expected."""
        # [ASSUMPTION: Exact match for most benchmarks]
        if isinstance(submitted, str) and isinstance(expected, str):
            return submitted.strip().lower() == expected.strip().lower()
        return submitted == expected
    
    def get_current_problem(self) -> Optional[Dict[str, Any]]:
        """Get current problem."""
        if self.current_idx < len(self.data):
            return self.data[self.current_idx]
        return None
    
    def get_results(self) -> Dict[str, Any]:
        """Get all results."""
        correct = sum(1 for r in self.results if r["correct"])
        total = len(self.results)
        return {
            "correct": correct,
            "total": total,
            "accuracy": correct / total if total > 0 else 0.0,
            "details": self.results,
        }