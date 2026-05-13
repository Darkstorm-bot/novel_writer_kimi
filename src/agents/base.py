from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
import structlog
from src.models.schemas import ChapterContext, AgentResult, FailureAction, ModelConfig
from src.memory.vector_store import VectorStore
from src.memory.episodic import EpisodicMemory
from src.memory.character_state import CharacterStateManager
import yaml
import os

logger = structlog.get_logger()

class BaseAgent(ABC):
    """Abstract base for all 9 phase agents."""
    
    def __init__(self, 
                 model_config: ModelConfig,
                 prompt_template: str,
                 retry_budget: int = 3,
                 timeout_seconds: int = 120):
        self.model_config = model_config
        self.prompt_template = prompt_template
        self.retry_budget = retry_budget
        self.timeout_seconds = timeout_seconds
        self.current_attempt = 0
        
        # Memory systems (lazy init)
        self._vector_store: Optional[VectorStore] = None
        self._episodic: Optional[EpisodicMemory] = None
        self._character_manager: Optional[CharacterStateManager] = None
        
        logger.info(f"Initialized {self.__class__.__name__}", 
                   model=model_config.model_id,
                   tier=model_config.tier.value)
    
    @abstractmethod
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Execute the agent's core task. Must return structured output."""
        pass
    
    def inject_memory(self, context: ChapterContext) -> str:
        """Retrieve semantic memories + episodic facts + character states."""
        memory_blocks = []
        
        # Character states
        if self._character_manager:
            chars = self._character_manager.get_all_states(context.project_id)
            if chars:
                memory_blocks.append("## Character States")
                for name, state in chars.items():
                    memory_blocks.append(f"**{name}**: {state.emotional_state}")
                    memory_blocks.append(f"  Facts: {', '.join(state.known_facts[:5])}")
                    memory_blocks.append(f"  Beliefs: {', '.join(state.beliefs[:3])}")
        
        # Episodic memory
        if self._episodic:
            episodes = self._episodic.get_episodes_for_chapter(
                context.project_id, 
                max(context.chapter_num - 1, 0)
            )
            if episodes:
                memory_blocks.append("## Previous Episodes")
                for ep in episodes[-3:]:
                    memory_blocks.append(f"- Ch{ep.chapter_num} Sc{ep.scene_num}: {ep.summary}")
        
        # Vector memory refs
        if context.memory_refs and self._vector_store:
            memory_blocks.append("## Relevant Passages")
            for ref in context.memory_refs[:3]:
                doc = self._vector_store.get_document(ref)
                if doc:
                    memory_blocks.append(f"- {doc[:200]}...")
        
        return "\n".join(memory_blocks) if memory_blocks else ""
    
    def handle_failure(self, error: Exception, context: ChapterContext) -> FailureAction:
        """Circuit breaker logic + fallback model selection."""
        self.current_attempt += 1
        
        error_str = str(error).lower()
        
        # OOM / timeout
        if any(x in error_str for x in ["oom", "out of memory", "cuda", "timeout"]):
            if self.current_attempt < self.retry_budget:
                return FailureAction(
                    action="fallback",
                    delay_seconds=5,
                    fallback_model=self.model_config.fallback,
                    simplified_prompt=True,
                    message=f"Resource error, falling back to {self.model_config.fallback}"
                )
            return FailureAction(
                action="abort",
                message="Resource exhausted, aborting"
            )
        
        # Parse / validation errors
        if any(x in error_str for x in ["parse", "json", "schema", "validation"]):
            if self.current_attempt < self.retry_budget:
                return FailureAction(
                    action="retry",
                    delay_seconds=2,
                    simplified_prompt=True,
                    message="Schema validation failed, retrying with simplified prompt"
                )
            return FailureAction(
                action="escalate",
                message="Schema validation failed after max retries"
            )
        
        # Default: retry with backoff
        if self.current_attempt < self.retry_budget:
            return FailureAction(
                action="retry",
                delay_seconds=2 ** self.current_attempt,
                message=f"Retrying (attempt {self.current_attempt}/{self.retry_budget})"
            )
        
        return FailureAction(
            action="abort",
            message=f"Max retries ({self.retry_budget}) exceeded"
        )
    
    def set_memory_systems(self, 
                          vector_store: Optional[VectorStore] = None,
                          episodic: Optional[EpisodicMemory] = None,
                          character_manager: Optional[CharacterStateManager] = None):
        """Inject memory systems post-initialization."""
        self._vector_store = vector_store
        self._episodic = episodic
        self._character_manager = character_manager
    
    def reset_retries(self):
        """Reset retry counter."""
        self.current_attempt = 0
