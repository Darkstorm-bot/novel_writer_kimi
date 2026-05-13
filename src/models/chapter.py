from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime

@dataclass
class ChapterVersion:
    """Represents a single version of a chapter."""
    version_id: str
    chapter_num: int
    phase: str
    content: str
    critic_score: Optional[float] = None
    parent_version: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def word_count(self) -> int:
        return len(self.content.split())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "version_id": self.version_id,
            "chapter_num": self.chapter_num,
            "phase": self.phase,
            "critic_score": self.critic_score,
            "parent_version": self.parent_version,
            "tags": self.tags,
            "created_at": self.created_at.isoformat(),
            "word_count": self.word_count,
            "metadata": self.metadata,
            "content_preview": self.content[:200] + "..." if len(self.content) > 200 else self.content
        }
