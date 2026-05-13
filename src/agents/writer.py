from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, DraftOutput
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class Writer(BaseAgent):
    """Phase 3: Beat Sheet → Draft v1. Large model (70B/Claude)."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.LARGE)
        prompt = """
You are a novelist writing prose. Write the chapter following the beat sheet exactly.

{% if chain_of_thought %}
First, identify the emotional arc across beats: {{ beat_emotions }}.
Then, recall character voices: {{ character_voices }}.
Finally, write prose that advances each beat while maintaining unique voices.
{% endif %}

CHAPTER {{ chapter_num }}: {{ chapter_title }}
POV: {{ pov_character }}
TARGET WORDS: {{ word_target }}

BEAT SHEET:
{{ beat_sheet_json }}

CHARACTER STATES:
{{ character_states }}

{% if exemplars %}
DIALOGUE EXEMPLARS:
{{ exemplars }}
{% endif %}

{% if memory_context %}
RELEVANT MEMORY:
{{ memory_context }}
{% endif %}

INSTRUCTIONS:
- Write in third-person limited POV
- Show don't tell for emotions
- Each beat should flow naturally into the next
- Include dialogue that reveals character
- End with a hook leading to next chapter

OUTPUT JSON:
{
  "chapter_num": integer,
  "version": "v001",
  "prose": "string - the full chapter text",
  "word_count": integer,
  "scenes": [{"scene_num": integer, "beats_covered": ["beat_id"]}],
  "metadata": {"tone": "string", "pov": "string"}
}
"""
        super().__init__(config, prompt, retry_budget=3, timeout_seconds=180)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Generate draft prose from beat sheet."""
        try:
            beatsheet = context.metadata.get('beatsheet', {})
            chapter_num = context.chapter_num
            
            # Get character states
            char_states = {}
            if self._character_manager:
                chars = self._character_manager.get_all_states(context.project_id)
                char_states = {name: state.voice_fingerprint for name, state in chars.items()}
            
            # Get exemplars
            exemplars = context.metadata.get('exemplars', '')
            
            # Get memory context
            memory = self.inject_memory(context)
            
            # Build beat emotions list
            beats = beatsheet.get('beats', [])
            emotions = [b.get('emotion', 'neutral') for b in beats]
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                chapter_title=beatsheet.get('chapter_title', f'Chapter {chapter_num}'),
                pov_character=beatsheet.get('pov_character', 'protagonist'),
                word_target=beatsheet.get('total_word_target', 3000),
                beat_sheet_json=json.dumps(beatsheet, indent=2),
                character_states=json.dumps(char_states, indent=2),
                exemplars=exemplars,
                memory_context=memory,
                chain_of_thought=True,
                beat_emotions=', '.join(emotions),
                character_voices=json.dumps(char_states, indent=2)
            )
            
            logger.info("Writer executing", chapter=chapter_num, beats=len(beats))
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are an award-winning novelist. Write compelling prose that follows the beat sheet precisely. Use unique voices for each character. Output valid JSON.",
                response_format={"type": "json_object"}
            )
            
            data = json.loads(result['content'])
            draft = DraftOutput(**data)
            
            return AgentResult(
                success=True,
                output=draft.model_dump(),
                tokens_used=result['tokens'],
                latency_ms=0
            )
            
        except Exception as e:
            logger.error("Writer failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
