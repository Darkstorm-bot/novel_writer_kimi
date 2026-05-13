from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, BeatSheet, Beat
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class Architect(BaseAgent):
    """Phase 2: Outline → Beat Sheet. Mid model (13B)."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.MID)
        prompt = """
You are a scene architect. Given a chapter outline, create a detailed beat sheet.

CHAPTER: {{ chapter_num }}
CHAPTER TITLE: {{ chapter_title | default('Untitled') }}
POV CHARACTER: {{ pov_character | default('protagonist') }}

OUTLINE CONTEXT:
{{ outline_json }}

PREVIOUS CHAPTER SUMMARY:
{{ previous_summary | default('None') }}

Create 3-5 beats for this chapter. Each beat should advance plot or character.

OUTPUT JSON matching this schema:
{
  "chapter_num": integer,
  "chapter_title": "string",
  "beats": [
    {
      "id": "b{number}",
      "scene_num": integer,
      "beat_num": integer,
      "description": "string - what happens in this beat",
      "characters": ["character_name"],
      "emotion": "string - dominant emotion",
      "pov": "string",
      "setting": "string - location",
      "word_count_target": integer,
      "completed": true
    }
  ],
  "total_word_target": integer,
  "pov_character": "string"
}
"""
        super().__init__(config, prompt, retry_budget=3)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Generate beat sheet for chapter."""
        try:
            chapter_num = context.chapter_num
            outline = context.metadata.get('outline', {})
            pov = context.metadata.get('pov_character', 'protagonist')
            
            # Get previous chapter summary from episodic memory
            prev_summary = ""
            if self._episodic:
                episodes = self._episodic.get_episodes_for_chapter(
                    context.project_id, chapter_num - 1
                )
                if episodes:
                    prev_summary = episodes[-1].summary
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                chapter_title=outline.get('title', f'Chapter {chapter_num}'),
                pov_character=pov,
                outline_json=json.dumps(outline, indent=2),
                previous_summary=prev_summary
            )
            
            logger.info("Architect executing", chapter=chapter_num)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are a scene architect for fiction writing. Create structured beat sheets. Output valid JSON only.",
                response_format={"type": "json_object"}
            )
            
            data = json.loads(result['content'])
            beatsheet = BeatSheet(**data)
            
            return AgentResult(
                success=True,
                output=beatsheet.model_dump(),
                tokens_used=result['tokens'],
                latency_ms=0
            )
            
        except Exception as e:
            logger.error("Architect failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
