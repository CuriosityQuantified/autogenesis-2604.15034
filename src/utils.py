"""
RSPL Infrastructure Services
Resource Substrate Protocol Layer - Cross-cutting Services

[SPECIFIED] §3.1.2: Infrastructure Services
"RSPL further includes cross-cutting services that support reliable evolution, 
including reproducibility, safe deployment, and versioned recovery"

[SPECIFIED] §3.1.2:
- Model manager: "A unified model-API layer that standardizes calls across providers"
- Version manager: "Maintains version lineage for each resource, enabling rollback, branching, and diffing"
- Dynamic manager: "Handles serialization or deserialization of resource configurations"
- Tracer Module: "captures fine-grained execution traces for interpretability and debugging"
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from enum import Enum
import re


class ModelProvider(Enum):
    """Supported LLM providers."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    OPENROUTER = "openrouter"


@dataclass
class ModelConfig:
    """Configuration for a model."""
    provider: ModelProvider
    model_name: str
    temperature: float = 0.7
    max_tokens: int = 2048
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    fallback_models: List[str] = field(default_factory=list)
    cost_per_1k_tokens: float = 0.0


class ModelManager:
    """
    [SPECIFIED] §3.1.2: Model Manager
    "A unified model-API layer that standardizes calls across providers 
    (e.g., OpenAI, Anthropic, Google, and OpenRouter, etc.), while supporting 
    routing, fallback, and cost-aware selection to keep model access consistent 
    as components evolve."
    """
    
    def __init__(self):
        self._models: Dict[str, ModelConfig] = {}
        self._default_model: Optional[str] = None
        self._usage_stats: Dict[str, Dict[str, Any]] = {}
    
    def register_model(self, name: str, config: ModelConfig) -> None:
        """Register a model configuration."""
        self._models[name] = config
        if not self._default_model:
            self._default_model = name
        self._usage_stats[name] = {"calls": 0, "tokens": 0, "cost": 0.0}
    
    def set_default(self, name: str) -> bool:
        """Set the default model."""
        if name in self._models:
            self._default_model = name
            return True
        return False
    
    def call(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Call a model with the given prompt.
        
        [ASSUMPTION: Returns mock response if API not available]
        """
        model_name = model or self._default_model
        if not model_name or model_name not in self._models:
            raise ValueError(f"Model {model_name} not registered")
        
        config = self._models[model_name]
        
        # Update usage stats
        self._usage_stats[model_name]["calls"] += 1
        
        # [ASSUMPTION: In production, this would make actual API calls]
        # For now, return a mock response
        mock_response = f"[Mock response from {config.model_name}]"
        
        metadata = {
            "model": model_name,
            "provider": config.provider.value,
            "temperature": temperature or config.temperature,
            "max_tokens": max_tokens or config.max_tokens,
        }
        
        return mock_response, metadata
    
    def call_with_fallback(
        self,
        prompt: str,
        primary_model: str,
        fallback_chain: Optional[List[str]] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Call model with fallback chain.
        
        [SPECIFIED] §3.1.2: "supporting routing, fallback"
        """
        models_to_try = [primary_model] + (fallback_chain or [])
        
        for model_name in models_to_try:
            try:
                return self.call(prompt, model=model_name)
            except Exception as e:
                continue
        
        raise RuntimeError("All models in fallback chain failed")
    
    def get_usage_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get usage statistics for all models."""
        return self._usage_stats.copy()
    
    def estimate_cost(self, model: str, num_tokens: int) -> float:
        """Estimate cost for a given number of tokens."""
        if model not in self._models:
            return 0.0
        config = self._models[model]
        return (num_tokens / 1000) * config.cost_per_1k_tokens


class VersionManager:
    """
    [SPECIFIED] §3.1.2: Version Manager
    "Maintains version lineage for each resource, enabling rollback, branching, 
    and diffing. Versions are auto-incremented identifiers (e.g., semantic versions) 
    assigned on register or update, each referencing an immutable snapshot of the 
    configuration record and associated artifacts for auditability and reproducibility."
    """
    
    def __init__(self):
        self._versions: Dict[str, List[str]] = {}  # resource_name -> version list
        self._snapshots: Dict[str, Dict[str, Any]] = {}  # "name@version" -> snapshot
    
    def parse_version(self, version: str) -> Tuple[int, int, int]:
        """Parse semantic version string."""
        match = re.match(r'(\d+)\.(\d+)\.(\d+)', version)
        if match:
            return tuple(int(x) for x in match.groups())
        return (0, 0, 0)
    
    def increment_version(self, version: str, level: str = "patch") -> str:
        """Increment semantic version."""
        major, minor, patch = self.parse_version(version)
        
        if level == "major":
            return f"{major + 1}.0.0"
        elif level == "minor":
            return f"{major}.{minor + 1}.0"
        else:  # patch
            return f"{major}.{minor}.{patch + 1}"
    
    def register_version(self, resource_name: str, version: str, snapshot: Dict[str, Any]) -> None:
        """Register a new version with its snapshot."""
        if resource_name not in self._versions:
            self._versions[resource_name] = []
        
        self._versions[resource_name].append(version)
        key = f"{resource_name}@{version}"
        self._snapshots[key] = {
            "snapshot": snapshot,
            "timestamp": datetime.now().isoformat(),
            "version": version,
        }
    
    def get_version_lineage(self, resource_name: str) -> List[str]:
        """Get version lineage for a resource."""
        return self._versions.get(resource_name, []).copy()
    
    def get_snapshot(self, resource_name: str, version: str) -> Optional[Dict[str, Any]]:
        """Get snapshot for a specific version."""
        key = f"{resource_name}@{version}"
        data = self._snapshots.get(key)
        return data["snapshot"] if data else None
    
    def rollback(self, resource_name: str, target_version: str) -> Optional[Dict[str, Any]]:
        """
        Rollback to a specific version.
        
        [SPECIFIED] §3.1.2: "enabling rollback"
        """
        return self.get_snapshot(resource_name, target_version)
    
    def diff(self, resource_name: str, version1: str, version2: str) -> Dict[str, Any]:
        """
        Compute diff between two versions.
        
        [SPECIFIED] §3.1.2: "diffing"
        """
        snap1 = self.get_snapshot(resource_name, version1)
        snap2 = self.get_snapshot(resource_name, version2)
        
        if not snap1 or not snap2:
            return {"error": "One or both versions not found"}
        
        # [ASSUMPTION: Simple key-level diff]
        diff = {
            "added": {},
            "removed": {},
            "modified": {},
        }
        
        all_keys = set(snap1.keys()) | set(snap2.keys())
        for key in all_keys:
            if key in snap1 and key not in snap2:
                diff["removed"][key] = snap1[key]
            elif key not in snap1 and key in snap2:
                diff["added"][key] = snap2[key]
            elif snap1.get(key) != snap2.get(key):
                diff["modified"][key] = {"from": snap1[key], "to": snap2[key]}
        
        return diff
    
    def branch(self, resource_name: str, from_version: str, new_name: str) -> Optional[str]:
        """
        Create a branch from a version.
        
        [SPECIFIED] §3.1.2: "branching"
        """
        snapshot = self.get_snapshot(resource_name, from_version)
        if not snapshot:
            return None
        
        new_version = "1.0.0"
        self.register_version(new_name, new_version, snapshot)
        return new_version
    
    def get_latest_version(self, resource_name: str) -> Optional[str]:
        """Get the latest version for a resource."""
        versions = self._versions.get(resource_name, [])
        return versions[-1] if versions else None


class DynamicManager:
    """
    [SPECIFIED] §3.1.2: Dynamic Manager
    "Handles serialization or deserialization of resource configurations 
    for persistence and transfer, enabling safe hot-swapping of resources 
    at runtime without restarting the agent system."
    """
    
    def __init__(self, storage_dir: Optional[str] = None):
        self.storage_dir = storage_dir or ".autogenesis/storage"
        os.makedirs(self.storage_dir, exist_ok=True)
    
    def serialize(self, resource_name: str, config: Dict[str, Any]) -> str:
        """Serialize resource configuration to JSON."""
        filepath = os.path.join(self.storage_dir, f"{resource_name}.json")
        with open(filepath, "w") as f:
            json.dump(config, f, indent=2)
        return filepath
    
    def deserialize(self, resource_name: str) -> Optional[Dict[str, Any]]:
        """Deserialize resource configuration from JSON."""
        filepath = os.path.join(self.storage_dir, f"{resource_name}.json")
        if not os.path.exists(filepath):
            return None
        
        with open(filepath, "r") as f:
            return json.load(f)
    
    def hot_swap(self, resource_name: str, new_config: Dict[str, Any]) -> bool:
        """
        Hot-swap resource at runtime.
        
        [SPECIFIED] §3.1.2: "safe hot-swapping of resources at runtime 
        without restarting the agent system"
        """
        try:
            # Validate new config
            if not self._validate_config(new_config):
                return False
            
            # Serialize new config
            self.serialize(resource_name, new_config)
            
            return True
        except Exception:
            return False
    
    def _validate_config(self, config: Dict[str, Any]) -> bool:
        """Validate resource configuration."""
        # [ASSUMPTION: Basic validation]
        required_fields = ["name", "type"]
        return all(field in config for field in required_fields)
    
    def export(self, resource_names: List[str], export_path: str) -> bool:
        """Export multiple resources to a single file."""
        try:
            export_data = {}
            for name in resource_names:
                config = self.deserialize(name)
                if config:
                    export_data[name] = config
            
            with open(export_path, "w") as f:
                json.dump(export_data, f, indent=2)
            return True
        except Exception:
            return False
    
    def import_(self, import_path: str) -> List[str]:
        """Import resources from a file."""
        try:
            with open(import_path, "r") as f:
                import_data = json.load(f)
            
            imported = []
            for name, config in import_data.items():
                self.serialize(name, config)
                imported.append(name)
            
            return imported
        except Exception:
            return []


class TracerModule:
    """
    [SPECIFIED] §3.1.2: Tracer Module
    "A module that captures fine-grained execution traces (inputs, outputs, 
    intermediate decisions, tool interactions, etc.) for interpretability 
    and debugging, and as training signals for dataset synthesis and 
    retrospective improvement."
    """
    
    def __init__(self, max_traces: int = 1000):
        self.max_traces = max_traces
        self._traces: List[Dict[str, Any]] = []
        self._current_trace: Optional[Dict[str, Any]] = None
    
    def start_trace(self, trace_id: Optional[str] = None, metadata: Optional[Dict] = None) -> str:
        """Start a new execution trace."""
        trace_id = trace_id or f"trace_{datetime.now().strftime('%Y%m%d%H%M%S')}_{len(self._traces)}"
        
        self._current_trace = {
            "id": trace_id,
            "start_time": datetime.now().isoformat(),
            "events": [],
            "metadata": metadata or {},
        }
        
        return trace_id
    
    def log_event(
        self,
        event_type: str,
        data: Dict[str, Any],
        agent_id: Optional[str] = None,
    ) -> None:
        """Log an event in the current trace."""
        if self._current_trace is None:
            return
        
        event = {
            "timestamp": datetime.now().isoformat(),
            "type": event_type,
            "data": data,
            "agent_id": agent_id,
        }
        
        self._current_trace["events"].append(event)
    
    def log_input(self, inputs: Dict[str, Any]) -> None:
        """Log inputs to the system."""
        self.log_event("input", inputs)
    
    def log_output(self, outputs: Dict[str, Any]) -> None:
        """Log outputs from the system."""
        self.log_event("output", outputs)
    
    def log_decision(self, decision: str, context: Dict[str, Any]) -> None:
        """Log an intermediate decision."""
        self.log_event("decision", {"decision": decision, "context": context})
    
    def log_tool_call(self, tool_name: str, inputs: Any, outputs: Any, error: Optional[str] = None) -> None:
        """Log a tool interaction."""
        self.log_event("tool_call", {
            "tool": tool_name,
            "inputs": inputs,
            "outputs": outputs,
            "error": error,
            "success": error is None,
        })
    
    def end_trace(self, status: str = "completed", result: Optional[Any] = None) -> Dict[str, Any]:
        """End the current trace and store it."""
        if self._current_trace is None:
            return {}
        
        self._current_trace["end_time"] = datetime.now().isoformat()
        self._current_trace["status"] = status
        self._current_trace["result"] = result
        
        # Store trace
        self._traces.append(self._current_trace)
        
        # Enforce size limit
        if len(self._traces) > self.max_traces:
            self._traces = self._traces[-self.max_traces:]
        
        trace = self._current_trace
        self._current_trace = None
        
        return trace
    
    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific trace by ID."""
        for trace in self._traces:
            if trace["id"] == trace_id:
                return trace
        return None
    
    def get_recent_traces(self, n: int = 10) -> List[Dict[str, Any]]:
        """Get the n most recent traces."""
        return self._traces[-n:]
    
    def get_traces_by_type(self, event_type: str) -> List[Dict[str, Any]]:
        """Get all traces containing a specific event type."""
        matching = []
        for trace in self._traces:
            if any(e["type"] == event_type for e in trace["events"]):
                matching.append(trace)
        return matching
    
    def export_traces(self, filepath: str) -> bool:
        """Export all traces to file."""
        try:
            with open(filepath, "w") as f:
                json.dump(self._traces, f, indent=2)
            return True
        except Exception:
            return False
    
    def clear(self) -> None:
        """Clear all traces."""
        self._traces.clear()
        self._current_trace = None
    
    def get_stats(self) -> Dict[str, Any]:
        """Get trace statistics."""
        if not self._traces:
            return {"total_traces": 0}
        
        event_counts = {}
        for trace in self._traces:
            for event in trace["events"]:
                event_type = event["type"]
                event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        return {
            "total_traces": len(self._traces),
            "event_counts": event_counts,
            "avg_events_per_trace": sum(len(t["events"]) for t in self._traces) / len(self._traces),
        }