#!/usr/bin/env python3
"""
Narrative Nexus V4.0 - Novel Writing System

A hierarchical multi-agent state machine for autonomous novel chapter generation
with vector memory, critique loops, and export pipelines.

Usage:
    python main.py [--config config/system.yaml]
"""

import argparse
import asyncio
import os
import sys
import yaml
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.api.main import app
from src.state_machine.transitions import PipelineOrchestrator
from src.models.schemas import ChapterContext

# Ensure directories exist
os.makedirs("data/projects", exist_ok=True)
os.makedirs("data/exemplars", exist_ok=True)
os.makedirs("logs", exist_ok=True)


def load_config(path: str = "config/system.yaml") -> dict:
    """Load system configuration."""
    with open(path, 'r') as f:
        return yaml.safe_load(f)


async def demo_run():
    """Run a demo chapter through the full pipeline."""
    print("🚀 Narrative Nexus V4.0 - Demo Run")
    print("=" * 50)
    
    orchestrator = PipelineOrchestrator("demo_project")
    
    def on_progress(pid, chapter, state, data):
        print(f"  [{chapter}] {state}")
    
    orchestrator.on_progress(on_progress)
    
    result = await orchestrator.run_chapter(
        chapter_num=1,
        concept="A detective discovers a body in an old London warehouse. The victim clutches a mysterious brass key.",
        genre="Mystery"
    )
    
    print("\n" + "=" * 50)
    print(f"Final State: {result.current_state.value}")
    print(f"Critic Score: {result.critic_score}")
    print(f"Rewrite Attempts: {result.rewrite_attempts}")
    
    if result.current_state.value == "COMMITTED":
        print("\n✅ Pipeline completed successfully!")
    else:
        print("\n⚠️ Pipeline ended with state:", result.current_state.value)


def main():
    parser = argparse.ArgumentParser(description="Narrative Nexus V4.0")
    parser.add_argument("--config", default="config/system.yaml", help="System config path")
    parser.add_argument("--api", action="store_true", help="Start API server")
    parser.add_argument("--demo", action="store_true", help="Run demo pipeline")
    parser.add_argument("--host", default="0.0.0.0", help="API host")
    parser.add_argument("--port", type=int, default=8000, help="API port")
    args = parser.parse_args()

    if args.demo:
        asyncio.run(demo_run())
    elif args.api:
        import uvicorn
        print(f"🚀 Starting Narrative Nexus API on {args.host}:{args.port}")
        uvicorn.run("src.api.main:app", host=args.host, port=args.port, reload=True)
    else:
        # Default: start API
        import uvicorn
        print(f"🚀 Starting Narrative Nexus API on {args.host}:{args.port}")
        uvicorn.run("src.api.main:app", host=args.host, port=args.port, reload=True)


if __name__ == "__main__":
    main()
