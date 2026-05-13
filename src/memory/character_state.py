import json
import os
from typing import Dict, Optional, List
from src.models.schemas import CharacterState, CharacterRelationship
import structlog

logger = structlog.get_logger()

class CharacterStateManager:
    """Dynamic character state tracking."""
    
    def __init__(self, base_path: str = "data/projects"):
        self.base_path = base_path
    
    def _get_path(self, project_id: str) -> str:
        path = os.path.join(self.base_path, project_id, "memory", "characters.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path
    
    def load_states(self, project_id: str) -> Dict[str, CharacterState]:
        """Load all character states for project."""
        path = self._get_path(project_id)
        if not os.path.exists(path):
            return {}
        try:
            with open(path, 'r') as f:
                data = json.load(f)
                return {
                    name: CharacterState(**state) 
                    for name, state in data.get('characters', {}).items()
                }
        except Exception as e:
            logger.error("Failed to load character states", error=str(e))
            return {}
    
    def save_states(self, project_id: str, states: Dict[str, CharacterState]):
        """Save all character states."""
        path = self._get_path(project_id)
        data = {
            'project_id': project_id,
            'character_count': len(states),
            'characters': {name: state.model_dump() for name, state in states.items()}
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def get_state(self, project_id: str, character: str) -> Optional[CharacterState]:
        """Get single character state."""
        states = self.load_states(project_id)
        return states.get(character)
    
    def update_state(self, project_id: str, character: str, **updates):
        """Update character state fields."""
        states = self.load_states(project_id)
        if character not in states:
            states[character] = CharacterState(name=character)
        
        state = states[character]
        for key, val in updates.items():
            if key == 'add_fact':
                if val not in state.known_facts:
                    state.known_facts.append(val)
            elif key == 'add_belief':
                if val not in state.beliefs:
                    state.beliefs.append(val)
            elif key == 'set_emotion':
                state.emotional_state = val
            elif key == 'update_relationship':
                # val = {character: str, trust: float, last_interaction: str}
                rel_data = val
                rel_char = rel_data.get('character')
                if rel_char:
                    state.relationships[rel_char] = CharacterRelationship(
                        trust=rel_data.get('trust', 0.5),
                        last_interaction=rel_data.get('last_interaction')
                    )
            elif hasattr(state, key):
                setattr(state, key, val)
        
        self.save_states(project_id, states)
        logger.info("Character state updated", project=project_id, character=character)
    
    def add_character(self, project_id: str, state: CharacterState):
        """Add new character."""
        states = self.load_states(project_id)
        states[state.name] = state
        self.save_states(project_id, states)
    
    def get_all_states(self, project_id: str) -> Dict[str, CharacterState]:
        """Get all character states."""
        return self.load_states(project_id)
    
    def apply_deltas(self, project_id: str, deltas: Dict[str, Dict]):
        """Apply state deltas extracted by MemoryAgent."""
        for char_name, delta in deltas.items():
            self.update_state(project_id, char_name, **delta)
