# Documentation Index

All project documentation and guides organized by phase.

## Quick Start

**New to the project?** Start here:
1. **[Quick Start Guide](QUICKSTART.md)** — 5-minute setup
2. **[Phase 1 Summary](PHASE_1_SUMMARY.md)** — Architecture overview

## Phase Documentation

### Phase 1: Foundation ✅ COMPLETE
**[Phase 1 Summary](PHASE_1_SUMMARY.md)** — Event-driven orchestrator with:
- Database abstraction layer + SQLite
- WebSocket Pub/Sub event bus
- Base agent class pattern
- Contacts Agent (fully functional)
- Orchestrator Agent (routing and task management)
- CLI with natural language support

### Phase 2: Natural Language Interface + Ingestion
**[Phase 2 Instructions](PHASE_2_INSTRUCTIONS.md)** — Build:
- Polish natural language CLI (conversation context, multi-line input)
- Ingestion Agent (parse text, extract entities, route)
- Google Calendar integration (read meetings, extract context)
- Entity detection pipeline (auto-detect people, projects, topics)

**Key Features:**
- Chat naturally with the system
- Auto-detect and create contacts from conversation
- Monitor calendar for meeting context
- Entity extraction and routing

### Phase 3: Knowledge Domains
**[Phase 3 Instructions](PHASE_3_INSTRUCTIONS.md)** — Implement:
- **People/Performance Agent** — Track direct reports, calibration, feedback
- **Org Knowledge Agent** — Store procedures, policies, "how do I" answers
- **Project Agent** — Track projects, decisions, blockers, next steps
- **Knowledge Base** — Unified search across all domains

**Key Features:**
- Manage performance feedback for team
- Store organizational procedures
- Track projects with full context
- Global search across all knowledge

### Phase 4: Full Monitoring + Integrations
**[Phase 4 Instructions](PHASE_4_INSTRUCTIONS.md)** — Complete:
- **Gmail Integration** — Ingestion Agent reads emails
- **Google Chat Integration** — Monitor Spaces and DMs
- **Dashboard** — Web UI showing all agents and status
- **Notifications** — Slack/email alerts for blocked agents
- **Journal Agent** — Visual timeline per project

**Key Features:**
- System monitors work automatically
- Web dashboard with real-time updates
- Notifications when blocked
- Project journals and timelines

## By Topic

### Architecture
- Event-driven design (no polling)
- Database abstraction for flexibility
- Agent registry pattern
- Pub/Sub communication

See [Phase 1 Summary](PHASE_1_SUMMARY.md) for architectural details.

### Development
- Adding new agents
- Extending with new commands
- Testing agents
- Database schema changes

See phase instructions for implementation details.

### Deployment
- Running the system
- Environment configuration
- Production considerations

See [Phase 4 Instructions](PHASE_4_INSTRUCTIONS.md) for deployment guidance.

## Quick Links

| Phase | Status | Key Features | Time to Build |
|-------|--------|--------------|---------------|
| Phase 1 | ✅ Complete | Foundation, Contacts Agent, CLI | Done |
| Phase 2 | 📋 Planned | Natural Language, Ingestion, Calendar | 1-2 weeks |
| Phase 3 | 📋 Planned | Knowledge Domains, Unified Search | 2-3 weeks |
| Phase 4 | 📋 Planned | Full Monitoring, Integrations | 2-3 weeks |

---

## How to Use This Documentation

1. **Starting Phase 2?** → Read [Phase 2 Instructions](PHASE_2_INSTRUCTIONS.md)
2. **Want architecture overview?** → Read [Phase 1 Summary](PHASE_1_SUMMARY.md)
3. **Need quick setup?** → Read [Quick Start Guide](QUICKSTART.md)
4. **Building Phase 3?** → Read [Phase 3 Instructions](PHASE_3_INSTRUCTIONS.md)
5. **Full deployment?** → Read [Phase 4 Instructions](PHASE_4_INSTRUCTIONS.md)

---

**Start here:** [Quick Start Guide](QUICKSTART.md) or [Phase 1 Summary](PHASE_1_SUMMARY.md)
