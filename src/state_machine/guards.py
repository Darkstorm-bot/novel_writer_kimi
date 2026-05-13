from typing import Dict, List, Optional, Any, Callable
from src.models.schemas import ChapterContext, State, AgentResult
import structlog

logger = structlog.get_logger()

class TransitionGuards:
    """Entry/exit condition evaluators for state machine transitions."""
    
    @staticmethod
    def outline_schema_valid(context: ChapterContext, result: AgentResult) -> bool:
        """Validate outline schema completeness."""
        if not result.success or not result.output:
            return False
        required = ['title', 'genre', 'total_chapters', 'synopsis', 'act_structure']
        outline = result.output
        return all(k in outline for k in required)
    
    @staticmethod
    def beat_sheet_complete(context: ChapterContext, result: AgentResult) -> bool:
        """Check if beat sheet has all required beats."""
        if not result.success or not result.output:
            return False
        beats = result.output.get('beats', [])
        return len(beats) > 0
    
    @staticmethod
    def all_beats_approved(context: ChapterContext, result: AgentResult) -> bool:
        """Check if all beats are marked complete."""
        if not result.success or not result.output:
            return False
        beats = result.output.get('beats', [])
        return all(b.get('completed', False) for b in beats)
    
    @staticmethod
    def score_acceptable(context: ChapterContext, result: AgentResult) -> bool:
        """Critic score >= 7.0 passes, < 7.0 triggers rewrite."""
        if not result.success or not result.output:
            return False
        score = result.output.get('score', 0)
        context.critic_score = score
        return score >= 7.0
    
    @staticmethod
    def can_retry_rewrite(context: ChapterContext) -> bool:
        """Max 3 rewrite attempts."""
        return context.rewrite_attempts < 3
    
    @staticmethod
    def consistency_pass(context: ChapterContext, result: AgentResult) -> bool:
        """No unfixable consistency errors."""
        if not result.success or not result.output:
            return False
        report = result.output
        errors = report.get('errors', [])
        unfixable = [e for e in errors if not e.get('fixable', True)]
        context.consistency_errors = errors
        return len(unfixable) == 0
    
    @staticmethod
    def consistency_patchable(context: ChapterContext, result: AgentResult) -> bool:
        """Has errors but all are fixable."""
        if not result.success or not result.output:
            return False
        errors = result.output.get('errors', [])
        return all(e.get('fixable', True) for e in errors) and len(errors) > 0
    
    @staticmethod
    def export_success(context: ChapterContext, result: AgentResult) -> bool:
        """Export generated valid file."""
        return result.success and result.output and result.output.get('success', False)

class TransitionRouter:
    """Routes transition based on guard evaluation."""
    
    def __init__(self):
        self.guards: Dict[str, Callable] = {
            'outline_schema_valid': TransitionGuards.outline_schema_valid,
            'beat_sheet_complete': TransitionGuards.beat_sheet_complete,
            'all_beats_approved': TransitionGuards.all_beats_approved,
            'score_acceptable': TransitionGuards.score_acceptable,
            'can_retry': TransitionGuards.can_retry_rewrite,
            'consistency_pass': TransitionGuards.consistency_pass,
            'consistency_patchable': TransitionGuards.consistency_patchable,
            'export_success': TransitionGuards.export_success,
        }
    
    def evaluate(self, guard_name: str, context: ChapterContext, result: AgentResult) -> bool:
        guard = self.guards.get(guard_name)
        if not guard:
            logger.warning(f"Unknown guard: {guard_name}")
            return True  # Allow by default
        try:
            return guard(context, result)
        except Exception as e:
            logger.error(f"Guard evaluation error: {guard_name}", error=str(e))
            return False
