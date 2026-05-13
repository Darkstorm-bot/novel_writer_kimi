from typing import Optional, Dict, Any, List
import asyncio
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential
from src.models.schemas import ModelConfig
import json

logger = structlog.get_logger()

class LLMInference:
    """Unified LLM inference via LiteLLM with fallback support."""
    
    def __init__(self):
        self._litellm_available = False
        try:
            import litellm
            litellm.set_verbose = False
            self._litellm_available = True
        except ImportError:
            logger.warning("LiteLLM not available, using mock responses")
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def generate(self, 
                      config: ModelConfig,
                      prompt: str,
                      system_prompt: Optional[str] = None,
                      response_format: Optional[Dict] = None) -> Dict[str, Any]:
        """Generate text from LLM."""
        if not self._litellm_available:
            return self._mock_generate(config, prompt)
        
        try:
            import litellm
            
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            # Build completion kwargs
            kwargs = {
                "model": f"{config.provider}/{config.model_id}" if config.provider != 'local' else config.model_id,
                "messages": messages,
                "temperature": config.temperature,
                "max_tokens": config.max_tokens,
                "timeout": config.timeout_seconds,
            }
            
            if response_format:
                kwargs["response_format"] = response_format
            
            response = await litellm.acompletion(**kwargs)
            
            content = response.choices[0].message.content
            usage = response.usage
            
            return {
                "content": content,
                "tokens": usage.total_tokens if usage else 0,
                "model": config.model_id,
                "success": True
            }
            
        except Exception as e:
            logger.error("LLM generation failed", 
                        model=config.model_id,
                        error=str(e))
            raise
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=30))
    async def embed(self, texts: List[str], model: str = "sentence-transformers/all-MiniLM-L6-v2") -> List[List[float]]:
        """Generate embeddings."""
        try:
            import litellm
            response = await litellm.aembedding(
                model=f"local/{model}",
                input=texts
            )
            return [item["embedding"] for item in response["data"]]
        except Exception as e:
            logger.error("Embedding failed", error=str(e))
            # Fallback: return zero vectors
            return [[0.0] * 384 for _ in texts]
    
    def _mock_generate(self, config: ModelConfig, prompt: str) -> Dict[str, Any]:
        """Mock response for testing without LLM."""
        logger.info("Using mock LLM response", model=config.model_id)
        
        # Extract intent from prompt
        prompt_lower = prompt.lower()
        
        if "outline" in prompt_lower:
            return {
                "content": json.dumps({
                    "title": "The Mystery of the Forgotten Key",
                    "genre": "Mystery",
                    "themes": ["justice", "redemption"],
                    "total_chapters": 10,
                    "estimated_word_count": 80000,
                    "synopsis": "A detective uncovers a conspiracy...",
                    "act_structure": {"act_1": "Setup", "act_2": "Confrontation", "act_3": "Resolution"},
                    "character_arcs": {"detective": ["cynical", "hopeful", "resolved"]},
                    "world_building_notes": "Set in 1950s London"
                }),
                "tokens": 200,
                "model": config.model_id,
                "success": True
            }
        elif "beat" in prompt_lower or "scene" in prompt_lower:
            return {
                "content": json.dumps({
                    "chapter_num": 1,
                    "chapter_title": "The Discovery",
                    "beats": [
                        {"id": "b1", "scene_num": 1, "beat_num": 1, "description": "Detective finds the body", "characters": ["detective"], "emotion": "shock", "completed": True},
                        {"id": "b2", "scene_num": 1, "beat_num": 2, "description": "First clues discovered", "characters": ["detective", "partner"], "emotion": "curiosity", "completed": True}
                    ],
                    "total_word_target": 3000,
                    "pov_character": "detective"
                }),
                "tokens": 300,
                "model": config.model_id,
                "success": True
            }
        elif "draft" in prompt_lower or "write" in prompt_lower or "prose" in prompt_lower:
            return {
                "content": json.dumps({
                    "chapter_num": 1,
                    "version": "v001",
                    "prose": "The rain fell heavily on the cobblestone streets of London as Detective Inspector Thorne approached the old warehouse. The body had been discovered by a night watchman just after midnight, and the scene was still fresh.\n\nThorne pulled his coat tighter against the wind. The victim was a middle-aged man, well-dressed, with no obvious wounds. But something about the way he was positioned suggested this was no ordinary death.\n\n'What do we know?' Thorne asked his partner, Detective Sergeant Miller.\n\n'Male, approximately forty-five years old. No identification. But look at this.' Miller pointed to the victim's hand. Clutched tightly in his fingers was a small brass key, intricately designed and clearly old.\n\nThorne knelt down, examining the key without touching it. 'This doesn't belong to this warehouse. And look at his shoes - handmade Italian leather. Our victim wasn't a vagrant.'\n\nMiller nodded, making notes. 'I've called the coroner. Should be here within the hour.'\n\nAs Thorne stood, he noticed something else - a faint smell, almost chemical. He leaned closer to the victim's lips. Almonds. The unmistakable scent of cyanide.\n\n'This is murder, Miller. And whoever did it wanted us to find this key.'",
                    "word_count": 215,
                    "scenes": [{"scene_num": 1, "beats_covered": ["b1", "b2"]}],
                    "metadata": {"tone": "noir", "pov": "third_limited"}
                }),
                "tokens": 500,
                "model": config.model_id,
                "success": True
            }
        elif "critique" in prompt_lower or "score" in prompt_lower:
            return {
                "content": json.dumps({
                    "chapter_num": 1,
                    "version": "v001",
                    "score": 7.5,
                    "issues": [
                        {"category": "prose", "severity": "minor", "location": "scene_1", "description": "Some sentences could be tighter", "suggestion": "Trim adjectives in paragraph 3"}
                    ],
                    "strengths": ["Strong atmosphere", "Good dialogue"],
                    "summary": "Solid draft with minor prose issues",
                    "passes_threshold": True
                }),
                "tokens": 250,
                "model": config.model_id,
                "success": True
            }
        elif "polish" in prompt_lower:
            return {
                "content": json.dumps({
                    "chapter_num": 1,
                    "version": "polished",
                    "prose": "The rain hammered the cobblestones as DI Thorne approached the warehouse. The body lay where the night watchman had found it just after midnight.\n\nThorne pulled his coat tight. The victim - middle-aged, well-dressed, no visible wounds - was positioned with deliberate care.\n\n'What do we know?' he asked DS Miller.\n\n'Forty-five, no ID. But look.' Miller pointed to the victim's hand. A brass key, old and ornate, was clutched in dead fingers.\n\nThorne knelt, examining without touching. 'Wrong shoes for this neighbourhood. Italian leather, handmade.'\n\n'Coroner en route.'\n\nThorne caught a scent. Almonds. Cyanide.\n\n'Murder. They left us the key.'",
                    "word_count": 115,
                    "metadata": {"polished": True}
                }),
                "tokens": 400,
                "model": config.model_id,
                "success": True
            }
        elif "consistency" in prompt_lower:
            return {
                "content": json.dumps({
                    "chapter_num": 1,
                    "errors": [],
                    "passes": True,
                    "character_states_delta": {}
                }),
                "tokens": 100,
                "model": config.model_id,
                "success": True
            }
        elif "rewrite" in prompt_lower:
            return {
                "content": json.dumps({
                    "chapter_num": 1,
                    "version": "v002",
                    "prose": "[REWRITTEN CONTENT] The rain battered the London cobblestones...",
                    "word_count": 180,
                    "scenes": [{"scene_num": 1, "beats_covered": ["b1", "b2"]}],
                    "metadata": {"rewrite": True, "target_issues": ["dialogue_fix"]}
                }),
                "tokens": 450,
                "model": config.model_id,
                "success": True
            }
        elif "memory" in prompt_lower or "character state" in prompt_lower or "extract" in prompt_lower:
            return {
                "content": json.dumps({
                    "character_deltas": {
                        "detective": {"add_fact": "victim had cyanide poisoning", "update_relationship": {"character": "partner", "trust": 0.9, "last_interaction": "ch1_scene1"}}
                    },
                    "new_episodes": [
                        {"id": "ep1", "chapter_num": 1, "scene_num": 1, "summary": "Detective discovers body with brass key", "characters_present": ["detective", "partner"], "key_facts": ["victim had cyanide", "brass key found"]}
                    ]
                }),
                "tokens": 200,
                "model": config.model_id,
                "success": True
            }
        else:
            return {
                "content": json.dumps({"status": "completed", "message": "Task done"}),
                "tokens": 50,
                "model": config.model_id,
                "success": True
            }
