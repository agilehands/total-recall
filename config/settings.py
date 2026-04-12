import os
from pathlib import Path
from anthropic import Anthropic

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
DATABASE_PATH = PROJECT_ROOT / "data" / "orchestrator.db"
LOG_PATH = PROJECT_ROOT / "logs"

# Ensure directories exist
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_PATH.mkdir(parents=True, exist_ok=True)

# API Configuration
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not ANTHROPIC_API_KEY:
    raise ValueError("ANTHROPIC_API_KEY environment variable not set")

# WebSocket Server
PUBSUB_HOST = "localhost"
PUBSUB_PORT = 8000
PUBSUB_URL = f"ws://{PUBSUB_HOST}:{PUBSUB_PORT}"

# Agent Registry - Define which agents to start
AGENT_REGISTRY = [
    {"name": "orchestrator", "type": "orchestrator", "subscribed_events": ["task_assigned", "agent_blocked"]},
    {"name": "ingestion", "type": "ingestion", "subscribed_events": ["ingestion_signal"]},
    {"name": "contacts", "type": "contacts", "subscribed_events": ["entity_detected"]},
]

# Database Configuration
DATABASE_CONFIG = {
    "type": "sqlite",
    "path": str(DATABASE_PATH),
}

AGENT_MODELS = {
    "contacts_agent": "claude-haiku-4-5-20251001",
    "orchestrator": "claude-haiku-4-5-20251001",
    "ingestion_agent": "claude-haiku-4-5-20251001",
}

# Create shared Claude client
claude_client = Anthropic(api_key=ANTHROPIC_API_KEY)

def get_claude_client():
    """Return the shared Claude client"""
    return claude_client
