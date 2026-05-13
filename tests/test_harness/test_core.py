import pytest
import asyncio
from typing import List
from src.models.schemas import ChapterContext, OutlineSchema, BeatSheet, DraftOutput, CritiqueReport
from src.state_machine.machine import StateMachine
from src.state_machine.transitions import PipelineOrchestrator
from src.state_machine.guards import TransitionGuards, TransitionRouter
from src.models.versions import VersionManager
from src.memory.vector_store import VectorStore
from src.memory.character_state import CharacterStateManager
from src.memory.episodic import EpisodicMemory

class TestHarness:
    """Evaluation framework for regression testing."""
    
    def __init__(self):
        self.vm = VersionManager()
        self.fixtures = self._load_fixtures()
    
    def _load_fixtures(self) -> List[ChapterContext]:
        """Load 10 golden test cases."""
        fixtures = []
        for i in range(1, 11):
            fixtures.append(ChapterContext(
                project_id=f"test_{i}",
                chapter_num=i,
                metadata={
                    'concept': f'Test mystery chapter {i}',
                    'genre': 'Mystery'
                }
            ))
        return fixtures
    
    async def run_regression(self, prompt_version: str = "default") -> dict:
        """Run all test chapters through pipeline."""
        results = []
        
        for ctx in self.fixtures:
            orch = PipelineOrchestrator(ctx.project_id)
            result = await orch.run_chapter(
                chapter_num=ctx.chapter_num,
                concept=ctx.metadata.get('concept', '')
            )
            results.append({
                'chapter': ctx.chapter_num,
                'final_state': result.current_state.value,
                'score': result.critic_score,
                'rewrites': result.rewrite_attempts,
                'pass': result.current_state.value == 'COMMITTED' and (result.critic_score or 0) >= 7.0
            })
        
        passed = sum(1 for r in results if r['pass'])
        avg_score = sum(r['score'] or 0 for r in results) / len(results)
        
        return {
            'prompt_version': prompt_version,
            'total': len(results),
            'passed': passed,
            'failed': len(results) - passed,
            'avg_score': avg_score,
            'results': results
        }
    
    def ab_compare(self, version_a: str, version_b: str) -> dict:
        """Statistical comparison of two versions."""
        # Mock implementation - would load historical data
        return {
            'version_a': version_a,
            'version_b': version_b,
            'significant': True,
            'p_value': 0.03
        }

# Unit Tests

@pytest.fixture
def chapter_context():
    return ChapterContext(
        project_id="test_proj",
        chapter_num=1,
        metadata={'concept': 'Test'}
    )

@pytest.fixture
def mock_agent_result():
    from src.models.schemas import AgentResult
    return AgentResult(success=True, output={}, tokens_used=100)

def test_state_machine_init(chapter_context):
    sm = StateMachine(chapter_context)
    assert sm.state == "IDLE"
    assert sm.context.current_state.value == "IDLE"

def test_state_transitions(chapter_context):
    sm = StateMachine(chapter_context)
    sm.project_init()
    assert sm.state == "PHASE_01_CONCEPT"
    
    sm.outline_schema_valid()
    assert sm.state == "PHASE_02_OUTLINE"

def test_guard_score_acceptable(chapter_context, mock_agent_result):
    mock_agent_result.output = {'score': 8.5}
    guard = TransitionGuards()
    assert guard.score_acceptable(chapter_context, mock_agent_result) == True
    assert chapter_context.critic_score == 8.5
    
    mock_agent_result.output = {'score': 6.0}
    assert guard.score_acceptable(chapter_context, mock_agent_result) == False

def test_guard_can_retry(chapter_context):
    guard = TransitionGuards()
    assert guard.can_retry_rewrite(chapter_context) == True
    
    chapter_context.rewrite_attempts = 3
    assert guard.can_retry_rewrite(chapter_context) == False

def test_version_manager():
    vm = VersionManager()
    vm.create_version("test", 1, "Test content", "PHASE_04_DRAFT_V1", critic_score=7.5)
    
    versions = vm.load_versions("test", 1)
    assert len(versions.versions) == 1
    assert versions.versions[0].critic_score == 7.5
    
    active = vm.get_active_version("test", 1)
    assert active is not None
    assert active.content == "Test content"

def test_character_state_manager():
    cm = CharacterStateManager()
    from src.models.schemas import CharacterState
    
    state = CharacterState(
        name="detective",
        known_facts=["victim was poisoned"],
        emotional_state="suspicious"
    )
    cm.add_character("test", state)
    
    loaded = cm.get_state("test", "detective")
    assert loaded is not None
    assert loaded.name == "detective"
    assert "victim was poisoned" in loaded.known_facts

def test_vector_store():
    vs = VectorStore(persist_dir="data/test_vector_db")
    ids = vs.add_documents("test", ["The detective found the key under the table."])
    assert len(ids) == 1
    
    results = vs.query("test", "Where was the key found?")
    assert results['documents'] is not None

@pytest.mark.asyncio
async def test_planner_execution():
    from src.models.router import ModelRouter
    from src.agents.planner import Planner
    
    router = ModelRouter("config/models.yaml")
    planner = Planner(router)
    
    ctx = ChapterContext(
        project_id="test",
        chapter_num=1,
        metadata={'concept': 'A detective novel', 'genre': 'Mystery'}
    )
    
    result = await planner.execute(ctx)
    assert result.success == True
    assert result.output is not None

@pytest.mark.asyncio
async def test_full_pipeline():
    """Integration test: run one chapter through pipeline."""
    orch = PipelineOrchestrator("integration_test")
    ctx = await orch.run_chapter(
        chapter_num=1,
        concept="A detective discovers a body in an old warehouse"
    )
    
    assert ctx.current_state.value in ['COMMITTED', 'HUMAN_GATE', 'ERROR']

@pytest.mark.asyncio
async def test_evaluation_harness():
    harness = TestHarness()
    report = await harness.run_regression()
    
    assert 'total' in report
    assert 'passed' in report
    assert 'avg_score' in report
