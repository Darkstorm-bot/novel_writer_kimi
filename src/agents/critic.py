from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, CritiqueReport, CritiqueIssue
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class Critic(BaseAgent):
    """Phase 4: Draft critique (scoring 0-10, tagged issues). Mid model (13B)."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.MID)
        prompt = """
You are a literary critic. Evaluate this chapter draft against the beat sheet.

CHAPTER: {{ chapter_num }}

BEAT SHEET (what should happen):
{{ beat_sheet_json }}

DRAFT:
{{ prose }}

Evaluate on these criteria (each 0-10):
1. Plot adherence - does prose follow beats?
2. Character voice consistency 
3. Dialogue quality
4. Pacing and tension
5. Prose quality (show don't tell, imagery)
6. Emotional resonance
7. Scene structure
8. Grammar/mechanics

OUTPUT JSON:
{
  "chapter_num": integer,
  "version": "string",
  "score": float,
  "issues": [
    {
      "category": "dialogue|pacing|character|plot|prose|consistency",
      "severity": "critical|major|minor",
      "location": "string",
      "description": "string",
      "suggestion": "string"
    }
  ],
  "strengths": ["string"],
  "summary": "string",
  "passes_threshold": boolean
}

Score >= 7.0 passes. Be precise about locations and actionable suggestions.
"""
        super().__init__(config, prompt, retry_budget=2)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Critique draft and assign score."""
        try:
            draft = context.metadata.get('draft', {})
            beatsheet = context.metadata.get('beatsheet', {})
            chapter_num = context.chapter_num
            
            # Truncate prose if too long (critic doesn't need full text)
            prose = draft.get('prose', '')
            if len(prose) > 8000:
                prose = prose[:8000] + "... [truncated]"
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                beat_sheet_json=json.dumps(beatsheet, indent=2),
                prose=prose
            )
            
            logger.info("Critic executing", chapter=chapter_num)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are a professional literary critic. Score fairly but rigorously. Score 7+ means publishable quality. Output valid JSON.",
                response_format={"type": "json_object"}
            )
            
            data = json.loads(result['content'])
            report = CritiqueReport(**data)
            
            return AgentResult(
                success=True,
                output=report.model_dump(),
                tokens_used=result['tokens'],
                latency_ms=0
            )
            
        except Exception as e:
            logger.error("Critic failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
