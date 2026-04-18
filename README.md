# Autogenesis: Self-Evolving Agent Protocol

[![Paper](https://img.shields.io/badge/arXiv-2604.15034-blue)](https://arxiv.org/abs/2604.15034)

A complete, citation-anchored implementation of **"Autogenesis: A Self-Evolving Agent Protocol"** (Zhang, 2026).

## Paper Summary

Autogenesis introduces AGP (Autogenesis Protocol), a two-layer self-evolution protocol that decouples "what evolves" from "how evolution occurs" for LLM-based agent systems.

### Key Contributions

1. **Resource Substrate Protocol Layer (RSPL)** [§3.1]: Models prompts, agents, tools, environments, and memory as protocol-registered resources with explicit state, lifecycle, and versioned interfaces.

2. **Self-Evolution Protocol Layer (SEPL)** [§3.2]: Specifies a closed-loop operator interface (Reflect, Select, Improve, Evaluate, Commit) for proposing, assessing, and committing improvements with auditable lineage and rollback.

3. **AGS (Autogenesis System)** [§4]: A self-evolving multi-agent system that dynamically instantiates, retrieves, and refines protocol-registered resources during execution.

### Core Innovation

> "The core of self-evolution lies not in invocation, but in state mutation and management." [§1]

Unlike connectivity protocols (MCP, A2A) that focus on model-tool invocation and inter-agent communication, Autogenesis addresses:
- **Decoupling**: Resources abstracted from agent core logic [§1]
- **Safety & Auditability**: Strict version control and rollback mechanisms [§1]
- **Formalism**: Standardized operators governing the evolution process [§1]

## Implementation Structure

```
autogenesis-2604.15034/
├── src/
│   ├── __init__.py
│   ├── agent.py          # Core Autogenesis agent [§4.1]
│   ├── curriculum.py     # SEPL operator algebra [§3.2.2]
│   ├── environment.py    # RSPL environment management [§3.1]
│   ├── learning.py       # Self-learning mechanisms [§3.2]
│   ├── memory.py         # RSPL memory systems [§3.1.1]
│   └── utils.py          # Utilities
├── configs/
│   └── base.yaml         # Default configuration
├── tests/
│   └── test_agent.py     # Unit tests
├── notebooks/
│   └── walkthrough.ipynb # Tutorial notebook
├── README.md             # This file
├── requirements.txt      # Dependencies
└── setup.py             # Package setup
```

## Installation

```bash
pip install -e .
```

## Quick Start

```python
from autogenesis import AutogenesisAgent, RSPLRegistry, SEPLConfig

# Initialize RSPL registry
registry = RSPLRegistry()

# Register resources
registry.register_prompt("solver", "Solve the following problem step by step...")
registry.register_tool("calculator", calculator_function)

# Configure SEPL
config = SEPLConfig(
    max_iterations=3,
    optimizer="reflection"
)

# Create agent
agent = AutogenesisAgent(
    registry=registry,
    config=config
)

# Execute with self-evolution
result = agent.solve(task="What is the integral of x^2?")
```

## SEPL Operator Algebra [§3.2.2]

The Self-Evolution Protocol Layer defines five atomic operators:

| Operator | Symbol | Signature | Description |
|----------|--------|-----------|-------------|
| Reflect | ρ | Z × Vevo → ℘(H) | Maps execution traces to causal failure hypotheses |
| Select | σ | Vevo × ℘(H) → ℘(D) | Translates hypotheses to modification proposals |
| Improve | ι | Vevo × ℘(D) → V'evo | Applies updates via RSPL interfaces |
| Evaluate | ε | V'evo × G → S | Maps candidate state to evaluation space |
| Commit | κ | V'evo × S → Vevo | Conditional gating with safety invariants |

## RSPL Resource Entities [§3.1.1]

Five core entity types with explicit lifecycle:

```python
# Resource Entity Definition [§3.1, Eq. 1]
e_τ,i = (n_τ,i, d_τ,i, φ_τ,i, g_τ,i, m_τ,i)

# Where:
# - n_τ,i: unique resource name
# - d_τ,i: short description  
# - φ_τ,i: X_τ → Y_τ (input-to-output mapping)
# - g_τ,i ∈ {0, 1}: trainable marker
# - m_τ,i: auxiliary metadata
```

## Evolutionary Loop [§3.2.3, Algorithm 1]

```
1. Initialization:
   V^(0)_evo ← VariableLifting(A)
   Z^(0) ← Execute(A, V^(0)_evo)

2. For t = 0, 1, ..., T-1:
   
   // Phase 1: Diagnosis & Proposal
   H^(t) ← ρ(Z^(t), V^(t)_evo)      # Reflect
   D^(t) ← σ(V^(t)_evo, H^(t))      # Select
   
   // Phase 2: Mutation & Verification
   Ṽ^(t+1)_evo ← ι(V^(t)_evo, D^(t))  # Improve
   S^(t+1) ← ε(Ṽ^(t+1)_evo, G)      # Evaluate
   
   // Phase 3: Gating & Transition
   V^(t+1)_evo ← κ(Ṽ^(t+1)_evo, S^(t+1))  # Commit
   
   // Phase 4: Next Iteration
   Z^(t+1) ← Execute(A, V^(t+1)_evo)
```

## Supported Optimizers [§4.2]

1. **Reflection Optimizer** (default): Natural-language reflection on execution traces
2. **TextGrad** [§C.2.5]: Textual gradient descent on prompt variables
3. **Reinforce++** [§C.2.6]: RL-based optimization with clipped objective
4. **GRPO** [§C.2.7]: Group-relative policy optimization

## Benchmark Results

The paper reports results on:
- **GPQA-Diamond**: Graduate-level STEM QA [§5.1]
- **AIME24/25**: Mathematical reasoning [§5.1]
- **GAIA**: Real-world multi-step tasks [§5.2]
- **LeetCode**: Algorithmic coding [§5.3]

Key finding: "Weak models gain more; strong models gain less" [§5.1.2]

## Citation

```bibtex
@article{zhang2026autogenesis,
  title={Autogenesis: A Self-Evolving Agent Protocol},
  author={Zhang, Wentao},
  journal={arXiv preprint arXiv:2604.15034},
  year={2026}
}
```

## License

MIT License - See LICENSE file for details.

## Implementation Notes

### [SPECIFIED] vs [UNSPECIFIED]

- **[SPECIFIED]**: Concepts directly from the paper with explicit definitions
- **[UNSPECIFIED]**: Design choices made during implementation where the paper provides high-level guidance but not concrete details

### [ASSUMPTION] Tags

Implementation assumptions are documented with `[ASSUMPTION: reason]` tags in the code, following the paper2code methodology.
