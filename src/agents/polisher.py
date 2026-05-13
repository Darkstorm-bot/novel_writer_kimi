from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class Polisher(BaseAgent):
    """Phase 6: Line-level prose edit. Mid model (13B)."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.MID)
        prompt = """
You are a line editor. Polish the prose for maximum impact.

CHAPTER: {{ chapter_num }}

DRAFT TO POLISH:
{{ prose }}

FOCUS ON:
1. Cut unnecessary words (trim 10-15%)
2. Vary sentence length for rhythm
3. Strengthen verbs (avoid adverbs)
4. Enhance sensory details
5. Fix awkward transitions
6. Ensure consistent tone
7. Check dialogue tags

OUTPUT JSON:
{
  "chapter_num": integer,
  "version": "polished",
  "prose": "string - polished text",
  "word_count": integer,
  "changes_summary": ["string - what was improved"],
  "metadata": {"polished": true, "editor_notes": "string"}
}

Do NOT change plot, characters, or scene order. Only improve prose quality.
"""
        super().__init__(config, prompt, retry_budget=2)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Polish prose at line level."""
        try:
            draft = context.metadata.get('draft', {})
            chapter_num = context.chapter_num
            
            # Limit prose length for polishing
            prose = draft.get('prose', '')
            if len(prose) > 10000:
                prose = prose[:10000] + "..."
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                prose=prose
            )
            
            logger.info("Polisher executing", chapter=chapter_num)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are a meticulous line editor. Improve prose while preserving voice. Output valid JSON.",
                response_format={"type": "json_object"}
            )
            
            data = json.loads(result['content'])
            
            return AgentResult(
                success=True,
                output=data,
                tokens_used=result['tokens'],
                latency_ms=0
            )
            
        except Exception as e:
            logger.error("Polisher failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
