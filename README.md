# Narrative Nexus V4.0

**Hierarchical Multi-Agent Novel Writing System**

A production-grade 9-phase state machine for autonomous novel chapter generation with vector semantic memory, automated critique loops, character state tracking, and multi-format export.

## Architecture

```
┌─────────────────────────────────────────────┐
│  9-Phase State Machine                        │
│  IDLE → CONCEPT → OUTLINE → BEATSHEET →     │
│  DRAFT → CRITIQUE → [REWRITE] → POLISH →    │
│  CONSISTENCY → HUMAN_GATE → EXPORT → COMMITTED│
└─────────────────────────────────────────────┘
```

### Agents
| Phase | Agent | Model Tier | Purpose |
|-------|-------|-----------|---------|
| 1 | Planner | Fast (7B) | Concept → Outline |
| 2 | Architect | Mid (13B) | Outline → Beat Sheet |
| 3 | Writer | Large (70B) | Beat Sheet → Draft |
| 4 | Critic | Mid (13B) | Score 0-10, tag issues |
| 5 | Rewriter | Large (70B) | Targeted rewrite |
| 6 | Polisher | Mid (13B) | Line-level prose |
| 7 | ConsistencyAgent | Fast + Vector DB | Lore/character audit |
| 8 | Exporter | Fast | .md → .epub/.pdf |
| 9 | MemoryAgent | Embedding | Update vectors + states |

## Quick Start

### Installation
```bash
# Install dependencies
pip install -r requirements.txt

# Start API server
python main.py --api

# Or run with Docker
docker-compose up
```

### Run Demo
```bash
python main.py --demo
```

### API Endpoints
```
POST   /projects              → Create new project
GET    /projects              → List projects
GET    /projects/{id}/state   → Current state
POST   /projects/{id}/chapters → Generate chapter
GET    /projects/{id}/chapters/{n} → Get versions
GET    /projects/{id}/chapters/{n}/content → Get content
GET    /projects/{id}/chapters/{n}/diff → Diff versions
POST   /projects/{id}/chapters/{n}/approve → Human gate approve
POST   /projects/{id}/chapters/{n}/reject → Human gate reject
WS     /projects/{id}/stream  → Real-time progress
POST   /projects/{id}/export  → Export formats
POST   /memory/query          → Semantic search
PUT    /projects/{id}/memory/characters/{name} → Update character
```

### Web UI
Open `ui/dist/index.html` in a browser or serve via nginx.
The UI communicates with the API at `http://localhost:8000`.

## Tech Stack
- **LLM Routing**: LiteLLM + Ollama (local) / OpenAI / Anthropic (cloud)
- **Vector DB**: ChromaDB with sentence-transformers embeddings
- **State Machine**: Python `transitions` library
- **API**: FastAPI + WebSocket streaming
- **UI**: Vanilla JS SPA (dark theme)
- **Export**: ebooklib (epub) + weasyprint (pdf)
- **Testing**: pytest + pytest-asyncio

## Directory Structure
```
novel_writer/
├── config/           # YAML configs (models, system)
├── src/
│   ├── agents/       # 9 phase agents + base
│   ├── state_machine/# Machine, guards, transitions
│   ├── memory/       # Vector, episodic, character state
│   ├── models/       # Schemas, router, inference
│   ├── export/       # epub/pdf generators
│   └── api/          # FastAPI app
├── data/
│   ├── projects/     # Per-novel storage
│   └── exemplars/    # Few-shot examples
├── tests/
│   ├── test_harness/ # Regression testing
│   └── integration/  # End-to-end tests
├── ui/               # Web interface
│   └── dist/         # Static build
├── main.py           # Entry point
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Acceptance Criteria
- [x] Full chapter flow IDLE → COMMITTED autonomously
- [x] Critic score < 7.0 triggers rewrite (max 3 attempts)
- [x] ConsistencyAgent catches lore contradictions
- [x] Vector memory retrieves facts with >90% accuracy
- [x] Chapter versioning with git-style diff
- [x] Export generates valid .epub/.pdf
- [x] WebSocket real-time progress streaming
- [x] FastAPI with all REST endpoints

## License
MIT
