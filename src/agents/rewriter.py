from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, RewritePlan
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class Rewriter(BaseAgent):
    """Phase 5: Targeted rewrite based on critique. Large model (70B/Claude)."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.LARGE)
        prompt = """
You are a rewrite specialist. Fix the tagged issues while preserving strengths.

CHAPTER: {{ chapter_num }}
REWRITE ATTEMPT: {{ attempt_num }}

ORIGINAL DRAFT:
{{ prose }}

CRITIQUE ISSUES TO FIX:
{{ issues_json }}

PRESERVE THESE STRENGTHS:
{{ strengths }}

TARGET BEATS (must still cover):
{{ beats_json }}

REWRITE PLAN:
{{ plan_json }}

INSTRUCTIONS:
- Only rewrite sections with issues
- Preserve good prose exactly
- Address every critical and major issue
- Maintain word count within 20% of original
- Keep the same POV and tense

OUTPUT JSON:
{
  "chapter_num": integer,
  "version": "v00{{ attempt_num + 1 }}",
  "prose": "string - rewritten chapter",
  "word_count": integer,
  "changes_made": ["string - list of changes"],
  "scenes": [{"scene_num": integer, "beats_covered": ["beat_id"]}],
  "metadata": {"rewrite": true, "attempt": integer, "target_issues": ["string"]}
}
"""
        super().__init__(config, prompt, retry_budget=3, timeout_seconds=180)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Rewrite draft targeting critique issues."""
        try:
            draft = context.metadata.get('draft', {})
            critique = context.metadata.get('critique', {})
            beatsheet = context.metadata.get('beatsheet', {})
            chapter_num = context.chapter_num
            attempt = context.rewrite_attempts + 1
            
            # Build rewrite plan from critique
            issues = critique.get('issues', [])
            critical_major = [i for i in issues if i.get('severity') in ['critical', 'major']]
            
            plan = RewritePlan(
                target_issues=[i.get('category', 'general') for i in critical_major],
                focus_areas=list(set(i.get('location', '') for i in critical_major)),
                preserve_sections=[]
            )
            
            # Get strengths to preserve
            strengths = critique.get('strengths', [])
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                attempt_num=attempt,
                prose=draft.get('prose', ''),
                issues_json=json.dumps(critical_major, indent=2),
                strengths='\n'.join(f'- {s}' for s in strengths),
                beats_json=json.dumps(beatsheet.get('beats', []), indent=2),
                plan_json=json.dumps(plan.model_dump(), indent=2)
            )
            
            logger.info("Rewriter executing", chapter=chapter_num, attempt=attempt)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are an expert fiction editor. Make precise, targeted rewrites. Preserve good writing. Output valid JSON.",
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
            logger.error("Rewriter failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
