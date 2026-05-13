from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional, Any
import asyncio
import json
import os
from datetime import datetime

from src.models.schemas import ProjectMeta, ChapterContext, State, ExportFormat
from src.state_machine.transitions import PipelineOrchestrator
from src.memory.vector_store import VectorStore
from src.memory.character_state import CharacterStateManager
from src.models.versions import VersionManager

app = FastAPI(
    title="Narrative Nexus V4.0",
    description="Hierarchical Multi-Agent Novel Writing System",
    version="4.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Active connections
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}
    
    async def connect(self, project_id: str, websocket: WebSocket):
        await websocket.accept()
        if project_id not in self.active_connections:
            self.active_connections[project_id] = []
        self.active_connections[project_id].append(websocket)
    
    def disconnect(self, project_id: str, websocket: WebSocket):
        if project_id in self.active_connections:
            self.active_connections[project_id].remove(websocket)
    
    async def broadcast(self, project_id: str, message: Dict):
        if project_id in self.active_connections:
            for conn in self.active_connections[project_id]:
                try:
                    await conn.send_json(message)
                except:
                    pass

manager = ConnectionManager()
orchestrators: Dict[str, PipelineOrchestrator] = {}

# Request/Response Models
class CreateProjectRequest(BaseModel):
    title: str
    genre: str = "Mystery"
    total_chapters: int = 10
    concept: str
    config: Dict[str, Any] = {}

class ChapterRequest(BaseModel):
    chapter_num: int
    concept: Optional[str] = None
    outline: Optional[Dict] = None
    beatsheet: Optional[Dict] = None

class HumanGateRequest(BaseModel):
    approved: bool
    notes: str = ""

class MemoryQueryRequest(BaseModel):
    query: str
    n_results: int = 5

class CharacterUpdateRequest(BaseModel):
    name: str
    updates: Dict[str, Any]

# Projects
@app.post("/projects")
async def create_project(req: CreateProjectRequest):
    project_id = f"proj_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    
    os.makedirs(f"data/projects/{project_id}/chapters", exist_ok=True)
    os.makedirs(f"data/projects/{project_id}/memory", exist_ok=True)
    os.makedirs(f"data/projects/{project_id}/export", exist_ok=True)
    
    meta = ProjectMeta(
        project_id=project_id,
        title=req.title,
        genre=req.genre,
        total_chapters=req.total_chapters,
        config=req.config
    )
    
    with open(f"data/projects/{project_id}/meta.yaml", 'w') as f:
        import yaml
        yaml.dump(meta.model_dump(), f)
    
    # Init orchestrator
    orchestrators[project_id] = PipelineOrchestrator(project_id)
    
    return {"project_id": project_id, "meta": meta.model_dump()}

@app.get("/projects")
async def list_projects():
    projects = []
    base = "data/projects"
    if os.path.exists(base):
        for pid in os.listdir(base):
            meta_path = f"{base}/{pid}/meta.yaml"
            if os.path.exists(meta_path):
                import yaml
                with open(meta_path, 'r') as f:
                    projects.append(yaml.safe_load(f))
    return {"projects": projects}

@app.get("/projects/{project_id}/state")
async def get_project_state(project_id: str):
    # Load latest state
    state_path = f"data/projects/{project_id}/state.json"
    if os.path.exists(state_path):
        with open(state_path, 'r') as f:
            return json.load(f)
    return {"state": State.IDLE.value, "current_chapter": 0}

# Chapters
@app.post("/projects/{project_id}/chapters")
async def create_chapter(project_id: str, req: ChapterRequest, background_tasks: BackgroundTasks):
    if project_id not in orchestrators:
        orchestrators[project_id] = PipelineOrchestrator(project_id)
    
    orchestrator = orchestrators[project_id]
    
    # Set up progress streaming
    async def on_progress(pid, chapter, state, data):
        await manager.broadcast(pid, {
            "type": "progress",
            "chapter": chapter,
            "state": state,
            "data": data,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    orchestrator.on_progress(on_progress)
    
    # Run in background
    async def run():
        context = await orchestrator.run_chapter(
            chapter_num=req.chapter_num,
            concept=req.concept or "",
            outline=req.outline,
            beatsheet=req.beatsheet
        )
        # Save state
        state_path = f"data/projects/{project_id}/state.json"
        with open(state_path, 'w') as f:
            json.dump({
                "state": context.current_state.value,
                "chapter": req.chapter_num,
                "version": context.version,
                "critic_score": context.critic_score,
                "rewrite_attempts": context.rewrite_attempts
            }, f)
    
    background_tasks.add_task(run)
    
    return {
        "project_id": project_id,
        "chapter_num": req.chapter_num,
        "status": "started",
        "websocket": f"/projects/{project_id}/stream"
    }

@app.get("/projects/{project_id}/chapters/{chapter_num}")
async def get_chapter_versions(project_id: str, chapter_num: int):
    vm = VersionManager()
    versions = vm.load_versions(project_id, chapter_num)
    return {
        "chapter_num": chapter_num,
        "versions": [v.model_dump() for v in versions.versions],
        "active_version": versions.active_version
    }

@app.get("/projects/{project_id}/chapters/{chapter_num}/content")
async def get_chapter_content(project_id: str, chapter_num: int, version: Optional[str] = None):
    vm = VersionManager()
    if version:
        ver = vm.get_version(project_id, chapter_num, version)
    else:
        ver = vm.get_active_version(project_id, chapter_num)
    
    if not ver:
        raise HTTPException(status_code=404, detail="Version not found")
    
    return {
        "version_id": ver.version_id,
        "phase": ver.phase,
        "content": ver.content,
        "word_count": ver.word_count,
        "critic_score": ver.critic_score
    }

@app.get("/projects/{project_id}/chapters/{chapter_num}/diff")
async def get_chapter_diff(project_id: str, chapter_num: int, v1: str, v2: str):
    vm = VersionManager()
    diff = vm.get_diff(project_id, chapter_num, v1, v2)
    return diff

# Human Gate
@app.post("/projects/{project_id}/chapters/{chapter_num}/approve")
async def approve_chapter(project_id: str, chapter_num: int, req: HumanGateRequest):
    # Would transition state machine
    return {"status": "approved", "notes": req.notes}

@app.post("/projects/{project_id}/chapters/{chapter_num}/reject")
async def reject_chapter(project_id: str, chapter_num: int, req: HumanGateRequest):
    return {"status": "rejected", "notes": req.notes}

# WebSocket
@app.websocket("/projects/{project_id}/stream")
async def websocket_stream(project_id: str, websocket: WebSocket):
    await manager.connect(project_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle client messages if needed
            await websocket.send_json({"type": "ack", "received": data})
    except WebSocketDisconnect:
        manager.disconnect(project_id, websocket)

# Export
@app.post("/projects/{project_id}/export")
async def export_project(project_id: str, fmt: ExportFormat = ExportFormat.MARKDOWN):
    # Would iterate all chapters and export
    return {"status": "exported", "format": fmt.value, "path": f"data/projects/{project_id}/export"}

# Memory
@app.post("/memory/query")
async def query_memory(req: MemoryQueryRequest):
    vs = VectorStore()
    # Query across all projects or specific
    return {"results": []}

@app.get("/projects/{project_id}/memory/query")
async def query_project_memory(project_id: str, query: str, n: int = 5):
    vs = VectorStore()
    results = vs.query(project_id, query, n_results=n)
    return results

@app.put("/projects/{project_id}/memory/characters/{name}")
async def update_character(project_id: str, name: str, req: CharacterUpdateRequest):
    cm = CharacterStateManager()
    cm.update_state(project_id, name, **req.updates)
    state = cm.get_state(project_id, name)
    return {"character": state.model_dump() if state else None}

@app.get("/projects/{project_id}/memory/characters")
async def list_characters(project_id: str):
    cm = CharacterStateManager()
    states = cm.get_all_states(project_id)
    return {"characters": {name: state.model_dump() for name, state in states.items()}}

# Health
@app.get("/health")
async def health():
    return {"status": "ok", "version": "4.0.0"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
