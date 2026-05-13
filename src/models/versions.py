import os
import json
from typing import Dict, Optional, Any, List
from src.models.schemas import VersionInfo, ChapterVersions
from src.models.chapter import ChapterVersion
from datetime import datetime
import structlog

logger = structlog.get_logger()

class VersionManager:
    """Git-style chapter versioning with diff support."""
    
    def __init__(self, base_path: str = "data/projects"):
        self.base_path = base_path
    
    def _get_versions_path(self, project_id: str, chapter_num: int) -> str:
        path = os.path.join(self.base_path, project_id, "chapters", str(chapter_num))
        os.makedirs(path, exist_ok=True)
        return os.path.join(path, "versions.json")
    
    def _get_content_path(self, project_id: str, chapter_num: int, version_id: str) -> str:
        path = os.path.join(self.base_path, project_id, "chapters", str(chapter_num))
        os.makedirs(path, exist_ok=True)
        return os.path.join(path, f"{version_id}.md")
    
    def load_versions(self, project_id: str, chapter_num: int) -> ChapterVersions:
        """Load version metadata."""
        path = self._get_versions_path(project_id, chapter_num)
        if not os.path.exists(path):
            return ChapterVersions(chapter_num=chapter_num)
        with open(path, 'r') as f:
            data = json.load(f)
            return ChapterVersions(**data)
    
    def save_versions(self, project_id: str, versions: ChapterVersions):
        """Save version metadata."""
        path = self._get_versions_path(project_id, versions.chapter_num)
        with open(path, 'w') as f:
            json.dump(versions.model_dump(), f, indent=2)
    
    def create_version(self, 
                      project_id: str, 
                      chapter_num: int,
                      content: str,
                      phase: str,
                      parent: Optional[str] = None,
                      tags: Optional[List[str]] = None,
                      critic_score: Optional[float] = None) -> ChapterVersion:
        """Create new version."""
        versions = self.load_versions(project_id, chapter_num)
        
        # Generate version ID
        next_num = len(versions.versions) + 1
        version_id = f"v{next_num:03d}"
        
        # Save content
        content_path = self._get_content_path(project_id, chapter_num, version_id)
        with open(content_path, 'w') as f:
            f.write(content)
        
        # Add to versions list
        version_info = VersionInfo(
            id=version_id,
            phase=phase,
            critic_score=critic_score,
            parent=parent,
            tags=tags or []
        )
        versions.versions.append(version_info)
        versions.active_version = version_id
        
        self.save_versions(project_id, versions)
        
        logger.info("Version created", 
                   project=project_id,
                   chapter=chapter_num,
                   version=version_id,
                   phase=phase)
        
        return ChapterVersion(
            version_id=version_id,
            chapter_num=chapter_num,
            phase=phase,
            content=content,
            critic_score=critic_score,
            parent_version=parent,
            tags=tags or []
        )
    
    def get_version(self, project_id: str, chapter_num: int, version_id: str) -> Optional[ChapterVersion]:
        """Get specific version with content."""
        versions = self.load_versions(project_id, chapter_num)
        version_info = next((v for v in versions.versions if v.id == version_id), None)
        if not version_info:
            return None
        
        content_path = self._get_content_path(project_id, chapter_num, version_id)
        if not os.path.exists(content_path):
            return None
        
        with open(content_path, 'r') as f:
            content = f.read()
        
        return ChapterVersion(
            version_id=version_id,
            chapter_num=chapter_num,
            phase=version_info.phase,
            content=content,
            critic_score=version_info.critic_score,
            parent_version=version_info.parent,
            tags=version_info.tags,
            created_at=version_info.created_at
        )
    
    def get_active_version(self, project_id: str, chapter_num: int) -> Optional[ChapterVersion]:
        """Get currently active version."""
        versions = self.load_versions(project_id, chapter_num)
        if not versions.active_version:
            return None
        return self.get_version(project_id, chapter_num, versions.active_version)
    
    def set_active_version(self, project_id: str, chapter_num: int, version_id: str):
        """Switch active version."""
        versions = self.load_versions(project_id, chapter_num)
        if any(v.id == version_id for v in versions.versions):
            versions.active_version = version_id
            self.save_versions(project_id, versions)
            logger.info("Active version switched", version=version_id)
    
    def get_diff(self, project_id: str, chapter_num: int, v1: str, v2: str) -> Dict[str, Any]:
        """Generate diff between two versions."""
        ver1 = self.get_version(project_id, chapter_num, v1)
        ver2 = self.get_version(project_id, chapter_num, v2)
        
        if not ver1 or not ver2:
            return {"error": "Version not found"}
        
        try:
            import difflib
            diff = list(difflib.unified_diff(
                ver1.content.splitlines(),
                ver2.content.splitlines(),
                fromfile=v1,
                tofile=v2,
                lineterm=''
            ))
            return {
                "from": v1,
                "to": v2,
                "diff": diff,
                "added_lines": sum(1 for l in diff if l.startswith('+') and not l.startswith('+++')),
                "removed_lines": sum(1 for l in diff if l.startswith('-') and not l.startswith('---'))
            }
        except Exception as e:
            return {"error": str(e)}
