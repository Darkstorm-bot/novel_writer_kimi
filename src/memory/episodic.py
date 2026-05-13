import json
import os
from typing import List, Dict, Optional
from datetime import datetime
from src.models.schemas import Episode
import structlog

logger = structlog.get_logger()

class EpisodicMemory:
    """Structured episode summaries for fact-checking."""
    
    def __init__(self, base_path: str = "data/projects"):
        self.base_path = base_path
    
    def _get_path(self, project_id: str) -> str:
        path = os.path.join(self.base_path, project_id, "memory", "episodes.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path
    
    def _load(self, project_id: str) -> List[Episode]:
        path = self._get_path(project_id)
        if not os.path.exists(path):
            return []
        try:
            with open(path, 'r') as f:
                data = json.load(f)
                return [Episode(**ep) for ep in data.get('episodes', [])]
        except Exception as e:
            logger.error("Failed to load episodes", error=str(e))
            return []
    
    def _save(self, project_id: str, episodes: List[Episode]):
        path = self._get_path(project_id)
        data = {
            'project_id': project_id,
            'episode_count': len(episodes),
            'last_updated': datetime.utcnow().isoformat(),
            'episodes': [ep.model_dump() for ep in episodes]
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def add_episode(self, project_id: str, episode: Episode):
        """Add a new episode."""
        episodes = self._load(project_id)
        episodes.append(episode)
        self._save(project_id, episodes)
        logger.info("Episode added", 
                   project=project_id,
                   chapter=episode.chapter_num,
                   scene=episode.scene_num)
    
    def get_episodes_for_chapter(self, project_id: str, chapter_num: int) -> List[Episode]:
        """Get all episodes up to given chapter."""
        episodes = self._load(project_id)
        return [ep for ep in episodes if ep.chapter_num <= chapter_num]
    
    def get_episodes_with_character(self, project_id: str, character: str) -> List[Episode]:
        """Get episodes featuring a character."""
        episodes = self._load(project_id)
        return [ep for ep in episodes if character in ep.characters_present]
    
    def get_fact_index(self, project_id: str) -> Dict[str, List[str]]:
        """Build inverted index of facts to episode IDs."""
        episodes = self._load(project_id)
        index: Dict[str, List[str]] = {}
        for ep in episodes:
            for fact in ep.key_facts:
                words = fact.lower().split()
                for word in words:
                    if len(word) > 3:
                        index.setdefault(word, []).append(ep.id)
        return index
    
    def update_episode(self, project_id: str, episode_id: str, **updates):
        """Update existing episode fields."""
        episodes = self._load(project_id)
        for ep in episodes:
            if ep.id == episode_id:
                for key, val in updates.items():
                    if hasattr(ep, key):
                        setattr(ep, key, val)
                ep.timestamp = datetime.utcnow()
                break
        self._save(project_id, episodes)
