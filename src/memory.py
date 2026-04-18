"""
RSPL Memory Implementation
Resource Substrate Protocol Layer - Experience/Memory Systems

[SPECIFIED] §3.1.1: Memory (MEM) is one of the five core RSPL entity types
"persistent state (Memory)"

[SPECIFIED] §3.1, Definition 3.1: Resource Entity for Memory
"e_τ,i = (n_τ,i, d_τ,i, φ_τ,i, g_τ,i, m_τ,i)" where τ = MEM

[SPECIFIED] §3.1: "Resources in RSPL are passive: they encapsulate 
no optimization logic and cannot self-modify"

[SPECIFIED] §4.1: "writes intermediate results and reasoning traces to 
shared memory as persistent, queryable state"
"By treating prompts, tools, and environments as first-class RSPL resources 
with explicit lifecycle management, AGS preserves session-critical state 
across agent boundaries, reducing contextual forgetting"
"""

from __future__ import annotations

import json
import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union
from enum import Enum


class MemoryType(Enum):
    """Types of memory records."""
    EPISODIC = "episodic"      # Specific experiences/events
    SEMANTIC = "semantic"      # Facts and knowledge
    PROCEDURAL = "procedural"  # Skills and procedures
    WORKING = "working"        # Temporary working memory


@dataclass
class MemoryRecord:
    """
    [SPECIFIED] §3.1: Memory as RSPL Resource
    A single memory record with metadata for retrieval and versioning.
    """
    id: str
    content: Any
    memory_type: MemoryType = MemoryType.EPISODIC
    agent_id: Optional[str] = None
    task_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    importance: float = 0.5  # 0-1 scale for retention priority
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None  # For semantic retrieval
    
    def __post_init__(self):
        if isinstance(self.memory_type, str):
            self.memory_type = MemoryType(self.memory_type)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize memory record to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type.value,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "timestamp": self.timestamp.isoformat(),
            "importance": self.importance,
            "tags": self.tags,
            "metadata": self.metadata,
            "embedding": self.embedding,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MemoryRecord:
        """Deserialize memory record from dictionary."""
        return cls(
            id=data["id"],
            content=data["content"],
            memory_type=MemoryType(data["memory_type"]),
            agent_id=data.get("agent_id"),
            task_id=data.get("task_id"),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            importance=data.get("importance", 0.5),
            tags=data.get("tags", []),
            metadata=data.get("metadata", {}),
            embedding=data.get("embedding"),
        )
    
    def get_hash(self) -> str:
        """Get hash of memory content for deduplication."""
        content_str = json.dumps(self.content, sort_keys=True)
        return hashlib.sha256(content_str.encode()).hexdigest()[:16]


class RSPLMemory:
    """
    [SPECIFIED] §3.1.1, §4.1: Memory as RSPL Resource
    "Memory (MEM): persistent state with explicit lifecycle"
    
    [SPECIFIED] §3.1: "Context manager. The context manager implements 
    the management plane for each resource type."
    
    Implements memory management with:
    - Storage and retrieval
    - Semantic search (when embeddings available)
    - Importance-based retention
    - Version lineage
    """
    
    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self._records: Dict[str, MemoryRecord] = {}
        self._index_by_agent: Dict[str, List[str]] = {}
        self._index_by_task: Dict[str, List[str]] = {}
        self._index_by_tag: Dict[str, List[str]] = {}
    
    def store(self, record: MemoryRecord) -> str:
        """
        Store a memory record.
        
        [SPECIFIED] §C.1.2, Table 7: register operator equivalent for memory
        """
        # Generate ID if not provided
        if not record.id:
            record.id = f"mem_{datetime.now().strftime('%Y%m%d%H%M%S')}_{len(self._records)}"
        
        # Check for duplicates
        content_hash = record.get_hash()
        for existing in self._records.values():
            if existing.get_hash() == content_hash:
                # Update importance of existing record
                existing.importance = max(existing.importance, record.importance)
                return existing.id
        
        # Store record
        self._records[record.id] = record
        
        # Update indexes
        if record.agent_id:
            if record.agent_id not in self._index_by_agent:
                self._index_by_agent[record.agent_id] = []
            self._index_by_agent[record.agent_id].append(record.id)
        
        if record.task_id:
            if record.task_id not in self._index_by_task:
                self._index_by_task[record.task_id] = []
            self._index_by_task[record.task_id].append(record.id)
        
        for tag in record.tags:
            if tag not in self._index_by_tag:
                self._index_by_tag[tag] = []
            self._index_by_tag[tag].append(record.id)
        
        # Manage size
        self._enforce_size_limit()
        
        return record.id
    
    def retrieve(self, record_id: str) -> Optional[MemoryRecord]:
        """
        Retrieve a memory record by ID.
        
        [SPECIFIED] §C.1.2, Table 7: get operator
        """
        return self._records.get(record_id)
    
    def retrieve_by_agent(self, agent_id: str, limit: int = 10) -> List[MemoryRecord]:
        """Retrieve memories by agent ID."""
        record_ids = self._index_by_agent.get(agent_id, [])
        records = [self._records[rid] for rid in record_ids if rid in self._records]
        return sorted(records, key=lambda r: r.timestamp, reverse=True)[:limit]
    
    def retrieve_by_task(self, task_id: str) -> List[MemoryRecord]:
        """Retrieve memories by task ID."""
        record_ids = self._index_by_task.get(task_id, [])
        return [self._records[rid] for rid in record_ids if rid in self._records]
    
    def retrieve_by_tag(self, tag: str, limit: int = 10) -> List[MemoryRecord]:
        """Retrieve memories by tag."""
        record_ids = self._index_by_tag.get(tag, [])
        records = [self._records[rid] for rid in record_ids if rid in self._records]
        return sorted(records, key=lambda r: r.importance, reverse=True)[:limit]
    
    def search(self, query: str, limit: int = 10) -> List[Tuple[MemoryRecord, float]]:
        """
        [SPECIFIED] §C.1.2, Table 7: retrieve operator
        "Retrieve similar resources via semantic search when supported"
        
        Search memories by query string.
        [ASSUMPTION: Simple keyword matching; production would use embeddings]
        """
        query_lower = query.lower()
        results = []
        
        for record in self._records.values():
            score = 0.0
            
            # Check content
            content_str = json.dumps(record.content).lower()
            if query_lower in content_str:
                score += 2.0
            
            # Check tags
            for tag in record.tags:
                if query_lower in tag.lower():
                    score += 1.5
            
            # Check metadata
            for key, value in record.metadata.items():
                value_str = str(value).lower()
                if query_lower in value_str:
                    score += 1.0
            
            if score > 0:
                results.append((record, score))
        
        # Sort by score
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]
    
    def semantic_search(self, embedding: List[float], limit: int = 10) -> List[Tuple[MemoryRecord, float]]:
        """
        Search memories by embedding similarity.
        [ASSUMPTION: Requires embeddings to be pre-computed]
        """
        results = []
        
        for record in self._records.values():
            if record.embedding:
                similarity = self._cosine_similarity(embedding, record.embedding)
                results.append((record, similarity))
        
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if len(a) != len(b):
            return 0.0
        
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        
        if norm_a == 0 or norm_b == 0:
            return 0.0
        
        return dot_product / (norm_a * norm_b)
    
    def update(self, record_id: str, **changes) -> bool:
        """
        Update a memory record.
        
        [SPECIFIED] §C.1.2, Table 7: update operator
        """
        if record_id not in self._records:
            return False
        
        record = self._records[record_id]
        
        if "content" in changes:
            record.content = changes["content"]
        if "importance" in changes:
            record.importance = changes["importance"]
        if "tags" in changes:
            record.tags = changes["tags"]
        if "metadata" in changes:
            record.metadata.update(changes["metadata"])
        
        record.timestamp = datetime.now()
        return True
    
    def delete(self, record_id: str) -> bool:
        """
        Delete a memory record.
        
        [SPECIFIED] §C.1.2, Table 7: unregister operator
        """
        if record_id not in self._records:
            return False
        
        record = self._records[record_id]
        
        # Remove from indexes
        if record.agent_id and record.agent_id in self._index_by_agent:
            self._index_by_agent[record.agent_id].remove(record_id)
        
        if record.task_id and record.task_id in self._index_by_task:
            self._index_by_task[record.task_id].remove(record_id)
        
        for tag in record.tags:
            if tag in self._index_by_tag and record_id in self._index_by_tag[tag]:
                self._index_by_tag[tag].remove(record_id)
        
        # Remove record
        del self._records[record_id]
        return True
    
    def list_all(self, limit: int = 100) -> List[MemoryRecord]:
        """List all memory records."""
        records = list(self._records.values())
        return sorted(records, key=lambda r: r.timestamp, reverse=True)[:limit]
    
    def clear(self) -> None:
        """Clear all memories."""
        self._records.clear()
        self._index_by_agent.clear()
        self._index_by_task.clear()
        self._index_by_tag.clear()
    
    def _enforce_size_limit(self) -> None:
        """Enforce maximum memory size by removing least important records."""
        if len(self._records) <= self.max_size:
            return
        
        # Sort by importance (ascending) and timestamp (oldest first)
        sorted_records = sorted(
            self._records.values(),
            key=lambda r: (r.importance, r.timestamp)
        )
        
        # Remove oldest, least important records
        to_remove = len(self._records) - self.max_size
        for record in sorted_records[:to_remove]:
            self.delete(record.id)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        return {
            "total_records": len(self._records),
            "by_type": {
                mem_type.value: sum(1 for r in self._records.values() if r.memory_type == mem_type)
                for mem_type in MemoryType
            },
            "by_agent": len(self._index_by_agent),
            "by_task": len(self._index_by_task),
            "by_tag": len(self._index_by_tag),
        }
    
    def save_to_file(self, filepath: str) -> bool:
        """Save all memories to file."""
        try:
            data = {
                "records": {rid: record.to_dict() for rid, record in self._records.items()},
                "stats": self.get_stats(),
            }
            with open(filepath, "w") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception:
            return False
    
    def load_from_file(self, filepath: str) -> bool:
        """Load memories from file."""
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            
            self._records = {
                rid: MemoryRecord.from_dict(record_data)
                for rid, record_data in data.get("records", {}).items()
            }
            
            # Rebuild indexes
            self._index_by_agent.clear()
            self._index_by_task.clear()
            self._index_by_tag.clear()
            
            for record in self._records.values():
                if record.agent_id:
                    if record.agent_id not in self._index_by_agent:
                        self._index_by_agent[record.agent_id] = []
                    self._index_by_agent[record.agent_id].append(record.id)
                
                if record.task_id:
                    if record.task_id not in self._index_by_task:
                        self._index_by_task[record.task_id] = []
                    self._index_by_task[record.task_id].append(record.id)
                
                for tag in record.tags:
                    if tag not in self._index_by_tag:
                        self._index_by_tag[tag] = []
                    self._index_by_tag[tag].append(record.id)
            
            return True
        except Exception:
            return False


class SharedMemory:
    """
    [SPECIFIED] §4.1: "writes intermediate results and reasoning traces to 
    shared memory as persistent, queryable state"
    
    Shared memory space for multi-agent coordination.
    """
    
    def __init__(self):
        self._data: Dict[str, Any] = {}
        self._locks: Dict[str, bool] = {}
        self._history: List[Dict[str, Any]] = []
    
    def write(self, key: str, value: Any, agent_id: Optional[str] = None) -> None:
        """Write value to shared memory."""
        self._data[key] = value
        self._history.append({
            "operation": "write",
            "key": key,
            "agent_id": agent_id,
            "timestamp": datetime.now().isoformat(),
        })
    
    def read(self, key: str) -> Any:
        """Read value from shared memory."""
        return self._data.get(key)
    
    def read_all(self) -> Dict[str, Any]:
        """Read all values from shared memory."""
        return self._data.copy()
    
    def delete(self, key: str) -> bool:
        """Delete value from shared memory."""
        if key in self._data:
            del self._data[key]
            self._history.append({
                "operation": "delete",
                "key": key,
                "timestamp": datetime.now().isoformat(),
            })
            return True
        return False
    
    def acquire_lock(self, key: str) -> bool:
        """Acquire lock on a key."""
        if key in self._locks and self._locks[key]:
            return False
        self._locks[key] = True
        return True
    
    def release_lock(self, key: str) -> None:
        """Release lock on a key."""
        self._locks[key] = False
    
    def get_history(self) -> List[Dict[str, Any]]:
        """Get operation history."""
        return self._history.copy()
    
    def clear(self) -> None:
        """Clear all data."""
        self._data.clear()
        self._locks.clear()
        self._history.clear()