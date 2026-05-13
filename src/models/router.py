from typing import Dict, Optional, Any, List
import yaml
import os
from src.models.schemas import ModelConfig, ModelTier

class ModelRouter:
    """Routes LLM calls with fallback chains."""
    
    def __init__(self, config_path: str = "config/models.yaml"):
        self.config_path = config_path
        self.models: Dict[str, ModelConfig] = {}
        self._load_config()
    
    def _load_config(self):
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                data = yaml.safe_load(f)
                for name, cfg in data.get('models', {}).items():
                    self.models[name] = ModelConfig(name=name, **cfg)
        else:
            # Default configs
            self.models = {
                'fast_local': ModelConfig(
                    name='fast_local', tier=ModelTier.FAST,
                    provider='ollama', model_id='llama2:7b',
                    temperature=0.7, max_tokens=2048,
                    fallback='fast_api'
                ),
                'fast_api': ModelConfig(
                    name='fast_api', tier=ModelTier.FAST,
                    provider='openai', model_id='gpt-3.5-turbo',
                    temperature=0.7, max_tokens=2048
                ),
                'mid_local': ModelConfig(
                    name='mid_local', tier=ModelTier.MID,
                    provider='ollama', model_id='llama2:13b',
                    temperature=0.7, max_tokens=4096,
                    fallback='mid_api'
                ),
                'mid_api': ModelConfig(
                    name='mid_api', tier=ModelTier.MID,
                    provider='openai', model_id='gpt-4',
                    temperature=0.7, max_tokens=4096
                ),
                'large_local': ModelConfig(
                    name='large_local', tier=ModelTier.LARGE,
                    provider='ollama', model_id='llama2:70b',
                    temperature=0.8, max_tokens=4096,
                    fallback='large_api'
                ),
                'large_api': ModelConfig(
                    name='large_api', tier=ModelTier.LARGE,
                    provider='anthropic', model_id='claude-3-sonnet-20240229',
                    temperature=0.8, max_tokens=4096
                ),
                'embedding': ModelConfig(
                    name='embedding', tier=ModelTier.EMBEDDING,
                    provider='local', model_id='sentence-transformers/all-MiniLM-L6-v2',
                    temperature=0.0, max_tokens=512
                ),
            }
    
    def get_model(self, tier: ModelTier, prefer_local: bool = True) -> ModelConfig:
        """Get model config for tier with local preference."""
        suffix = '_local' if prefer_local else '_api'
        name = f"{tier.value}{suffix}"
        if name in self.models:
            return self.models[name]
        # Fallback: any model in tier
        for cfg in self.models.values():
            if cfg.tier == tier:
                return cfg
        raise ValueError(f"No model found for tier: {tier}")
    
    def get_fallback(self, config: ModelConfig) -> Optional[ModelConfig]:
        """Get fallback model config."""
        if config.fallback and config.fallback in self.models:
            return self.models[config.fallback]
        return None
