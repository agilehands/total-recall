# Personal Orchestrator

An event-driven AI operating system that manages agents across multiple knowledge domains.

## Architecture

- **Four Knowledge Domains**: People/Performance, Contacts, Org Knowledge, Projects
- **Always-on Orchestrator**: Monitors inputs, routes tasks, manages agent lifecycle
- **WebSocket Pub/Sub Server**: Local event bus for instant agent wake-ups
- **SQLite Database**: Persistent storage with flexible abstraction layer
- **Claude API Integration**: LLM-powered entity extraction and categorization

## Phase 1 Implementation

- Event-driven architecture (no polling)
- Database abstraction layer (swap SQLite for Redis/Postgres later)
- Base agent class pattern
- Contacts agent fully working end-to-end
- Simple orchestrator routing
- CLI for manual testing

## Tech Stack

- Python 3.10+
- FastAPI (WebSocket server)
- SQLite
- Anthropic SDK (Claude API)
- asyncio

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

Then in the CLI:
```
> create contact John email:john@example.com github:johndoe
> show audit log
> show contacts
```
