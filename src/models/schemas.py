from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

class State(str, Enum):
    IDLE = "IDLE"
    PHASE_01_CONCEPT = "PHASE_01_CONCEPT"
    PHASE_02_OUTLINE = "PHASE_02_OUTLINE"
    PHASE_03_BEATSHEET = "PHASE_03_BEATSHEET"
    PHASE_04_DRAFT_V1 = "PHASE_04_DRAFT_V1"
    PHASE_05_CRITIQUE = "PHASE_05_CRITIQUE"
    PHASE_06_REWRITE = "PHASE_06_REWRITE"
    PHASE_07_POLISH = "PHASE_07_POLISH"
    PHASE_08_CONSISTENCY = "PHASE_08_CONSISTENCY"
    PHASE_09_EXPORT = "PHASE_09_EXPORT"
    PHASE_09_MEMORY = "PHASE_09_MEMORY"
    HUMAN_GATE = "HUMAN_GATE"
    ERROR = "ERROR"
    COMMITTED = "COMMITTED"

class Transition(str, Enum):
    project_init = "project_init"
    outline_schema_valid = "outline_schema_valid"
    beat_sheet_complete = "beat_sheet_complete"
    all_beats_approved = "all_beats_approved"
    auto = "auto"
    score_high = "score_high"
    score_low_retry = "score_low_retry"
    score_low_fail = "score_low_fail"
    consistency_pass = "consistency_pass"
    consistency_fail_patchable = "consistency_fail_patchable"
    consistency_fail_unfixable = "consistency_fail_unfixable"
    user_approve = "user_approve"
    user_reject = "user_reject"
    export_success = "export_success"

class ModelTier(str, Enum):
    FAST = "fast"      # 7B class
    MID = "mid"        # 13B class
    LARGE = "large"    # 70B/Claude class
    EMBEDDING = "embedding"

class ModelConfig(BaseModel):
    name: str
    tier: ModelTier
    provider: str  # "ollama", "openai", "anthropic"
    model_id: str
    temperature: float = 0.7
    max_tokens: int = 4096
    timeout_seconds: int = 120
    fallback: Optional[str] = None

class CharacterRelationship(BaseModel):
    trust: float = Field(ge=0.0, le=1.0)
    last_interaction: Optional[str] = None
    notes: str = ""

class CharacterState(BaseModel):
    name: str
    known_facts: List[str] = []
    beliefs: List[str] = []
    emotional_state: str = "neutral"
    relationships: Dict[str, CharacterRelationship] = {}
    voice_fingerprint: str = ""
    arc_stage: str = "introduction"

class Episode(BaseModel):
    id: str
    chapter_num: int
    scene_num: int
    summary: str
    characters_present: List[str] = []
    key_facts: List[str] = []
    emotional_tone: str = ""
    location: str = ""
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class Beat(BaseModel):
    id: str
    scene_num: int
    beat_num: int
    description: str
    characters: List[str] = []
    emotion: str = "neutral"
    pov: Optional[str] = None
    setting: str = ""
    word_count_target: int = 500
    completed: bool = False

class OutlineSchema(BaseModel):
    title: str
    genre: str
    themes: List[str] = []
    total_chapters: int
    estimated_word_count: int
    synopsis: str
    act_structure: Dict[str, Any] = {}
    character_arcs: Dict[str, List[str]] = {}
    world_building_notes: str = ""

class BeatSheet(BaseModel):
    chapter_num: int
    chapter_title: str
    beats: List[Beat] = []
    total_word_target: int = 3000
    pov_character: Optional[str] = None

class DraftOutput(BaseModel):
    chapter_num: int
    version: str
    prose: str
    word_count: int
    scenes: List[Dict[str, Any]] = []
    metadata: Dict[str, Any] = {}

class CritiqueIssue(BaseModel):
    category: str  # "dialogue", "pacing", "character", "plot", "prose", "consistency"
    severity: str  # "critical", "major", "minor"
    location: str  # "scene_2", "line_45", etc.
    description: str
    suggestion: str = ""

class CritiqueReport(BaseModel):
    chapter_num: int
    version: str
    score: float = Field(ge=0.0, le=10.0)
    issues: List[CritiqueIssue] = []
    strengths: List[str] = []
    summary: str = ""
    passes_threshold: bool = False

class RewritePlan(BaseModel):
    target_issues: List[str] = []
    beats_to_regenerate: List[str] = []
    preserve_sections: List[str] = []
    focus_areas: List[str] = []

class ConsistencyError(BaseModel):
    type: str  # "lore", "character", "timeline", "relationship"
    description: str
    chapter_ref: str
    severity: str = "major"
    fixable: bool = True
    suggested_fix: str = ""

class ConsistencyReport(BaseModel):
    chapter_num: int
    errors: List[ConsistencyError] = []
    passes: bool = False
    character_states_delta: Dict[str, Any] = {}

class ChapterContext(BaseModel):
    project_id: str
    chapter_num: int
    current_state: State = State.IDLE
    version: int = 1
    critic_score: Optional[float] = None
    rewrite_attempts: int = 0
    consistency_errors: List[ConsistencyError] = []
    active_beats: List[Beat] = []
    memory_refs: List[str] = []
    user_notes: Optional[str] = None
    metadata: Dict[str, Any] = {}

class AgentResult(BaseModel):
    success: bool
    output: Optional[Any] = None
    context_update: Dict[str, Any] = {}
    error_message: Optional[str] = None
    tokens_used: int = 0
    latency_ms: int = 0

class ProjectMeta(BaseModel):
    project_id: str
    title: str
    genre: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    current_chapter: int = 0
    total_chapters: int = 10
    status: str = "active"
    config: Dict[str, Any] = {}

class Exemplar(BaseModel):
    id: str
    character: Optional[str] = None
    context: str = ""
    tone: str = ""
    source: str = ""
    text: str
    tags: List[str] = []

class VersionInfo(BaseModel):
    id: str
    phase: str
    critic_score: Optional[float] = None
    parent: Optional[str] = None
    tags: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ChapterVersions(BaseModel):
    chapter_num: int
    versions: List[VersionInfo] = []
    active_version: Optional[str] = None

class ExportFormat(str, Enum):
    MARKDOWN = "md"
    EPUB = "epub"
    PDF = "pdf"

class ExportResult(BaseModel):
    format: ExportFormat
    file_path: str
    success: bool
    file_size: int = 0
    error: Optional[str] = None

class MemoryQueryResult(BaseModel):
    query: str
    results: List[Dict[str, Any]] = []
    scores: List[float] = []

class FailureAction(BaseModel):
    action: str  # "retry", "fallback", "escalate", "abort"
    delay_seconds: int = 0
    fallback_model: Optional[str] = None
    simplified_prompt: bool = False
    message: str = ""
