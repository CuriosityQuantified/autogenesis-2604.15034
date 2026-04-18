"""
RSPL Registry Implementation
Resource Substrate Protocol Layer - Core Entities and Registration

[SPECIFIED] §3.1, Definition 3.1: Resource Entity
"A resource entity of type τ and its type-level collection can be represented as:
e_τ,i = (n_τ,i, d_τ,i, φ_τ,i, g_τ,i, m_τ,i)"

[SPECIFIED] §3.1, Definition 3.2: Resource Registration Record
"c_τ,i = (e_τ,i, v_τ,i, η_τ,i, θ_τ,i, F_τ,i)"

[SPECIFIED] §3.1, Definition 3.3: Protocol-registered resource
"r_τ = (C_τ, M_τ, A_τ)"

[SPECIFIED] §C.1.2, Table 7: Context Manager Operators
Lifecycle & Registration: init, build, register, unregister
Retrieval & Inspection: get, get_info, list, retrieve, get_state
Evolution & Versioning: update, copy, restore, get_variables, set_variables
Execution & Contract: run, save_contract, load_contract
Serialization: save_to_json, load_from_json
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Set, TypeVar, Generic, Union
from datetime import datetime
import hashlib


class EntityType(Enum):
    """
    [SPECIFIED] §3.1.1: Five RSPL entity types
    T = {PROMPT, AGENT, TOOL, ENV, MEM}
    """
    PROMPT = "prompt"
    AGENT = "agent"
    TOOL = "tool"
    ENV = "environment"
    MEM = "memory"


@dataclass
class ResourceEntity:
    """
    [SPECIFIED] §3.1, Definition 3.1, Equation 1:
    e_τ,i = (n_τ,i, d_τ,i, φ_τ,i, g_τ,i, m_τ,i)
    
    A resource entity of type τ representing the core evolvable substrate.
    
    Fields:
        name (n_τ,i): Unique resource name
        description (d_τ,i): Short description
        mapping (φ_τ,i): Input-to-output mapping (function or callable)
        trainable (g_τ,i): Binary marker indicating if resource is evolvable
        metadata (m_τ,i): Auxiliary metadata dictionary
    """
    name: str
    description: str
    mapping: Optional[Callable[..., Any]] = None
    trainable: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    entity_type: EntityType = field(default=EntityType.PROMPT)
    
    def __post_init__(self):
        """[ASSUMPTION: Ensure trainable is boolean for type safety]"""
        self.trainable = bool(self.trainable)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize entity to dictionary (excludes callable mapping)."""
        return {
            "name": self.name,
            "description": self.description,
            "trainable": self.trainable,
            "metadata": self.metadata,
            "entity_type": self.entity_type.value,
        }


@dataclass
class ResourceRegistrationRecord:
    """
    [SPECIFIED] §3.1, Definition 3.2, Equation 2:
    c_τ,i = (e_τ,i, v_τ,i, η_τ,i, θ_τ,i, F_τ,i)
    
    A resource registration record supporting serialization and instantiation.
    
    Fields:
        entity (e_τ,i): The resource entity tuple
        version (v_τ,i): Version string (e.g., semantic version)
        implementation (η_τ,i): Implementation descriptor (import path, source code)
        parameters (θ_τ,i): Instantiation parameters (constructor arguments)
        representations (F_τ,i): Exported representations for LLM interaction
    """
    entity: ResourceEntity
    version: str = "1.0.0"
    implementation: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    representations: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    lineage: List[str] = field(default_factory=list)  # Version history
    
    def __post_init__(self):
        """[ASSUMPTION: Auto-generate lineage from version if empty]"""
        if not self.lineage:
            self.lineage = [self.version]
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize registration record to dictionary."""
        return {
            "entity": self.entity.to_dict(),
            "version": self.version,
            "implementation": self.implementation,
            "parameters": self.parameters,
            "representations": self.representations,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "lineage": self.lineage,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ResourceRegistrationRecord:
        """Deserialize registration record from dictionary."""
        entity_data = data["entity"]
        entity = ResourceEntity(
            name=entity_data["name"],
            description=entity_data["description"],
            trainable=entity_data["trainable"],
            metadata=entity_data.get("metadata", {}),
            entity_type=EntityType(entity_data["entity_type"]),
        )
        
        return cls(
            entity=entity,
            version=data["version"],
            implementation=data.get("implementation", ""),
            parameters=data.get("parameters", {}),
            representations=data.get("representations", {}),
            lineage=data.get("lineage", [data["version"]]),
        )


class ContextManager:
    """
    [SPECIFIED] §3.1, Definition 3.3: Context Manager M_τ
    "maintains the collection C_τ, the version lineage for type τ, 
    and implements lifecycle and update operations"
    
    [SPECIFIED] §C.1.2, Table 7: Full operator set implementation
    """
    
    def __init__(self, entity_type: EntityType):
        self.entity_type = entity_type
        self._registry: Dict[str, ResourceRegistrationRecord] = {}
        self._version_history: Dict[str, List[str]] = {}
        self._active_instances: Dict[str, Any] = {}
    
    # ==================== Lifecycle & Registration ====================
    
    def init(self, auto_discover: bool = False) -> None:
        """
        [SPECIFIED] §C.1.2, Table 7: init operator
        "Auto discover resources and register the resource configuration to the registry"
        """
        if auto_discover:
            # [ASSUMPTION: Discovery would scan predefined paths/modules]
            pass
    
    def build(self, name: str, source_code: str, **kwargs) -> ResourceRegistrationRecord:
        """
        [SPECIFIED] §C.1.2, Table 7: build operator
        "Build a resource instance from code and configuration"
        """
        entity = ResourceEntity(
            name=name,
            description=kwargs.get("description", ""),
            entity_type=self.entity_type,
            trainable=kwargs.get("trainable", True),
            metadata=kwargs.get("metadata", {}),
        )
        
        record = ResourceRegistrationRecord(
            entity=entity,
            version="1.0.0",
            implementation=source_code,
            parameters=kwargs,
            representations=kwargs.get("representations", {}),
        )
        
        return record
    
    def register(self, record: ResourceRegistrationRecord) -> str:
        """
        [SPECIFIED] §C.1.2, Table 7: register operator
        "Register a new resource instance with a unique name and version"
        """
        name = record.entity.name
        
        if name in self._registry:
            # Auto-increment version if already exists
            existing = self._registry[name]
            base_version = existing.version.rsplit(".", 1)[0]
            patch = int(existing.version.rsplit(".", 1)[-1]) + 1
            record.version = f"{base_version}.{patch}"
            record.lineage = existing.lineage + [record.version]
        
        self._registry[name] = record
        self._version_history[name] = record.lineage
        
        return record.version
    
    def unregister(self, name: str) -> bool:
        """
        [SPECIFIED] §C.1.2, Table 7: unregister operator
        "Unregister a resource instance from the active registry and version history"
        """
        if name in self._registry:
            del self._registry[name]
            del self._version_history[name]
            self._active_instances.pop(name, None)
            return True
        return False
    
    # ==================== Retrieval & Inspection ====================
    
    def get(self, name: str) -> Optional[ResourceRegistrationRecord]:
        """
        [SPECIFIED] §C.1.2, Table 7: get operator
        "Retrieve a resource instance by name from the active registry"
        """
        return self._registry.get(name)
    
    def get_info(self, name: str) -> Optional[Dict[str, Any]]:
        """
        [SPECIFIED] §C.1.2, Table 7: get_info operator
        "Retrieve a resource configuration by name from the active registry"
        """
        record = self._registry.get(name)
        return record.to_dict() if record else None
    
    def list(self) -> List[str]:
        """
        [SPECIFIED] §C.1.2, Table 7: list operator
        "List all registered resource names"
        """
        return list(self._registry.keys())
    
    def retrieve(self, query: str, top_k: int = 5) -> List[str]:
        """
        [SPECIFIED] §C.1.2, Table 7: retrieve operator
        "Retrieve similar resources via semantic search when supported"
        
        [ASSUMPTION: Simple keyword-based matching; production would use embeddings]
        """
        results = []
        query_lower = query.lower()
        
        for name, record in self._registry.items():
            score = 0
            if query_lower in name.lower():
                score += 3
            if query_lower in record.entity.description.lower():
                score += 2
            if score > 0:
                results.append((name, score))
        
        results.sort(key=lambda x: x[1], reverse=True)
        return [name for name, _ in results[:top_k]]
    
    def get_state(self, name: str) -> Optional[Dict[str, Any]]:
        """
        [SPECIFIED] §C.1.2, Table 7: get_state operator
        "Get the current state of a resource instance when supported"
        """
        return self._active_instances.get(name)
    
    # ==================== Evolution & Versioning ====================
    
    def update(self, name: str, **changes) -> Optional[str]:
        """
        [SPECIFIED] §C.1.2, Table 7: update operator
        "Update a resource implementation and generate a new version"
        """
        if name not in self._registry:
            return None
        
        old_record = self._registry[name]
        
        # Create new version
        version_parts = old_record.version.split(".")
        if len(version_parts) >= 3:
            new_patch = int(version_parts[-1]) + 1
            new_version = ".".join(version_parts[:-1] + [str(new_patch)])
        else:
            new_version = old_record.version + ".1"
        
        # Create updated record
        new_entity = ResourceEntity(
            name=old_record.entity.name,
            description=changes.get("description", old_record.entity.description),
            entity_type=old_record.entity.entity_type,
            trainable=changes.get("trainable", old_record.entity.trainable),
            metadata={**old_record.entity.metadata, **changes.get("metadata", {})},
        )
        
        new_record = ResourceRegistrationRecord(
            entity=new_entity,
            version=new_version,
            implementation=changes.get("implementation", old_record.implementation),
            parameters={**old_record.parameters, **changes.get("parameters", {})},
            representations={**old_record.representations, **changes.get("representations", {})},
            lineage=old_record.lineage + [new_version],
        )
        
        self._registry[name] = new_record
        self._version_history[name] = new_record.lineage
        
        return new_version
    
    def copy(self, name: str, new_name: Optional[str] = None, new_version: Optional[str] = None) -> Optional[str]:
        """
        [SPECIFIED] §C.1.2, Table 7: copy operator
        "Duplicate a resource with an optional new name and version"
        """
        if name not in self._registry:
            return None
        
        old_record = self._registry[name]
        copy_name = new_name or f"{name}_copy_{uuid.uuid4().hex[:8]}"
        copy_version = new_version or "1.0.0"
        
        new_record = ResourceRegistrationRecord(
            entity=ResourceEntity(
                name=copy_name,
                description=old_record.entity.description,
                entity_type=old_record.entity.entity_type,
                trainable=old_record.entity.trainable,
                metadata=old_record.entity.metadata.copy(),
            ),
            version=copy_version,
            implementation=old_record.implementation,
            parameters=old_record.parameters.copy(),
            representations=old_record.representations.copy(),
            lineage=[copy_version],
        )
        
        self._registry[copy_name] = new_record
        self._version_history[copy_name] = new_record.lineage
        
        return copy_name
    
    def restore(self, name: str, version: str) -> bool:
        """
        [SPECIFIED] §C.1.2, Table 7: restore operator
        "Restore a specific historical version by name and version string"
        """
        # [ASSUMPTION: Full version history storage not implemented; would need persistent storage]
        return False
    
    def get_variables(self, name: str) -> Optional[Dict[str, Any]]:
        """
        [SPECIFIED] §C.1.2, Table 7: get_variables operator
        "Expose resource code/configuration as evolvable variables"
        """
        record = self._registry.get(name)
        if not record:
            return None
        
        return {
            "name": record.entity.name,
            "description": record.entity.description,
            "implementation": record.implementation,
            "parameters": record.parameters,
            "representations": record.representations,
            "trainable": record.entity.trainable,
        }
    
    def set_variables(self, name: str, variables: Dict[str, Any]) -> Optional[str]:
        """
        [SPECIFIED] §C.1.2, Table 7: set_variables operator
        "Update resource variables and generate a new version"
        """
        return self.update(name, **variables)
    
    # ==================== Execution & Contract ====================
    
    def run(self, name: str, **inputs) -> Any:
        """
        [SPECIFIED] §C.1.2, Table 7: run operator
        "Run a resource instance with structured input"
        """
        record = self._registry.get(name)
        if not record or not record.entity.mapping:
            return None
        
        try:
            result = record.entity.mapping(**inputs)
            self._active_instances[name] = {"last_result": result, "last_run": datetime.now().isoformat()}
            return result
        except Exception as e:
            self._active_instances[name] = {"error": str(e), "last_run": datetime.now().isoformat()}
            raise
    
    def save_contract(self, name: str, filepath: str) -> bool:
        """
        [SPECIFIED] §C.1.2, Table 7: save_contract operator
        "Save the contract of a resource instance to a file"
        
        [SPECIFIED] §3.1: "contract generation, producing a consolidated 
        capability and constraint specification for the managed entities"
        """
        record = self._registry.get(name)
        if not record:
            return False
        
        contract = {
            "name": record.entity.name,
            "type": record.entity.entity_type.value,
            "version": record.version,
            "description": record.entity.description,
            "capabilities": record.representations.get("capabilities", []),
            "parameters": record.representations.get("parameters", {}),
            "preconditions": record.representations.get("preconditions", []),
            "constraints": record.representations.get("constraints", []),
        }
        
        try:
            with open(filepath, "w") as f:
                json.dump(contract, f, indent=2)
            return True
        except Exception:
            return False
    
    def load_contract(self, name: str, filepath: str) -> bool:
        """
        [SPECIFIED] §C.1.2, Table 7: load_contract operator
        "Load the contract of a resource instance from a file"
        """
        try:
            with open(filepath, "r") as f:
                contract = json.load(f)
            
            if name in self._registry:
                record = self._registry[name]
                record.representations.update({
                    "capabilities": contract.get("capabilities", []),
                    "parameters": contract.get("parameters", {}),
                    "preconditions": contract.get("preconditions", []),
                    "constraints": contract.get("constraints", []),
                })
                return True
            return False
        except Exception:
            return False
    
    # ==================== Serialization ====================
    
    def save_to_json(self, filepath: str) -> bool:
        """
        [SPECIFIED] §C.1.2, Table 7: save_to_json operator
        "Serialize configurations and version history to a JSON file"
        """
        try:
            data = {
                "entity_type": self.entity_type.value,
                "registry": {name: record.to_dict() for name, record in self._registry.items()},
                "version_history": self._version_history,
            }
            with open(filepath, "w") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception:
            return False
    
    def load_from_json(self, filepath: str) -> bool:
        """
        [SPECIFIED] §C.1.2, Table 7: load_from_json operator
        "Deserialize configurations and version history from a JSON file"
        """
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            
            self._registry = {
                name: ResourceRegistrationRecord.from_dict(record_data)
                for name, record_data in data.get("registry", {}).items()
            }
            self._version_history = data.get("version_history", {})
            return True
        except Exception:
            return False


class RSPLRegistry:
    """
    [SPECIFIED] §3.1, Definition 3.3: Global Registry R = ∪_τ R_τ
    "RSPL binds each entity type τ to a dedicated context manager M_τ 
    and a server-exposed interface A_τ"
    
    [SPECIFIED] §3.1.2: "Context manager. The context manager implements 
    the management plane for each resource type."
    """
    
    def __init__(self):
        self._managers: Dict[EntityType, ContextManager] = {
            entity_type: ContextManager(entity_type)
            for entity_type in EntityType
        }
    
    def get_manager(self, entity_type: EntityType) -> ContextManager:
        """Get the context manager for a specific entity type."""
        return self._managers[entity_type]
    
    # Convenience methods for common operations
    
    def register_prompt(self, name: str, text: str, **kwargs) -> str:
        """Register a prompt resource."""
        manager = self._managers[EntityType.PROMPT]
        entity = ResourceEntity(
            name=name,
            description=kwargs.get("description", "System prompt"),
            entity_type=EntityType.PROMPT,
            trainable=kwargs.get("trainable", True),
            metadata={"text": text, **kwargs.get("metadata", {})},
        )
        record = ResourceRegistrationRecord(
            entity=entity,
            version=kwargs.get("version", "1.0.0"),
            implementation=text,
            representations={"text": text, "type": "prompt"},
        )
        return manager.register(record)
    
    def register_tool(self, name: str, func: Callable, **kwargs) -> str:
        """Register a tool resource."""
        manager = self._managers[EntityType.TOOL]
        entity = ResourceEntity(
            name=name,
            description=kwargs.get("description", f"Tool: {name}"),
            mapping=func,
            entity_type=EntityType.TOOL,
            trainable=kwargs.get("trainable", True),
            metadata=kwargs.get("metadata", {}),
        )
        record = ResourceRegistrationRecord(
            entity=entity,
            version=kwargs.get("version", "1.0.0"),
            implementation=kwargs.get("source", func.__code__.co_filename if hasattr(func, "__code__") else ""),
            representations={
                "schema": kwargs.get("schema", {}),
                "capabilities": kwargs.get("capabilities", []),
            },
        )
        return manager.register(record)
    
    def register_agent(self, name: str, policy: Callable, **kwargs) -> str:
        """Register an agent resource."""
        manager = self._managers[EntityType.AGENT]
        entity = ResourceEntity(
            name=name,
            description=kwargs.get("description", f"Agent: {name}"),
            mapping=policy,
            entity_type=EntityType.AGENT,
            trainable=kwargs.get("trainable", True),
            metadata=kwargs.get("metadata", {}),
        )
        record = ResourceRegistrationRecord(
            entity=entity,
            version=kwargs.get("version", "1.0.0"),
            representations=kwargs.get("representations", {}),
        )
        return manager.register(record)
    
    def get_prompt(self, name: str) -> Optional[str]:
        """Get prompt text by name."""
        manager = self._managers[EntityType.PROMPT]
        record = manager.get(name)
        return record.entity.metadata.get("text") if record else None
    
    def get_tool(self, name: str) -> Optional[Callable]:
        """Get tool function by name."""
        manager = self._managers[EntityType.TOOL]
        record = manager.get(name)
        return record.entity.mapping if record else None
    
    def list_resources(self, entity_type: Optional[EntityType] = None) -> List[str]:
        """List all registered resources, optionally filtered by type."""
        if entity_type:
            return self._managers[entity_type].list()
        
        all_resources = []
        for manager in self._managers.values():
            all_resources.extend(manager.list())
        return all_resources
    
    def save_all(self, filepath: str) -> bool:
        """Save entire registry to JSON."""
        try:
            data = {
                entity_type.value: {
                    "registry": {name: record.to_dict() for name, record in manager._registry.items()},
                    "version_history": manager._version_history,
                }
                for entity_type, manager in self._managers.items()
            }
            with open(filepath, "w") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception:
            return False
    
    def load_all(self, filepath: str) -> bool:
        """Load entire registry from JSON."""
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            
            for entity_type_value, type_data in data.items():
                entity_type = EntityType(entity_type_value)
                manager = self._managers[entity_type]
                manager._registry = {
                    name: ResourceRegistrationRecord.from_dict(record_data)
                    for name, record_data in type_data.get("registry", {}).items()
                }
                manager._version_history = type_data.get("version_history", {})
            return True
        except Exception:
            return False