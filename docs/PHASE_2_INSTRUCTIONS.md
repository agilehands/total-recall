# Phase 2: Natural Language Interface + Ingestion Agent

## Overview

Phase 2 transforms the orchestrator from command-based to conversational. You'll build:
1. **Natural Language CLI** — Fully natural conversation support
2. **Ingestion Agent** — Parses natural language, extracts entities, routes to agents
3. **Google Calendar Integration** — Reads meetings, extracts context, surfaces decisions
4. **Entity Detection Pipeline** — Auto-detects people, projects, topics in any text

**Goal:** You can chat naturally with the system and it understands context, extracts entities, and routes to the right agents.

---

## Step 1: Polish Natural Language CLI

### Current State
The CLI now has basic natural language parsing via Claude. It needs refinement for:
- Multi-line input support
- Conversation context (remember previous queries)
- Better error messages
- Streaming responses from Claude

### Implementation

#### 1.1 Add Conversation Context
```python
# In OrchestratorCLI.__init__
self.conversation_history = []  # Keep chat history for context

async def _parse_natural_language(self, text: str):
    # Include previous messages in Claude request
    messages = self.conversation_history + [{"role": "user", "content": text}]
    response = self.claude_client.messages.create(
        model="claude-haiku-4-5-20251001",
        messages=messages,
        ...
    )
    # Store in history
    self.conversation_history.append({"role": "user", "content": text})
    self.conversation_history.append({"role": "assistant", "content": response_text})
```

#### 1.2 Add Multi-Line Input
```python
async def run_cli(self):
    """Support multi-line input for natural language"""
    while self.running:
        try:
            # Show prompt
            sys.stdout.write("\n> ")
            sys.stdout.flush()
            
            # Collect input line by line until user presses Ctrl+D or empty line after text
            lines = []
            while True:
                line = await loop.run_in_executor(None, input, "  ")
                if not line:
                    break
                lines.append(line)
            
            if lines:
                command = "\n".join(lines)
                await self.handle_command(command)
```

#### 1.3 Add Streaming Responses
```python
async def _stream_response(self, text: str):
    """Stream Claude response token by token for better UX"""
    with self.claude_client.messages.stream(
        model="claude-haiku-4-5-20251001",
        messages=[{"role": "user", "content": text}]
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
        print()  # Newline at end
```

### Testing

```bash
# Test natural language queries
> Add contact Alice, she's engineering lead, alice@company.com
✓ Should create contact with name, role, email

> Tell me about Sujeet
✓ Should query contacts and show details

> What tasks are pending?
✓ Should show pending tasks

> Who works on the beauty project?
✓ Should extract project name and filter contacts
```

---

## Step 2: Build Ingestion Agent

### Architecture

The Ingestion Agent:
1. **Receives** raw text input (chat messages, emails, meeting notes)
2. **Extracts entities** using Claude (people, projects, topics, decisions)
3. **Categorizes signals** (new contact? project update? decision?)
4. **Routes tasks** to appropriate agents via Pub/Sub

### Implementation

#### 2.1 Create Ingestion Pipeline
```python
# agents/ingestion_agent.py

SYSTEM_PROMPT = """You are the Ingestion Agent. Your job is to analyze text and extract:
1. People mentioned (names, roles, emails)
2. Projects or topics
3. Actions or decisions
4. Context or follow-ups

Return JSON with:
{
  "entities": {
    "people": [{"name": "...", "role": "...", "email": "..."}],
    "projects": ["project1", "project2"],
    "topics": ["topic1", "topic2"]
  },
  "signals": ["new_person", "project_update", "decision", "question"],
  "context": "What is this about?",
  "follow_ups": ["action1", "action2"]
}
"""

class IngestionAgent(BaseAgent):
    async def process_task(self, task):
        """Ingest and categorize raw input"""
        text = task.payload.get("text")
        source = task.payload.get("source", "cli")  # cli, email, chat, calendar
        
        # Extract entities
        entities = await self.extract_entities(text)
        
        # Categorize signal
        signals = await self.categorize_signal(text, entities)
        
        # Route to appropriate agents
        await self.route_signals(entities, signals, source)
        
        # Report result
        await self.report_result(task.task_id, {
            "entities": entities,
            "signals": signals,
            "routed": True
        })
```

#### 2.2 Entity Extraction
```python
async def extract_entities(self, text: str):
    """Use Claude to extract people, projects, topics from text"""
    client = get_claude_client()
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": text}]
    )
    
    # Parse and return
    result = json.loads(response.content[0].text)
    return result.get("entities", {})
```

#### 2.3 Signal Routing
```python
async def route_signals(self, entities, signals, source):
    """Route extracted entities to appropriate agents"""
    # For each person mentioned, create a contacts task
    for person in entities.get("people", []):
        await self.pubsub_client.publish("entity_detected", {
            "type": "person",
            "data": person,
            "source": source
        })
    
    # For each project mentioned, create a project task
    for project in entities.get("projects", []):
        await self.pubsub_client.publish("entity_detected", {
            "type": "project",
            "data": {"name": project},
            "source": source
        })
    
    # Publish categorized signal
    for signal in signals:
        await self.pubsub_client.publish(signal, {
            "entities": entities,
            "source": source
        })
```

### Testing

```python
# tests/test_ingestion_agent.py

async def test_ingestion_extract_people():
    """Test: Can extract person info from text?"""
    text = "I met with Alice, she's the engineering lead at alice@company.com"
    entities = await agent.extract_entities(text)
    
    assert len(entities["people"]) == 1
    assert entities["people"][0]["name"] == "Alice"
    assert "engineering" in entities["people"][0]["role"].lower()
    assert "alice@company.com" in entities["people"][0]["email"]
```

---

## Step 3: Google Calendar Integration

### Setup

1. **Create Google Cloud Project** — Enable Google Calendar API
2. **Get OAuth Credentials** — Download credentials.json
3. **Install google-auth-oauthlib** — `pip install google-auth-oauthlib`

### Implementation

#### 3.1 Calendar Reader
```python
# agents/calendar_reader.py

from google.oauth2.service_account import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

class CalendarReader:
    def __init__(self, credentials_path):
        self.service = build('calendar', 'v3', credentials=self._get_creds())
    
    async def get_today_meetings(self):
        """Get all meetings for today"""
        events = self.service.events().list(
            calendarId='primary',
            timeMin=datetime.utcnow().isoformat() + 'Z',
            maxResults=10
        ).execute()
        
        return events.get('items', [])
    
    async def extract_meeting_context(self, event):
        """Extract context from meeting"""
        return {
            "title": event.get("summary"),
            "attendees": [a.get("email") for a in event.get("attendees", [])],
            "description": event.get("description"),
            "start": event.get("start").get("dateTime"),
            "end": event.get("end").get("dateTime")
        }
```

#### 3.2 Integrate with Ingestion Agent
```python
# In ingestion_agent.py

async def monitor_calendar(self):
    """Periodically read calendar and ingest meeting context"""
    calendar_reader = CalendarReader(CALENDAR_CREDENTIALS_PATH)
    
    while True:
        meetings = await calendar_reader.get_today_meetings()
        
        for meeting in meetings:
            context = await calendar_reader.extract_meeting_context(meeting)
            
            # Create ingestion task
            task_id = str(uuid.uuid4())
            await self.db.create_task(
                task_id,
                None,
                "ingestion",
                {
                    "text": context["description"] or context["title"],
                    "source": "calendar",
                    "attendees": context["attendees"],
                    "meeting": context
                }
            )
            
            # Trigger ingestion
            await self.pubsub_client.publish("ingestion_signal", {
                "task_id": task_id,
                "source": "calendar"
            })
        
        # Check every 5 minutes
        await asyncio.sleep(300)
```

### Testing

```python
# tests/test_calendar_integration.py

async def test_calendar_context_extraction():
    """Test: Can extract meeting context?"""
    event = {
        "summary": "Beauty CX Planning",
        "description": "Discussing Q2 roadmap with Sujeet and Alice",
        "attendees": [
            {"email": "sujeet@company.com"},
            {"email": "alice@company.com"}
        ]
    }
    
    context = await reader.extract_meeting_context(event)
    assert context["title"] == "Beauty CX Planning"
    assert len(context["attendees"]) == 2
```

---

## Step 4: Full Entity Detection Pipeline

### Workflow

```
User Input (CLI, Email, Calendar)
    ↓
Ingestion Agent (extracts entities)
    ↓
Entity Router
    ├→ Person → Contacts Agent
    ├→ Project → Project Agent
    └→ Topic → Knowledge Base
    ↓
Agents Process (create profiles, update status, etc)
    ↓
Database Updated (contacts, projects, knowledge)
```

### Implementation

#### 4.1 Entity Router
```python
# agents/entity_router.py

class EntityRouter:
    def __init__(self, db, pubsub):
        self.db = db
        self.pubsub = pubsub
    
    async def route(self, entity_type, entity_data, source):
        """Route entity to appropriate handler"""
        
        if entity_type == "person":
            # Check if person exists
            person = await self.db.get_contact_by_name(entity_data["name"])
            
            if person:
                # Update existing contact
                await self.pubsub.publish("entity_detected", {
                    "action": "update_contact",
                    "contact_id": person.contact_id,
                    "updates": entity_data
                })
            else:
                # Create new contact task
                task_id = str(uuid.uuid4())
                await self.db.create_task(
                    task_id,
                    None,
                    "contacts",
                    {"name": entity_data["name"], **entity_data}
                )
                
                await self.pubsub.publish("task_assigned", {
                    "task_id": task_id,
                    "agent_type": "contacts"
                })
        
        elif entity_type == "project":
            # Handle project entity
            await self.pubsub.publish("entity_detected", {
                "type": "project",
                "name": entity_data["name"],
                "source": source
            })
```

#### 4.2 Auto-Detection from CLI
When user types something in CLI:
1. Send to Ingestion Agent
2. Extract entities
3. Route to appropriate agents
4. Return results to user

```python
async def _parse_natural_language(self, text: str):
    # Parse with Claude
    parsed = await self._claude_parse(text)
    
    # If it looks like it contains entities (not just a query)
    if "entities" in parsed or parsed.get("action") == "ingest":
        # Create ingestion task
        task_id = str(uuid.uuid4())
        await self.db.create_task(
            task_id,
            None,
            "ingestion",
            {"text": text, "source": "cli"}
        )
        
        # Trigger ingestion pipeline
        await self.pubsub_server.broadcast("ingestion_signal", {
            "task_id": task_id
        })
        
        print("🔄 Processing entities...")
    else:
        # Just a query, handle normally
        await self._handle_query(parsed)
```

---

## Phase 2 Checklist

- [ ] CLI: Add conversation context to Claude requests
- [ ] CLI: Support multi-line input
- [ ] CLI: Add streaming responses
- [ ] Ingestion Agent: Implement entity extraction
- [ ] Ingestion Agent: Implement signal categorization
- [ ] Ingestion Agent: Implement signal routing
- [ ] Calendar: Setup Google Calendar API
- [ ] Calendar: Create CalendarReader class
- [ ] Calendar: Integrate calendar into Ingestion Agent
- [ ] Entity Router: Create router logic
- [ ] Entity Router: Auto-detect and route from CLI
- [ ] Tests: Write tests for each component
- [ ] Documentation: Update architecture diagram

---

## Phase 2 Success Criteria

✅ **Natural Language Works**
- User: "Add Alice, she works in engineering, alice@company.com"
- System: Creates contact automatically, extracts all details

✅ **Ingestion Agent Works**
- Feed it any text (meeting notes, email, message)
- System extracts people, projects, topics
- Routes to appropriate agents

✅ **Calendar Integration Works**
- System reads your calendar
- Extracts meeting context
- Auto-creates tasks from meetings

✅ **Entity Detection Works**
- Any mention of a person → Contacts Agent
- Any mention of a project → Project Agent
- Topics are extracted and stored

---

## API Changes

### New Events
- `entity_detected` — New entity found (person, project, topic)
- `ingestion_signal` — Ingestion agent found something to process
- `calendar_event` — Calendar meeting detected

### New CLI Commands (Natural Language)
- "Add contact [person description]"
- "Create project [project description]"
- "Who is [person]?"
- "What's the status of [project]?"
- Multi-line input with Ctrl+D to finish

---

## Known Limitations & Future Work

- **Calendar**: Currently one-way (read-only), future: two-way sync
- **Entities**: Simple text matching, future: semantic understanding
- **Routing**: Deterministic rules, future: ML-based routing confidence
- **Conversation**: Context stored in memory, future: persistent conversation history

---

## Dependencies to Add

```txt
google-auth-oauthlib==1.2.0
google-auth-httplib2==0.2.0
google-api-python-client==2.100.0
```

Update `requirements.txt` and reinstall:
```bash
pip install -r requirements.txt
```

---

## Next Steps After Phase 2

Phase 3 will build out the four knowledge domains:
- People/Performance Agent (for direct reports)
- Org Knowledge Agent (for procedures and credentials)
- Project Agent (for project tracking)
- Knowledge Base with search

See `PHASE_3_INSTRUCTIONS.md` for details.
