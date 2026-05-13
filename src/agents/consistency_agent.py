from src.agents.base import BaseAgent
from src.models.schemas import ChapterContext, AgentResult, ModelConfig, ModelTier, ConsistencyReport, ConsistencyError
from src.models.inference import LLMInference
from src.models.router import ModelRouter
from jinja2 import Template
import json
import structlog

logger = structlog.get_logger()

class ConsistencyAgent(BaseAgent):
    """Phase 7: Lore/character audit. Fast (7B) + Vector DB."""
    
    def __init__(self, model_router: ModelRouter):
        config = model_router.get_model(ModelTier.FAST)
        prompt = """
You are a consistency checker. Verify the chapter against established lore and character states.

CHAPTER: {{ chapter_num }}

CHAPTER TEXT:
{{ prose }}

ESTABLISHED LORE:
{{ lore }}

CHARACTER STATES (from previous chapters):
{{ character_states_json }}

PREVIOUS EPISODES:
{{ episodes_json }}

CHECK FOR:
1. Character facts contradictions (known_facts violated)
2. Belief inconsistencies (character acts against established beliefs)
3. Relationship inconsistencies (trust levels don't match behavior)
4. Timeline errors
5. Lore violations (world rules broken)
6. Voice drift (character speaks out of character)

OUTPUT JSON:
{
  "chapter_num": integer,
  "errors": [
    {
      "type": "lore|character|timeline|relationship",
      "description": "string",
      "chapter_ref": "string",
      "severity": "critical|major|minor",
      "fixable": boolean,
      "suggested_fix": "string"
    }
  ],
  "passes": boolean,
  "character_states_delta": {
    "character_name": {"add_fact": "string", "set_emotion": "string", "update_relationship": {...}}
  }
}

Mark fixable=true for errors that can be fixed by simple text edits.
Mark fixable=false for fundamental plot/character problems.
"""
        super().__init__(config, prompt, retry_budget=2)
        self.router = model_router
        self.inference = LLMInference()
    
    async def execute(self, context: ChapterContext) -> AgentResult:
        """Audit chapter for consistency."""
        try:
            chapter_num = context.chapter_num
            draft = context.metadata.get('draft', {})
            prose = draft.get('prose', '')
            
            # Get character states
            char_states = {}
            if self._character_manager:
                char_states = self._character_manager.get_all_states(context.project_id)
            
            # Get episodes
            episodes = []
            if self._episodic:
                episodes = self._episodic.get_episodes_for_chapter(context.project_id, chapter_num)
            
            # Get lore from YAML backend
            lore = ""
            # Would load from yaml_backend
            
            template = Template(self.prompt_template)
            prompt = template.render(
                chapter_num=chapter_num,
                prose=prose[:8000] + "..." if len(prose) > 8000 else prose,
                lore=lore,
                character_states_json=json.dumps({name: state.model_dump() for name, state in char_states.items()}, indent=2),
                episodes_json=json.dumps([ep.model_dump() for ep in episodes[-5:]], indent=2)
            )
            
            logger.info("ConsistencyAgent executing", chapter=chapter_num)
            
            result = await self.inference.generate(
                config=self.model_config,
                prompt=prompt,
                system_prompt="You are a fact-checker for fiction. Catch inconsistencies. Output valid JSON.",
                response_format={"type": "json_object"}
            )
            
            data = json.loads(result['content'])
            report = ConsistencyReport(**data)
            
            return AgentResult(
                success=True,
                output=report.model_dump(),
                tokens_used=result['tokens'],
                latency_ms=0
            )
            
        except Exception as e:
            logger.error("ConsistencyAgent failed", error=str(e))
            return AgentResult(success=False, error_message=str(e))
