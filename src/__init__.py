"""
Autogenesis: Self-Evolving Agent Protocol
Implementation of arXiv:2604.15034

This package provides a complete implementation of the Autogenesis Protocol (AGP),
a two-layer self-evolution protocol for LLM-based agent systems.

[SPECIFIED] Core architecture from §3:
- Layer 1: Resource Substrate Protocol Layer (RSPL)
- Layer 2: Self-Evolution Protocol Layer (SEPL)

[SPECIFIED] Five RSPL entity types from §3.1.1, Definition 3.1:
- PROMPT: Instructions and system messages
- AGENT: Decision policies
- TOOL: Actuation interfaces (native scripts, MCP tools, agent skills)
- ENV: Task/world dynamics
- MEM: Persistent state

[SPECIFIED] Five SEPL operators from §3.2.2:
- Reflect (ρ): Z × Vevo → ℘(H)
- Select (σ): Vevo × ℘(H) → ℘(D)
- Improve (ι): Vevo × ℘(D) → V'evo
- Evaluate (ε): V'evo × G → S
- Commit (κ): V'evo × S → Vevo
"""

__version__ = "0.1.0"
__paper__ = "arXiv:2604.15034"
__title__ = "Autogenesis: A Self-Evolving Agent Protocol"

from .agent import AutogenesisAgent, AGSConfig
from .curriculum import (
    SEPROMathOptimizer,
    TextGradOptimizer,
    ReinforcePlusPlusOptimizer,
    GRPOOptimizer,
    SEPLConfig,
)
from .environment import RSPLEnvironment, TaskEnvironment
from .learning import EvolutionaryLoop, VariableLifting
from .memory import RSPLMemory, MemoryRecord
from .registry import RSPLRegistry, ResourceEntity, ResourceRegistrationRecord
from .utils import ModelManager, VersionManager, TracerModule

__all__ = [
    # Core Agent
    "AutogenesisAgent",
    "AGSConfig",
    # SEPL Optimizers
    "SEPLMathOptimizer",
    "TextGradOptimizer",
    "ReinforcePlusPlusOptimizer",
    "GRPOOptimizer",
    "SEPLConfig",
    # RSPL Components
    "RSPLEnvironment",
    "TaskEnvironment",
    "RSPLMemory",
    "MemoryRecord",
    "RSPLRegistry",
    "ResourceEntity",
    "ResourceRegistrationRecord",
    # Learning
    "EvolutionaryLoop",
    "VariableLifting",
    # Utilities
    "ModelManager",
    "VersionManager",
    "TracerModule",
]