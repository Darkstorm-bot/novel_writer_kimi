import os
import yaml
from typing import Dict, Any, Optional

class YamlBackend:
    """YAML file backend for working memory."""
    
    def __init__(self, base_path: str = "data/projects"):
        self.base_path = base_path
    
    def _get_path(self, project_id: str, filename: str) -> str:
        path = os.path.join(self.base_path, project_id, filename)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path
    
    def load(self, project_id: str, filename: str) -> Optional[Dict[str, Any]]:
        path = self._get_path(project_id, filename)
        if not os.path.exists(path):
            return None
        with open(path, 'r') as f:
            return yaml.safe_load(f)
    
    def save(self, project_id: str, filename: str, data: Dict[str, Any]):
        path = self._get_path(project_id, filename)
        with open(path, 'w') as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)
    
    def update(self, project_id: str, filename: str, updates: Dict[str, Any]):
        data = self.load(project_id, filename) or {}
        data.update(updates)
        self.save(project_id, filename, data)
