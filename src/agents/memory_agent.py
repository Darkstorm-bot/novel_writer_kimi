from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, Episode
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog
from datetime import datetime

logger = structlog.get_logger()

class MemoryAgent(BaseAgent):
    """Phase 9: Extract state changes, update vectors and episodic memory."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.FAST)
        prompt = """
You are a memory extraction agent. Read the final chapter and extract:
1. New facts learned by each character
2. Belief changes
3. Relationship changes
4. Emotional state changes
5. Key episode summaries

CHAPTER: {{ chapter_num }}

FINAL CHAPTER TEXT:
{{ prose }}

CURRENT CHARACTER STATES:
{{ character_states_json }}

OUTPUT JSON:
{
  "character_deltas": {
    "character_name": {
      "add_fact": "string",
      "add_belief": "string", 
      "set_emotion": "string",
      "update_relationship": {
        "character": "string",
        "trust": float,
        "last_interaction": "string"
      }
    }
  },
  "new_episodes": [
    {
      "id": "string",
      "chapter_num": integer,
      "scene_num": integer,
      "summary": "string",
      "characters_present": ["string"],
      "key_facts": ["string"],
      "emotional_tone": "string",
      "location": "string"
    }
  ]
}
"""
        super().__init__(config, prompt, retry_budget=2)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Extract and store memory updates."""
        try:
            chapter_num = context.chapter_num
            draft = context.metadata.get('draft', {})
            prose = draft.get('prose', '')
            
            # Get current character states
            char_states = {}
            if self._character_manager:
                char_states = self._character_manager.get_all_states(context.project_id)
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                prose=prose[:6000] + "..." if len(prose) > 6000 else prose,
                character_states_json=json.dumps({name: state.model_dump() for name, state in char_states.items()}, indent=2)
            )
            
            logger.info("MemoryAgent executing", chapter=chapter_num)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="Extract character state changes and episode summaries. Output valid JSON.",
                response_format={"type": "json_object"}
            )
            
            data = json.loads(result['content'])
            
            # Apply character state deltas
            if self._character_manager:
                deltas = data.get('character_deltas', {})
                for char_name, delta in deltas.items():
                    self._character_manager.update_state(
                        context.project_id, char_name, **delta
                    )
            
            # Add episodes
            if self._episodic:
                for ep_data in data.get('new_episodes', []):
                    ep = Episode(**ep_data)
                    self._episodic.add_episode(context.project_id, ep)
            
            # Index in vector store
            if self._vector_store and prose:
                chunks = self._vector_store.chunk_text(prose)
                metadatas = [
                    {'chapter': chapter_num, 'chunk_idx': i, 'type': 'prose'}
                    for i in range(len(chunks))
                ]
                self._vector_store.add_documents(
                    context.project_id, chunks, metadatas=metadatas
                )
            
            return AgentResult(
                success=True,
                output=data,
                tokens_used=result['tokens']
            )
            
        except Exception as e:
            logger.error("MemoryAgent failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
