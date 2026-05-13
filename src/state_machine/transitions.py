import asyncio
from typing import Dict, Optional, Any, List, Callable
from src.models.schemas import ChapterContext, State, AgentResult
from src.state_machine.machine import StateMachine
from src.state_machine.guards import TransitionRouter
from src.agents.planner import Planner
from src.agents.architect import Architect
from src.agents.writer import Writer
from src.agents.critic import Critic
from src.agents.rewriter import Rewriter
from src.agents.polisher import Polisher
from src.agents.consistency_agent import ConsistencyAgent
from src.agents.exporter import Exporter
from src.agents.memory_agent import MemoryAgent
from src.memory.vector_store import VectorStore
from src.memory.episodic import EpisodicMemory
from src.memory.character_state import CharacterStateManager
from src.models.router import ModelRouter
from src.models.versions import VersionManager
import structlog

logger = structlog.get_logger()

class PipelineOrchestrator:
    """Orchestrates the 9-phase chapter pipeline."""
    
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.model_router = ModelRouter()
        
        # Initialize memory systems
        self.vector_store = VectorStore()
        self.episodic = EpisodicMemory()
        self.character_manager = CharacterStateManager()
        self.version_manager = VersionManager()
        self.transition_router = TransitionRouter()
        
        # Initialize agents
        self.agents = {
            State.PHASE_01_CONCEPT: Planner(self.model_router),
            State.PHASE_02_OUTLINE: Architect(self.model_router),
            State.PHASE_03_BEATSHEET: None,  # Beat sheet approval is manual
            State.PHASE_04_DRAFT_V1: Writer(self.model_router),
            State.PHASE_05_CRITIQUE: Critic(self.model_router),
            State.PHASE_06_REWRITE: Rewriter(self.model_router),
            State.PHASE_07_POLISH: Polisher(self.model_router),
            State.PHASE_08_CONSISTENCY: ConsistencyAgent(self.model_router),
            State.PHASE_09_MEMORY: MemoryAgent(self.model_router),
            State.PHASE_09_EXPORT: Exporter(self.model_router),
        }
        
        # Inject memory systems into agents
        for agent in self.agents.values():
            if agent:
                agent.set_memory_systems(
                    vector_store=self.vector_store,
                    episodic=self.episodic,
                    character_manager=self.character_manager
                )
        
        # Progress callbacks
        self._progress_callbacks: List[Callable] = []
    
    def on_progress(self, callback: Callable[[str, int, str, Dict], None]):
        """Register progress callback."""
        self._progress_callbacks.append(callback)
    
    def _emit_progress(self, project_id: str, chapter: int, state: str, data: Dict):
        """Emit progress update."""
        for cb in self._progress_callbacks:
            try:
                cb(project_id, chapter, state, data)
            except Exception as e:
                logger.error("Progress callback error", error=str(e))
    
    async def run_chapter(self, 
                         chapter_num: int,
                         concept: str,
                         genre: str = "Mystery",
                         total_chapters: int = 10,
                         outline: Optional[Dict] = None,
                         beatsheet: Optional[Dict] = None) -> ChapterContext:
        """Run full chapter pipeline."""
        
        context = ChapterContext(
            project_id=self.project_id,
            chapter_num=chapter_num,
            metadata={
                'concept': concept,
                'genre': genre,
                'total_chapters': total_chapters,
                'outline': outline,
                'beatsheet': beatsheet
            }
        )
        
        machine = StateMachine(context)
        machine.on_state_change(lambda ctx: self._emit_progress(
            ctx.project_id, ctx.chapter_num, ctx.current_state.value, {}
        ))
        
        try:
            # PHASE 1: CONCEPT
            if not outline:
                self._emit_progress(self.project_id, chapter_num, "PHASE_01_CONCEPT", {})
                result = await self.agents[State.PHASE_01_CONCEPT].execute(context)
                if result.success:
                    context.metadata['outline'] = result.output
                    machine.project_init()
                    machine.outline_schema_valid()
                else:
                    raise Exception(f"Planner failed: {result.error_message}")
            else:
                machine.force_state(State.PHASE_02_OUTLINE)
            
            # PHASE 2: OUTLINE → BEATSHEET
            if not beatsheet:
                self._emit_progress(self.project_id, chapter_num, "PHASE_02_OUTLINE", {})
                result = await self.agents[State.PHASE_02_OUTLINE].execute(context)
                if result.success:
                    context.metadata['beatsheet'] = result.output
                    machine.beat_sheet_complete()
                    machine.all_beats_approved()
                else:
                    raise Exception(f"Architect failed: {result.error_message}")
            else:
                machine.force_state(State.PHASE_04_DRAFT_V1)
            
            # PHASE 4: DRAFT
            self._emit_progress(self.project_id, chapter_num, "PHASE_04_DRAFT_V1", {})
            result = await self.agents[State.PHASE_04_DRAFT_V1].execute(context)
            if result.success:
                context.metadata['draft'] = result.output
                self.version_manager.create_version(
                    self.project_id, chapter_num,
                    result.output.get('prose', ''),
                    "PHASE_04_DRAFT_V1"
                )
                machine.auto_draft_done()
            else:
                raise Exception(f"Writer failed: {result.error_message}")
            
            # PHASE 5: CRITIQUE
            self._emit_progress(self.project_id, chapter_num, "PHASE_05_CRITIQUE", {})
            result = await self.agents[State.PHASE_05_CRITIQUE].execute(context)
            if result.success:
                context.metadata['critique'] = result.output
                context.critic_score = result.output.get('score', 0)
                
                # Decide: pass, rewrite, or fail
                if self.transition_router.evaluate('score_acceptable', context, result):
                    machine.auto_critique_done()
                elif self.transition_router.evaluate('can_retry', context, result):
                    context.rewrite_attempts += 1
                    machine.rewrite_triggered()
                    
                    # PHASE 6: REWRITE
                    rewrite_result = await self._run_rewrite(context, machine)
                    if not rewrite_result:
                        raise Exception("Rewrite failed after max attempts")
                else:
                    machine.score_low_fail()
                    raise Exception(f"Critique score {context.critic_score} below threshold after max retries")
            else:
                raise Exception(f"Critic failed: {result.error_message}")
            
            # PHASE 7: POLISH
            self._emit_progress(self.project_id, chapter_num, "PHASE_07_POLISH", {})
            result = await self.agents[State.PHASE_07_POLISH].execute(context)
            if result.success:
                context.metadata['draft'] = result.output
                self.version_manager.create_version(
                    self.project_id, chapter_num,
                    result.output.get('prose', ''),
                    "PHASE_07_POLISH",
                    parent=f"v{len(self.version_manager.load_versions(self.project_id, chapter_num).versions):03d}"
                )
                machine.auto_polish_done()
            else:
                raise Exception(f"Polisher failed: {result.error_message}")
            
            # PHASE 8: CONSISTENCY
            self._emit_progress(self.project_id, chapter_num, "PHASE_08_CONSISTENCY", {})
            result = await self.agents[State.PHASE_08_CONSISTENCY].execute(context)
            if result.success:
                context.metadata['consistency'] = result.output
                
                if self.transition_router.evaluate('consistency_pass', context, result):
                    machine.auto_consistency_done()
                elif self.transition_router.evaluate('consistency_patchable', context, result):
                    machine.consistency_patch()
                    # Rewrite with consistency context
                    context.user_notes = "Fix consistency errors: " + str(result.output.get('errors', []))
                    rewrite_result = await self._run_rewrite(context, machine)
                    if not rewrite_result:
                        raise Exception("Consistency fix failed")
                else:
                    machine.consistency_fail_unfixable()
                    raise Exception("Unfixable consistency errors")
            else:
                raise Exception(f"Consistency check failed: {result.error_message}")
            
            # HUMAN GATE
            self._emit_progress(self.project_id, chapter_num, "HUMAN_GATE", {
                "draft": context.metadata.get('draft', {}),
                "critique": context.metadata.get('critique', {})
            })
            # In autonomous mode, auto-approve
            machine.user_approve()
            
            # PHASE 9: MEMORY
            self._emit_progress(self.project_id, chapter_num, "PHASE_09_MEMORY", {})
            result = await self.agents[State.PHASE_09_MEMORY].execute(context)
            if result.success:
                machine.memory_updated()
            
            # PHASE 9: EXPORT
            self._emit_progress(self.project_id, chapter_num, "PHASE_09_EXPORT", {})
            result = await self.agents[State.PHASE_09_EXPORT].execute(context)
            if result.success:
                machine.auto_export_done()
            else:
                raise Exception(f"Export failed: {result.error_message}")
            
            self._emit_progress(self.project_id, chapter_num, "COMMITTED", {
                "versions": [v.model_dump() for v in self.version_manager.load_versions(self.project_id, chapter_num).versions]
            })
            
            return context
            
        except Exception as e:
            logger.error("Pipeline failed", error=str(e), chapter=chapter_num)
            machine.fatal_error()
            context.metadata['error'] = str(e)
            return context
    
    async def _run_rewrite(self, context: ChapterContext, machine: StateMachine) -> bool:
        """Run rewrite loop. Returns True if successful."""
        while context.rewrite_attempts < 3:
            self._emit_progress(self.project_id, context.chapter_num, "PHASE_06_REWRITE", {
                "attempt": context.rewrite_attempts + 1
            })
            
            result = await self.agents[State.PHASE_06_REWRITE].execute(context)
            if result.success:
                context.metadata['draft'] = result.output
                context.rewrite_attempts += 1
                
                # Save version
                self.version_manager.create_version(
                    self.project_id, context.chapter_num,
                    result.output.get('prose', ''),
                    f"PHASE_06_REWRITE",
                    tags=[f"rewrite_{context.rewrite_attempts}"]
                )
                
                machine.rewrite_complete()
                
                # Re-critique
                crit_result = await self.agents[State.PHASE_05_CRITIQUE].execute(context)
                if crit_result.success:
                    context.metadata['critique'] = crit_result.output
                    context.critic_score = crit_result.output.get('score', 0)
                    
                    if self.transition_router.evaluate('score_acceptable', context, crit_result):
                        machine.auto_critique_done()
                        return True
                    elif not self.transition_router.evaluate('can_retry', context, crit_result):
                        return False
            else:
                return False
        
        return False
    
    async def human_gate_approve(self, chapter_num: int, notes: str = ""):
        """Approve at human gate."""
        # Implementation would load state and transition
        pass
    
    async def human_gate_reject(self, chapter_num: int, notes: str):
        """Reject at human gate with notes."""
        # Would trigger rewrite with notes
        pass
