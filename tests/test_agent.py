"""
Unit Tests for Autogenesis Implementation
Tests for RSPL, SEPL, and AGS components.

[SPECIFIED] §3.1: RSPL Tests
[SPECIFIED] §3.2: SEPL Tests
[SPECIFIED] §4: AGS Tests
"""

import pytest
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from registry import (
    RSPLRegistry, ContextManager, EntityType,
    ResourceEntity, ResourceRegistrationRecord
)
from curriculum import (
    SEPLConfig, OptimizerType, ReflectionOptimizer,
    TextGradOptimizer, ReinforcePlusPlusOptimizer, GRPOOptimizer,
    Trace, EvolvableVariable, Hypothesis, Modification,
    EvaluationResult
)
from environment import TaskEnvironment, BenchmarkEnvironment
from memory import RSPLMemory, MemoryRecord, MemoryType, SharedMemory
from learning import EvolutionaryLoop, VariableLifting, create_optimizer
from utils import ModelManager, VersionManager, DynamicManager, TracerModule
from agent import AutogenesisAgent, AGSConfig, AgentRole


# ==================== RSPL Tests ====================

class TestRSPLRegistry:
    """[SPECIFIED] §3.1: Resource Substrate Protocol Layer Tests"""
    
    def test_entity_types(self):
        """[SPECIFIED] §3.1.1: Five RSPL entity types"""
        assert len(list(EntityType)) == 5
        assert EntityType.PROMPT.value == "prompt"
        assert EntityType.AGENT.value == "agent"
        assert EntityType.TOOL.value == "tool"
        assert EntityType.ENV.value == "environment"
        assert EntityType.MEM.value == "memory"
    
    def test_resource_entity_creation(self):
        """[SPECIFIED] §3.1, Definition 3.1: Resource Entity"""
        entity = ResourceEntity(
            name="test_prompt",
            description="A test prompt",
            entity_type=EntityType.PROMPT,
            trainable=True,
        )
        assert entity.name == "test_prompt"
        assert entity.trainable == True
        assert entity.entity_type == EntityType.PROMPT
    
    def test_registration_record(self):
        """[SPECIFIED] §3.1, Definition 3.2: Resource Registration Record"""
        entity = ResourceEntity(
            name="test_tool",
            description="A test tool",
            entity_type=EntityType.TOOL,
        )
        record = ResourceRegistrationRecord(
            entity=entity,
            version="1.0.0",
            implementation="def test(): pass",
        )
        assert record.version == "1.0.0"
        assert record.entity.name == "test_tool"
    
    def test_context_manager_lifecycle(self):
        """[SPECIFIED] §C.1.2, Table 7: Context Manager Operators"""
        manager = ContextManager(EntityType.PROMPT)
        
        # Test register
        entity = ResourceEntity(name="prompt1", description="Test", entity_type=EntityType.PROMPT)
        record = ResourceRegistrationRecord(entity=entity, version="1.0.0")
        version = manager.register(record)
        assert version == "1.0.0"
        
        # Test get
        retrieved = manager.get("prompt1")
        assert retrieved is not None
        assert retrieved.entity.name == "prompt1"
        
        # Test list
        names = manager.list()
        assert "prompt1" in names
        
        # Test update
        new_version = manager.update("prompt1", implementation="Updated content")
        assert new_version == "1.0.1"
        
        # Test unregister
        assert manager.unregister("prompt1") == True
        assert manager.get("prompt1") is None
    
    def test_registry_prompt_registration(self):
        """Test prompt registration via RSPLRegistry"""
        registry = RSPLRegistry()
        version = registry.register_prompt("solver", "Solve this problem...")
        assert version == "1.0.0"
        
        prompt = registry.get_prompt("solver")
        assert prompt == "Solve this problem..."
    
    def test_registry_tool_registration(self):
        """Test tool registration via RSPLRegistry"""
        registry = RSPLRegistry()
        
        def calculator(x: int, y: int) -> int:
            return x + y
        
        version = registry.register_tool("calc", calculator)
        assert version == "1.0.0"
        
        tool = registry.get_tool("calc")
        assert tool is not None
        assert tool(2, 3) == 5


# ==================== SEPL Tests ====================

class TestSEPLCurriculum:
    """[SPECIFIED] §3.2: Self-Evolution Protocol Layer Tests"""
    
    def test_sepl_config(self):
        """Test SEPL configuration"""
        config = SEPLConfig(
            max_iterations=5,
            optimizer=OptimizerType.REFLECTION,
        )
        assert config.max_iterations == 5
        assert config.optimizer == OptimizerType.REFLECTION
    
    def test_reflection_optimizer(self):
        """[SPECIFIED] §4.2, §C.2.4: Reflection Optimizer"""
        config = SEPLConfig(optimizer=OptimizerType.REFLECTION)
        optimizer = ReflectionOptimizer(config)
        
        # Create test variables
        variables = [
            EvolvableVariable(name="prompt", value="Initial prompt", trainable=True),
        ]
        
        # Create test trace with error
        trace = Trace()
        trace.errors.append("Syntax error in output")
        trace.add_step("execution", {"status": "error"})
        
        # Test Reflect operator (ρ)
        hypotheses = optimizer.reflect(trace, variables)
        assert len(hypotheses) > 0
        assert any("syntax" in h.category for h in hypotheses)
        
        # Test Select operator (σ)
        modifications = optimizer.select(variables, hypotheses)
        assert len(modifications) > 0
    
    def test_textgrad_optimizer(self):
        """[SPECIFIED] §4.2, §C.2.5: TextGrad Optimizer"""
        config = SEPLConfig(optimizer=OptimizerType.TEXTGRAD)
        optimizer = TextGradOptimizer(config)
        
        variables = [
            EvolvableVariable(name="prompt", value="Initial prompt", trainable=True),
        ]
        
        trace = Trace()
        trace.reward_signals = [0.5]  # Low reward
        
        # Test textual gradient generation
        hypotheses = optimizer.reflect(trace, variables)
        assert len(hypotheses) > 0
    
    def test_reinforce_plus_plus_optimizer(self):
        """[SPECIFIED] §4.2, §C.2.6: Reinforce++ Optimizer"""
        config = SEPLConfig(
            optimizer=OptimizerType.REINFORCE_PLUS_PLUS,
            rl_clip_epsilon=0.2,
        )
        optimizer = ReinforcePlusPlusOptimizer(config)
        
        variables = [
            EvolvableVariable(name="solution", value="Initial solution", trainable=True),
        ]
        
        trace = Trace()
        trace.outputs = {"solution": "Test solution"}
        
        # Test RL signal computation
        hypotheses = optimizer.reflect(trace, variables)
        assert len(hypotheses) > 0
        
        # Check metadata contains RL metrics
        if hypotheses[0].metadata:
            assert "reward" in hypotheses[0].metadata
    
    def test_grpo_optimizer(self):
        """[SPECIFIED] §4.2, §C.2.7: GRPO Optimizer"""
        config = SEPLConfig(
            optimizer=OptimizerType.GRPO,
            rl_num_candidates=4,
        )
        optimizer = GRPOOptimizer(config)
        
        variables = [
            EvolvableVariable(name="solution", value="Candidate 1", trainable=True),
        ]
        
        trace = Trace()
        trace.outputs = {"solution": "Candidate solution"}
        
        # Add multiple candidates
        optimizer.candidate_solutions = ["Candidate 1", "Candidate 2", "Candidate 3"]
        
        hypotheses = optimizer.reflect(trace, variables)
        # Should analyze group statistics
        assert len(hypotheses) > 0
    
    def test_evolutionary_loop(self):
        """[SPECIFIED] §3.2.3, Algorithm 1: SEPL Evolutionary Loop"""
        registry = RSPLRegistry()
        registry.register_prompt("test", "Initial prompt")
        
        config = SEPLConfig(max_iterations=2)
        optimizer = ReflectionOptimizer(config)
        variable_lifting = VariableLifting(registry)
        
        loop = EvolutionaryLoop(optimizer, variable_lifting, registry)
        
        # Initialize
        variables = loop.initialize()
        assert len(variables) > 0
        
        # Check trainable subspace
        trainable = loop.get_trainable_subspace()
        assert all(v.is_trainable() for v in trainable)


# ==================== Environment Tests ====================

class TestEnvironment:
    """[SPECIFIED] §3.1.1, §4.1: Environment Tests"""
    
    def test_task_environment(self):
        """[SPECIFIED] §4.1: Task Environment"""
        env = TaskEnvironment()
        
        # Test reset
        state = env.reset()
        assert "tasks_pending" in state
        
        # Test create task
        state, reward, done, info = env.step({
            "type": "create_task",
            "task_id": "task1",
            "description": "Test task",
        })
        assert state["tasks_total"] == 1
        
        # Test complete task
        state, reward, done, info = env.step({
            "type": "complete_task",
            "task_id": "task1",
        })
        assert state["tasks_completed"] == 1
    
    def test_plan_creation(self):
        """[SPECIFIED] §4.1: Plan Generation"""
        env = TaskEnvironment()
        
        steps = [
            {"description": "Step 1", "agent": "researcher"},
            {"description": "Step 2", "agent": "analyzer"},
        ]
        
        plan = env.create_plan("Test objective", steps)
        assert plan["objective"] == "Test objective"
        assert len(plan["flowchart"]) == 2


# ==================== Memory Tests ====================

class TestMemory:
    """[SPECIFIED] §3.1.1: Memory Tests"""
    
    def test_memory_record(self):
        """Test memory record creation"""
        record = MemoryRecord(
            id="mem1",
            content={"key": "value"},
            memory_type=MemoryType.EPISODIC,
            importance=0.8,
        )
        assert record.id == "mem1"
        assert record.importance == 0.8
    
    def test_rspl_memory(self):
        """[SPECIFIED] §3.1.1: RSPL Memory"""
        memory = RSPLMemory(max_size=100)
        
        # Test store
        record = MemoryRecord(
            id="",
            content="Test content",
            memory_type=MemoryType.SEMANTIC,
            tags=["test", "example"],
        )
        mem_id = memory.store(record)
        assert mem_id is not None
        
        # Test retrieve
        retrieved = memory.retrieve(mem_id)
        assert retrieved is not None
        assert retrieved.content == "Test content"
        
        # Test search
        results = memory.search("test")
        assert len(results) > 0
        
        # Test tag retrieval
        by_tag = memory.retrieve_by_tag("test")
        assert len(by_tag) > 0
    
    def test_shared_memory(self):
        """[SPECIFIED] §4.1: Shared Memory"""
        shared = SharedMemory()
        
        # Test write/read
        shared.write("key1", "value1", agent_id="agent1")
        assert shared.read("key1") == "value1"
        
        # Test lock
        assert shared.acquire_lock("key1") == True
        assert shared.acquire_lock("key1") == False  # Already locked
        shared.release_lock("key1")


# ==================== Utility Tests ====================

class TestUtils:
    """[SPECIFIED] §3.1.2: Infrastructure Services Tests"""
    
    def test_version_manager(self):
        """[SPECIFIED] §3.1.2: Version Manager"""
        vm = VersionManager()
        
        # Test version parsing
        major, minor, patch = vm.parse_version("1.2.3")
        assert (major, minor, patch) == (1, 2, 3)
        
        # Test version increment
        assert vm.increment_version("1.0.0", "patch") == "1.0.1"
        assert vm.increment_version("1.0.0", "minor") == "1.1.0"
        assert vm.increment_version("1.0.0", "major") == "2.0.0"
        
        # Test register and retrieve
        vm.register_version("resource1", "1.0.0", {"data": "v1"})
        snapshot = vm.get_snapshot("resource1", "1.0.0")
        assert snapshot == {"data": "v1"}
        
        # Test lineage
        lineage = vm.get_version_lineage("resource1")
        assert "1.0.0" in lineage
    
    def test_tracer_module(self):
        """[SPECIFIED] §3.1.2: Tracer Module"""
        tracer = TracerModule()
        
        # Test trace lifecycle
        trace_id = tracer.start_trace(metadata={"test": True})
        assert trace_id is not None
        
        tracer.log_input({"query": "test"})
        tracer.log_decision("choose_action", {"action": "search"})
        tracer.log_tool_call("search_tool", {"q": "test"}, {"results": []})
        
        result = tracer.end_trace(status="completed")
        assert result["status"] == "completed"
        assert len(result["events"]) == 3
    
    def test_dynamic_manager(self):
        """[SPECIFIED] §3.1.2: Dynamic Manager"""
        dm = DynamicManager(storage_dir="/tmp/test_autogenesis")
        
        # Test serialize/deserialize
        config = {"name": "test", "type": "prompt", "content": "Hello"}
        filepath = dm.serialize("test_resource", config)
        assert os.path.exists(filepath)
        
        loaded = dm.deserialize("test_resource")
        assert loaded == config
        
        # Cleanup
        import shutil
        shutil.rmtree("/tmp/test_autogenesis")


# ==================== Agent Tests ====================

class TestAutogenesisAgent:
    """[SPECIFIED] §4: AGS Tests"""
    
    def test_agent_creation(self):
        """Test agent initialization"""
        agent = AutogenesisAgent()
        assert agent.agent_id.startswith("ags_")
        assert agent.registry is not None
        assert agent.memory is not None
    
    def test_resource_registration(self):
        """Test resource registration"""
        agent = AutogenesisAgent()
        
        # Register prompt
        version = agent.register_prompt("solver", "Solve this...")
        assert version == "1.0.0"
        
        # Register tool
        def test_tool(x):
            return x * 2
        
        version = agent.register_tool("doubler", test_tool)
        assert version == "1.0.0"
        
        # Verify retrieval
        tool = agent.get_resource("doubler", EntityType.TOOL)
        assert tool is not None
        assert tool(5) == 10
    
    def test_plan_creation(self):
        """[SPECIFIED] §4.1: Plan Generation"""
        agent = AutogenesisAgent()
        
        plan = agent.create_plan("Research AI safety", [
            {"description": "Search literature", "agent": "browser"},
            {"description": "Analyze findings", "agent": "analyzer"},
        ])
        
        assert plan["objective"] == "Research AI safety"
        assert len(plan["flowchart"]) == 2
    
    def test_sub_agent_registration(self):
        """Test sub-agent registration"""
        agent = AutogenesisAgent()
        
        agent_id = agent.register_sub_agent(
            AgentRole.RESEARCHER,
            ["web_search", "literature_review"],
        )
        
        assert agent_id.startswith("researcher_")
        assert agent_id in agent.sub_agents
    
    def test_solve_workflow(self):
        """Test complete solve workflow"""
        agent = AutogenesisAgent()
        
        # Register a prompt
        agent.register_prompt("default", "You are a helpful assistant.")
        
        # Solve a task
        result = agent.solve("What is 2+2?")
        
        assert "task" in result
        assert "plan" in result
        assert "success" in result
    
    def test_self_evolution_trigger(self):
        """[SPECIFIED] §4.1: Self-Evolution Trigger"""
        config = AGSConfig(
            enable_self_evolution=True,
            evolution_trigger="on_failure",
        )
        agent = AutogenesisAgent(config=config)
        
        # Should have evolution loop
        assert agent.evolution_loop is not None
        
        # Check status
        status = agent.get_status()
        assert status["self_evolution_enabled"] == True


# ==================== Integration Tests ====================

class TestIntegration:
    """Integration tests for the full system"""
    
    def test_full_workflow(self):
        """Test complete Autogenesis workflow"""
        # Create agent
        agent = AutogenesisAgent()
        
        # Register resources
        agent.register_prompt("solver", "Solve the following problem step by step:")
        
        def calculator(expr: str) -> str:
            try:
                return str(eval(expr))
            except:
                return "Error"
        
        agent.register_tool("calc", calculator)
        
        # Register sub-agent
        agent.register_sub_agent(AgentRole.PLANNER, ["planning", "coordination"])
        
        # Create and execute plan
        plan = agent.create_plan("Calculate 2+2", [
            {"description": "Use calculator", "agent": "planner"},
        ])
        
        result = agent.execute_plan(plan)
        
        # Verify execution
        assert result is not None
        assert hasattr(result, 'success')
    
    def test_optimizer_factory(self):
        """Test optimizer factory function"""
        from curriculum import OptimizerType
        
        for opt_type in OptimizerType:
            config = SEPLConfig(optimizer=opt_type)
            optimizer = create_optimizer(config)
            assert optimizer is not None
            assert hasattr(optimizer, 'reflect')
            assert hasattr(optimizer, 'select')
            assert hasattr(optimizer, 'improve')
            assert hasattr(optimizer, 'evaluate')
            assert hasattr(optimizer, 'commit')


if __name__ == "__main__":
    pytest.main([__file__, "-v"])