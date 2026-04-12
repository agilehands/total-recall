# Quick Start Guide

Get the Personal Orchestrator running in 5 minutes.

## Prerequisites

- Python 3.10+
- Anthropic API key (`sk-ant-...`)

## Setup

### 1. Clone and Navigate
```bash
cd total-recall
```

### 2. Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Set API Key
```bash
export ANTHROPIC_API_KEY=sk-ant-YOUR_KEY_HERE
```

## Run

```bash
python3 main.py
```

You should see:
```
🚀 Starting Personal Orchestrator...
   Pub/Sub Server: ws://localhost:8000
   Database: ./data/orchestrator.db

💬 CLI Ready. Type 'help' for commands.

>
```

## Try It Out

### Create a Contact
```
> create contact Alice email:alice@company.com github:alice-dev jira:alice-id
✓ Contact creation task created: ...
```

### List Contacts
```
> show contacts
📋 Contacts (1):
  • Alice
    Email: alice@company.com
    GitHub: alice-dev
    Jira: alice-id
```

### View System Activity
```
> show audit log
📊 Audit Log (last 5):
  • 14:32:45 - task_routed
    Agent: orchestrator
    Outcome: success
    ...
```

### Get Help
```
> help
Available commands:
  create contact <name> [email:<email>] [github:<handle>] [jira:<id>]
  show contacts
  show audit log
  show tasks [status]
  show agents
  exit/quit
```

## Run Tests

```bash
export ANTHROPIC_API_KEY=sk-ant-...
python3 tests/run_all_tests.py
```

Expected output:
```
✅ ALL TESTS PASSED!

✓ Database create/retrieve task test passed
✓ Database contact test passed
✓ Database audit log test passed
✓ Contacts agent create contact test passed
✓ Contacts agent update contact test passed
```

## Architecture Overview

- **Pub/Sub Server** (WebSocket) - Real-time agent communication
- **SQLite Database** - Persistent storage (flexible abstraction)
- **Orchestrator Agent** - Routes tasks to agents
- **Contacts Agent** - Manages contact profiles
- **CLI** - Manual testing interface

## Key Features

✅ Event-driven (no polling)  
✅ Database abstraction layer  
✅ Claude API integration  
✅ Comprehensive audit logging  
✅ Flexible agent registry  
✅ Complete test coverage  

## Next Steps

1. Explore the CLI to create contacts and view activity
2. Review `config/settings.py` to understand agent registry
3. Check `PHASE_1_SUMMARY.md` for architecture details
4. Plan Phase 2: which agent should be next?

## Troubleshooting

**"ANTHROPIC_API_KEY environment variable not set"**
```bash
export ANTHROPIC_API_KEY=sk-ant-YOUR_KEY
python3 main.py
```

**"ModuleNotFoundError"**
```bash
source venv/bin/activate
pip install -r requirements.txt
```

**"Connection refused" (Pub/Sub)**
The WebSocket server should start automatically on `localhost:8000`. If port is in use:
```bash
# Check what's using port 8000
lsof -i :8000
```

## Documentation

- `README.md` - Project overview
- `PHASE_1_SUMMARY.md` - Complete Phase 1 implementation details
- `QUICKSTART.md` - This file
- Code comments - Docstrings on all major classes

---

Ready to build? Start with Phase 2! 🚀
