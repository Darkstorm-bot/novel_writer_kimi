from transitions import Machine
from transitions.extensions import AsyncGraphMachine
from enum import Enum
from typing import Dict, Callable, Optional, Any
import structlog
from src.models.schemas import State, Transition, ChapterContext, AgentResult

logger = structlog.get_logger()

class StateMachine:
    """
    9-phase hierarchical state machine for novel chapter pipeline.
    
    States: IDLE -> CONCEPT -> OUTLINE -> BEATSHEET -> DRAFT_V1 -> CRITIQUE 
            -> [REWRITE] -> POLISH -> CONSISTENCY -> HUMAN_GATE -> EXPORT -> COMMITTED
    """
    
    STATES = [
        State.IDLE,
        State.PHASE_01_CONCEPT,
        State.PHASE_02_OUTLINE,
        State.PHASE_03_BEATSHEET,
        State.PHASE_04_DRAFT_V1,
        State.PHASE_05_CRITIQUE,
        State.PHASE_06_REWRITE,
        State.PHASE_07_POLISH,
        State.PHASE_08_CONSISTENCY,
        State.PHASE_09_MEMORY,
        State.PHASE_09_EXPORT,
        State.HUMAN_GATE,
        State.ERROR,
        State.COMMITTED,
    ]
    
    TRANSITIONS = [
        # Phase progression
        {'trigger': 'project_init', 'source': State.IDLE, 'dest': State.PHASE_01_CONCEPT},
        {'trigger': 'outline_schema_valid', 'source': State.PHASE_01_CONCEPT, 'dest': State.PHASE_02_OUTLINE},
        {'trigger': 'beat_sheet_complete', 'source': State.PHASE_02_OUTLINE, 'dest': State.PHASE_03_BEATSHEET},
        {'trigger': 'all_beats_approved', 'source': State.PHASE_03_BEATSHEET, 'dest': State.PHASE_04_DRAFT_V1},
        
        # Auto transitions
        {'trigger': 'auto_draft_done', 'source': State.PHASE_04_DRAFT_V1, 'dest': State.PHASE_05_CRITIQUE},
        {'trigger': 'auto_critique_done', 'source': State.PHASE_05_CRITIQUE, 'dest': State.PHASE_07_POLISH},
        {'trigger': 'auto_polish_done', 'source': State.PHASE_07_POLISH, 'dest': State.PHASE_08_CONSISTENCY},
        {'trigger': 'auto_consistency_done', 'source': State.PHASE_08_CONSISTENCY, 'dest': State.HUMAN_GATE},
        {'trigger': 'auto_export_done', 'source': State.PHASE_09_EXPORT, 'dest': State.COMMITTED},
        
        # Rewrite loop
        {'trigger': 'rewrite_triggered', 'source': State.PHASE_05_CRITIQUE, 'dest': State.PHASE_06_REWRITE},
        {'trigger': 'rewrite_complete', 'source': State.PHASE_06_REWRITE, 'dest': State.PHASE_05_CRITIQUE},
        
        # Consistency failure recovery
        {'trigger': 'consistency_patch', 'source': State.PHASE_08_CONSISTENCY, 'dest': State.PHASE_06_REWRITE},
        
        # Human gate
        {'trigger': 'user_approve', 'source': State.HUMAN_GATE, 'dest': State.PHASE_09_MEMORY},
        {'trigger': 'user_reject', 'source': State.HUMAN_GATE, 'dest': State.PHASE_06_REWRITE},
        
        # Memory update then export
        {'trigger': 'memory_updated', 'source': State.PHASE_09_MEMORY, 'dest': State.PHASE_09_EXPORT},
        
        # Error transitions
        {'trigger': 'fatal_error', 'source': '*', 'dest': State.ERROR},
    ]
    
    def __init__(self, context: ChapterContext):
        self.context = context
        self._callbacks: Dict[str, list] = {}
        
        self.machine = Machine(
            model=self,
            states=[s.value for s in self.STATES],
            transitions=self.TRANSITIONS,
            initial=State.IDLE.value,
            auto_transitions=False,
            after_state_change='_on_state_change',
        )
        
        logger.info("StateMachine initialized", 
                   project=context.project_id,
                   chapter=context.chapter_num)
    
    def _on_state_change(self):
        """Internal callback on every state change."""
        new_state = self.state
        self.context.current_state = State(new_state)
        self.context.version += 1
        
        logger.info("State transition",
                   project=self.context.project_id,
                   chapter=self.context.chapter_num,
                   new_state=new_state,
                   version=self.context.version)
        
        # Emit to registered callbacks
        for callback in self._callbacks.get('state_change', []):
            try:
                callback(self.context)
            except Exception as e:
                logger.error("Callback error", error=str(e))
    
    def on_state_change(self, callback: Callable[[ChapterContext], None]):
        """Register a callback for state changes."""
        self._callbacks.setdefault('state_change', []).append(callback)
    
    def get_available_triggers(self) -> list:
        """Get valid triggers from current state."""
        return self.machine.get_triggers(self.state)
    
    def can_transition(self, trigger: str) -> bool:
        """Check if a trigger is valid from current state."""
        return self.machine.is_valid_trigger(trigger, self.state)
    
    @property
    def is_terminal(self) -> bool:
        """Check if in terminal state."""
        return self.state in [State.COMMITTED.value, State.ERROR.value]
    
    @property
    def requires_human(self) -> bool:
        """Check if blocked at human gate."""
        return self.state == State.HUMAN_GATE.value
    
    @property
    def in_rewrite_loop(self) -> bool:
        """Check if currently in rewrite cycle."""
        return self.state in [
            State.PHASE_05_CRITIQUE.value,
            State.PHASE_06_REWRITE.value
        ]
    
    def force_state(self, state: State):
        """Force machine to a specific state (for recovery)."""
        self.machine.set_state(state.value)
        self.context.current_state = state
        logger.warning("Forced state change", 
                      project=self.context.project_id,
                      forced_state=state.value)
