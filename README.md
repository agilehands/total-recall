# Personal Orchestrator

An event-driven AI operating system that manages agents across multiple knowledge domains.

## Quick Links

📖 **[Quick Start Guide](docs/QUICKSTART.md)** — Get running in 5 minutes  
📚 **[Phase 1 Summary](docs/PHASE_1_SUMMARY.md)** — Complete architecture & implementation  

## Overview

**Personal Orchestrator** is a multi-agent AI system with:

- **Event-driven architecture** — Agents wake up instantly on events (no polling)
- **Four Knowledge Domains** — People, Contacts, Org Knowledge, Projects
- **WebSocket Pub/Sub** — Real-time communication between agents
- **Flexible Database** — SQLite now, swap to Redis/Postgres later
- **Claude API Integration** — LLM-powered entity extraction and reasoning
- **Interactive CLI** — Manual testing and system inspection

## Tech Stack

- Python 3.10+
- FastAPI (WebSocket server)
- SQLite (database)
- Anthropic SDK (Claude API)
- asyncio (async runtime)

## Get Started

```bash
export ANTHROPIC_API_KEY=sk-ant-YOUR_KEY
source venv/bin/activate
python3 main.py
```

See **[Quick Start Guide](docs/QUICKSTART.md)** for detailed setup instructions.
