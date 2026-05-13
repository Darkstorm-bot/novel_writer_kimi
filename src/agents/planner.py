from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, OutlineSchema
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class Planner(BaseAgent):
    """Phase 1: Concept → Outline. Fast model (7B)."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.FAST)
        prompt = """
You are a novel planning agent. Given a user concept, generate a structured outline.

USER CONCEPT: {{ concept }}
GENRE: {{ genre | default('Mystery') }}
TARGET CHAPTERS: {{ total_chapters | default(10) }}

OUTPUT a JSON object matching this schema:
{
  "title": "string",
  "genre": "string", 
  "themes": ["string"],
  "total_chapters": integer,
  "estimated_word_count": integer,
  "synopsis": "string - 2-3 paragraph summary",
  "act_structure": {
    "act_1": "string - setup description",
    "act_2": "string - confrontation description", 
    "act_3": "string - resolution description"
  },
  "character_arcs": {
    "character_name": ["arc_stage_1", "arc_stage_2", "arc_stage_3"]
  },
  "world_building_notes": "string - setting details"
}

Make the outline compelling with clear character arcs and a three-act structure.
"""
        super().__init__(config, prompt, retry_budget=3)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Generate outline from concept."""
        try:
            # Load project concept from metadata
            concept = context.metadata.get('concept', 'A mystery novel about a detective')
            genre = context.metadata.get('genre', 'Mystery')
            total = context.metadata.get('total_chapters', 10)
            
            # Render prompt
            template = Template(self.prompt_template)
            prompt = template.render(
                concept=concept,
                genre=genre,
                total_chapters=total
            )
            
            # Inject memory
            memory = self.inject_memory(context)
            if memory:
                prompt += f"\n\nPREVIOUS CONTEXT:\n{memory}"
            
            logger.info("Planner executing", project=context.project_id)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are a creative writing assistant that generates structured novel outlines. Always output valid JSON.",
                response_format={"type": "json_object"}
            )
            
            # Parse output
            content = result['content']
            data = json.loads(content)
            outline = OutlineSchema(**data)
            
            return AgentResult(
                success=True,
                output=outline.model_dump(),
                tokens_used=result['tokens'],
                latency_ms=0
            )
            
        except Exception as e:
            logger.error("Planner failed", error=str(e))
            return AgentResult(
                success=False,
                error_message=str(e),
                tokens_used=0
            )
