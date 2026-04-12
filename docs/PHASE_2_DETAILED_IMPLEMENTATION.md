# Phase 2: Detailed Implementation Guide

This guide combines strategic architecture with tactical implementation details for Phase 2.

---

## Overview

Phase 2 transforms the orchestrator into a conversational system:

1. **Natural Language Interface** — Users chat naturally; system understands intent
2. **Ingestion Agent** — Extracts entities (people, projects) from any text
3. **Google Calendar Integration** — Reads meetings, extracts context
4. **Knowledge Agents** — People, Org, Project Agents manage knowledge domains

**Build Duration:** 1-2 weeks  
**Complexity:** Medium-High

---

## Architecture

```
User Input (natural language)
    ↓
NLPRouter (Claude) — parse intent & extract entities
    ↓
├─→ If create_contact → IngestionAgent → Contacts Agent
├─→ If add_performance → IngestionAgent → People Agent
├─→ If store_procedure → IngestionAgent → Org Agent
├─→ If track_project → IngestionAgent → Project Agent
└─→ If query → Search Knowledge Base
    ↓
Database + Knowledge Base Updated
    ↓
Response to User
```

---

## Implementation Order

Do in this exact sequence (builds dependencies correctly):

1. **NLPRouter** ← Unblocks everything else
2. **Update main.py CLI** ← Uses NLPRouter
3. **Ingestion Agent** ← Uses NLPRouter output
4. **Knowledge Base Manager** ← Needed by all agents
5. **People Agent** ← Simple, good learning
6. **Org Agent** ← Store/retrieve pattern
7. **Project Agent** ← Most complex, do last
8. **Google Calendar** ← Optional, nice to have

Test after each step before moving to next.

---

## Step 1: NLPRouter — Parse Natural Language

### File: `agents/nlp_router.py` (NEW)

```python
"""
NLPRouter: Parse natural language and route to agents.
Uses Claude to understand intent and extract entities.
"""

import json
from typing import Optional
from config.settings import get_claude_client

class NLPRouter:
    """
    Routes natural language input to appropriate handlers.
    Extracts intent and entities using Claude API.
    """
    
    SYSTEM_PROMPT = """You are an intent router for a personal AI orchestrator.

Given free-form user input, extract:
1. intent: one of [create_contact, update_contact, add_performance_note, 
                    store_org_knowledge, create_project, update_project,
                    query, unknown]
2. entities: dict of extracted values based on intent
3. confidence: "high", "medium", or "low"

INTENT DEFINITIONS:
- create_contact: Add new person to contacts
- update_contact: Update existing contact info
- add_performance_note: Add feedback/note for direct report
- store_org_knowledge: Store procedure or policy info
- create_project: Create new project or idea
- update_project: Update existing project status/info
- query: Ask question about stored information
- unknown: Couldn't determine intent

ENTITY EXTRACTION:
For contacts:
  - name: person's name
  - email: email address
  - github: GitHub handle
  - jira_id: Jira ID
  - role: job title or role
  - project: what project they work on
  - company: company name

For performance notes:
  - person_name: who the note is about
  - note_text: the actual note/feedback
  - category: "strength", "growth_area", "accomplishment", "observation"

For org knowledge:
  - title: what is this about?
  - content: the actual procedure/info
  - category: "procedure", "policy", "tool", "credential"

For projects:
  - name: project name
  - description: what is it about?
  - status: "idea", "exploring", "active", "idle", "blocked", "closed"
  - next_action: what's the next step?
  - follow_up_date: when to follow up? (extract date if mentioned)

For queries:
  - query_type: "search" or "specific_question"
  - search_terms: what are they looking for?

CONFIDENCE LEVELS:
- high: Clear intent, all entities present, unambiguous
- medium: Intent somewhat clear, some entities missing or ambiguous
- low: Intent unclear, entities mostly missing or very ambiguous

Return ONLY valid JSON. No markdown. No explanation.

Example 1:
Input: "I met Sujeet today, he's the PM for beauty cx. His email is sujeet@zalando.de"
Output: {"intent": "create_contact", "entities": {"name": "Sujeet", "role": "Product Manager", "project": "beauty cx", "email": "sujeet@zalando.de"}, "confidence": "high"}

Example 2:
Input: "Add note for John: great job on the presentation"
Output: {"intent": "add_performance_note", "entities": {"person_name": "John", "note_text": "great job on the presentation", "category": "accomplishment"}, "confidence": "high"}

Example 3:
Input: "How do I access Workday?"
Output: {"intent": "query", "entities": {"query_type": "specific_question", "search_terms": "access Workday"}, "confidence": "high"}"""
    
    def __init__(self):
        self.claude_client = get_claude_client()
    
    async def route(self, user_input: str) -> dict:
        """
        Parse user input and return routing decision.
        
        Returns: {
            "intent": str,
            "entities": dict,
            "confidence": "high" | "medium" | "low",
            "raw_response": str (for debugging)
        }
        """
        try:
            response = self.claude_client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=512,
                system=self.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_input}]
            )
            
            response_text = response.content[0].text.strip()
            
            # Handle markdown code blocks if Claude returns them
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
                response_text = response_text.strip()
            
            # Parse JSON
            parsed = json.loads(response_text)
            
            return {
                "intent": parsed.get("intent", "unknown"),
                "entities": parsed.get("entities", {}),
                "confidence": parsed.get("confidence", "low"),
                "raw_response": response_text
            }
        
        except json.JSONDecodeError as e:
            return {
                "intent": "unknown",
                "entities": {},
                "confidence": "low",
                "error": f"Failed to parse: {e}",
                "raw_response": response_text
            }
        except Exception as e:
            return {
                "intent": "unknown",
                "entities": {},
                "confidence": "low",
                "error": str(e)
            }
    
    async def confirm_with_user(self, routing_decision: dict) -> bool:
        """
        For medium/low confidence decisions, ask user to confirm.
        
        Example: "I think you want to create a contact for Sujeet. 
        Is that right? (yes/no)"
        """
        intent = routing_decision.get("intent")
        entities = routing_decision.get("entities")
        confidence = routing_decision.get("confidence")
        
        # Build confirmation message
        if intent == "create_contact":
            name = entities.get("name", "Unknown")
            email = entities.get("email", "")
            role = entities.get("role", "")
            msg = f"I think you want to create contact: {name}"
            if role:
                msg += f" ({role})"
            if email:
                msg += f", email: {email}"
            msg += ". Is that right? (yes/no): "
        
        elif intent == "add_performance_note":
            person = entities.get("person_name", "Unknown")
            note = entities.get("note_text", "")[:100]
            msg = f"Add note for {person}: \"{note}...\" OK? (yes/no): "
        
        elif intent == "create_project":
            name = entities.get("name", "Unknown")
            msg = f"Create project: {name}. OK? (yes/no): "
        
        else:
            msg = f"Proceed with: {intent}? (yes/no): "
        
        # Get user confirmation
        response = input(f"\n⚠️  {msg}").strip().lower()
        return response in ["yes", "y"]
```

### Update `config/settings.py`

Add model configuration if not already there:

```python
# Add after AGENT_REGISTRY
AGENT_MODELS = {
    "contacts_agent": "claude-haiku-4-5-20251001",
    "orchestrator": "claude-haiku-4-5-20251001",
    "ingestion_agent": "claude-haiku-4-5-20251001",
    "people_agent": "claude-haiku-4-5-20251001",
    "org_agent": "claude-haiku-4-5-20251001",
    "project_agent": "claude-haiku-4-5-20251001",
}
```

### Testing NLPRouter

```python
# tests/test_nlp_router.py

import pytest
from agents.nlp_router import NLPRouter

@pytest.mark.asyncio
async def test_nlp_router_create_contact():
    """Test: Can parse contact creation intent?"""
    router = NLPRouter()
    result = await router.route(
        "I met Sujeet today, he's the PM for beauty cx. Email: sujeet@company.com"
    )
    
    assert result["intent"] == "create_contact"
    assert result["confidence"] in ["high", "medium"]
    assert result["entities"]["name"] == "Sujeet"
    assert result["entities"]["role"] == "Product Manager"
    assert "beauty cx" in result["entities"].get("project", "").lower()

@pytest.mark.asyncio
async def test_nlp_router_performance_note():
    """Test: Can parse performance note?"""
    router = NLPRouter()
    result = await router.route(
        "Add note for John: great leadership in sprint planning"
    )
    
    assert result["intent"] == "add_performance_note"
    assert result["entities"]["person_name"] == "John"
    assert "leadership" in result["entities"]["note_text"].lower()

@pytest.mark.asyncio
async def test_nlp_router_query():
    """Test: Can parse query intent?"""
    router = NLPRouter()
    result = await router.route("How do I access Workday?")
    
    assert result["intent"] == "query"
    assert "workday" in result["entities"].get("search_terms", "").lower()
```

---

## Step 2: Update main.py — Natural Language CLI

### Update `main.py`

Replace the `handle_command` method and add helper:

```python
# Add to imports at top
from agents.nlp_router import NLPRouter

# In OrchestratorCLI.__init__
self.nlp_router = NLPRouter()

async def handle_command(self, command: str):
    """Handle CLI commands - support both strict syntax and natural language"""
    command = command.strip()
    if not command:
        return

    parts = command.split()
    cmd = parts[0].lower()

    # Check for explicit commands first
    if cmd == "help":
        self.print_help()
    elif cmd == "list":
        await self.cmd_list(parts[1:] if len(parts) > 1 else [])
    elif cmd == "exit" or cmd == "quit":
        self.running = False
        print("Shutting down...")
    # For "create" and "show", check if it's strict syntax or natural language
    elif cmd == "create" and len(parts) > 1:
        if parts[1] == "contact" and len(parts) >= 3 and (not parts[2].startswith("new")):
            await self.cmd_create(parts[1:])
        else:
            # Natural language: "create new contact ..."
            await self._parse_natural_language(command)
    elif cmd == "show" and len(parts) > 1:
        if parts[1] in ["contacts", "tasks", "agents", "audit", "audit log"]:
            await self.cmd_show(parts[1:])
        else:
            # Natural language
            await self._parse_natural_language(command)
    else:
        # Try natural language parsing with NLPRouter
        await self._parse_natural_language(command)

async def _parse_natural_language(self, text: str):
    """Parse natural language using NLPRouter"""
    try:
        # Use NLPRouter to understand intent
        routing = await self.nlp_router.route(text)
        
        intent = routing.get("intent")
        entities = routing.get("entities", {})
        confidence = routing.get("confidence")
        
        # For low confidence, ask user to confirm
        if confidence == "low":
            print(f"❌ Couldn't understand that clearly.")
            print(f"   Debug: {routing.get('error', 'Unknown error')}")
            print(f"   Type 'help' for available commands.")
            return
        
        # For medium confidence, ask user to confirm
        if confidence == "medium":
            if not await self.nlp_router.confirm_with_user(routing):
                print("✗ Cancelled.")
                return
        
        # Route to appropriate handler based on intent
        if intent == "create_contact":
            await self._create_contact_from_nl(entities)
        elif intent == "update_contact":
            await self._update_contact_from_nl(entities)
        elif intent == "add_performance_note":
            await self._add_performance_note(entities)
        elif intent == "store_org_knowledge":
            await self._store_org_knowledge(entities)
        elif intent == "create_project":
            await self._create_project_from_nl(entities)
        elif intent == "update_project":
            await self._update_project_from_nl(entities)
        elif intent == "query":
            await self._handle_query(entities)
        else:
            print(f"❌ Couldn't understand: {intent}")
    
    except Exception as e:
        print(f"❌ Error: {e}")

async def _create_contact_from_nl(self, entities: dict):
    """Create contact from natural language parsed data"""
    name = entities.get("name")
    if not name:
        print("❌ Need at least a name.")
        return

    payload = {"name": name}
    
    # Add optional fields
    for key in ["email", "github", "jira_id", "role", "project", "company"]:
        if key in entities and entities[key]:
            payload[key] = entities[key]
    
    # Create task
    task_id = str(uuid.uuid4())
    await self.db.create_task(task_id, None, "contacts", payload)
    
    # Publish event
    await self.pubsub_server.broadcast("task_assigned", {
        "task_id": task_id,
        "agent_type": "contacts"
    })
    
    print(f"✓ Contact task created: {task_id}")
    print(f"  Name: {name}")
    for key, value in payload.items():
        if key != "name":
            print(f"  {key}: {value}")

# Placeholder methods for other intents
async def _update_contact_from_nl(self, entities: dict):
    print("✓ Update contact (TODO: implement)")

async def _add_performance_note(self, entities: dict):
    print("✓ Add performance note (TODO: implement)")

async def _store_org_knowledge(self, entities: dict):
    print("✓ Store org knowledge (TODO: implement)")

async def _create_project_from_nl(self, entities: dict):
    print("✓ Create project (TODO: implement)")

async def _update_project_from_nl(self, entities: dict):
    print("✓ Update project (TODO: implement)")

async def _handle_query(self, entities: dict):
    print("✓ Query (TODO: implement)")
```

### Update help text in `print_help()`:

```python
def print_help(self):
    """Print available commands"""
    print("""
Available commands:
  
Explicit commands (strict syntax):
  create contact <name> [email:<email>] [github:<handle>]
  show contacts
  show tasks [status]
  show agents
  show audit log
  help
  exit/quit

Natural language (just chat naturally!):
  "Add contact Sujeet, PM for beauty cx, sujeet@company.com"
  "Add note for John: great leadership on sprint planning"
  "Save: to access Workday go to workday.com"
  "New project: AI dashboard for mobile team"
  "How do I access Workday?"
  "Show me all contacts"
  "What do I know about Sujeet?"

Type 'help' for this message.
    """)
```

---

## Step 3: Ingestion Agent — Extract Entities

### Update `agents/ingestion_agent.py`

```python
"""
Ingestion Agent - Parse raw input and extract entities.
Routes to appropriate agents based on entity type.
"""

import json
import uuid
from datetime import datetime
from config.settings import get_claude_client
from agents.base_agent import BaseAgent

SYSTEM_PROMPT = """You are the Ingestion Agent. Your job is to analyze text and extract:
1. People mentioned (names, roles, emails, companies)
2. Projects or topics
3. Organizations
4. Action items or decisions

Return ONLY valid JSON with structure:
{
  "entities": {
    "people": [{"name": "...", "role": "...", "email": "...", "company": "..."}],
    "projects": [{"name": "...", "description": "..."}],
    "topics": ["topic1", "topic2"],
    "decisions": ["decision1", "decision2"]
  },
  "signals": ["new_person_mentioned", "project_update", "decision_made"],
  "context": "Brief summary of what this is about"
}
"""

class IngestionAgent(BaseAgent):
    """Phase 2: Simplified ingestion — receives inputs via CLI or API"""

    subscribed_events = ["ingestion_signal"]

    async def process_task(self, task):
        """
        Task: Ingest and categorize raw input.
        Payload contains: text, source (cli, email, calendar, chat)
        """
        self.current_task = task
        await self.update_status("working")
        await self.db.update_task_status(task.task_id, "working")

        try:
            text = task.payload.get("text")
            source = task.payload.get("source", "cli")
            
            if not text:
                await self.report_blocked(task.task_id, "No text to ingest")
                return
            
            # Extract entities using Claude
            entities = await self.extract_entities(text)
            
            # Categorize signals
            signals = entities.get("signals", [])
            
            # Route to appropriate agents
            await self._route_entities(entities, source)
            
            # Report result
            await self.report_result(task.task_id, {
                "entities_found": len(entities.get("entities", {}).get("people", [])),
                "signals": signals,
                "routed": True
            })
            
            # Mark task as done
            await self.db.update_task_status(task.task_id, "done")
            await self.update_status("idle")
            
            # Log action
            await self.db.log_action(
                self.agent_id,
                "ingestion_processed",
                {"source": source, "signals": signals},
                "success"
            )
        
        except Exception as e:
            print(f"[{self.agent_id}] Error: {e}")
            await self.report_blocked(task.task_id, f"Error: {str(e)}")
            await self.db.log_action(
                self.agent_id,
                "ingestion_error",
                {"error": str(e)},
                "failed"
            )

    async def extract_entities(self, text: str) -> dict:
        """Use Claude to extract people, projects, topics from text"""
        client = get_claude_client()
        try:
            response = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": text}]
            )
            
            response_text = response.content[0].text.strip()
            
            # Handle markdown if present
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
                response_text = response_text.strip()
            
            result = json.loads(response_text)
            return result
        
        except Exception as e:
            print(f"[{self.agent_id}] Error extracting entities: {e}")
            return {"entities": {}, "signals": [], "context": ""}

    async def _route_entities(self, entities: dict, source: str):
        """Route extracted entities to appropriate agents"""
        entities_dict = entities.get("entities", {})
        
        # For each person mentioned, create a signal
        for person in entities_dict.get("people", []):
            await self.pubsub_client.publish("entity_detected", {
                "type": "person",
                "data": person,
                "source": source
            })
        
        # For each project mentioned, create a signal
        for project in entities_dict.get("projects", []):
            await self.pubsub_client.publish("entity_detected", {
                "type": "project",
                "data": project,
                "source": source
            })
        
        # Publish categorized signal
        for signal in entities.get("signals", []):
            await self.pubsub_client.publish(signal, {
                "entities": entities_dict,
                "source": source
            })
```

---

## Step 4: Knowledge Base Manager

### File: `knowledge_base/kb_manager.py`

```python
"""
Knowledge Base Manager - Store and retrieve knowledge across domains.
Phase 2: Simple file-based storage
Phase 4: Upgrade to vector database with embeddings
"""

import json
import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime

class KnowledgeBaseManager:
    """
    Manages knowledge across domains:
    - contacts/ — Contact information
    - people/ — Performance notes for direct reports
    - org/ — Organizational procedures and knowledge
    - projects/ — Project tracking and status
    """
    
    def __init__(self, base_path: str = "knowledge_base"):
        self.base_path = Path(base_path)
        self._ensure_directories()
    
    def _ensure_directories(self):
        """Create knowledge base directory structure"""
        for domain in ["contacts", "people", "org", "projects", "personal"]:
            (self.base_path / domain).mkdir(parents=True, exist_ok=True)
    
    async def store(self, domain: str, key: str, data: Dict[str, Any]):
        """
        Store data in knowledge base.
        
        Args:
            domain: "contacts", "people", "org", "projects", "personal"
            key: unique identifier (e.g., contact name, person name)
            data: dict to store
        """
        filepath = self.base_path / domain / f"{key}.json"
        
        # Add metadata
        data["_stored_at"] = datetime.utcnow().isoformat()
        data["_key"] = key
        
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2, default=str)
    
    async def retrieve(self, domain: str, key: str) -> Optional[Dict]:
        """
        Retrieve specific item from knowledge base.
        
        Returns None if not found.
        """
        filepath = self.base_path / domain / f"{key}.json"
        
        if not filepath.exists():
            return None
        
        with open(filepath, "r") as f:
            return json.load(f)
    
    async def search(self, domain: str, query: str) -> List[Dict]:
        """
        Simple keyword search in a domain.
        Phase 4 will upgrade this to semantic search.
        
        Returns list of matching items.
        """
        domain_path = self.base_path / domain
        results = []
        query_lower = query.lower()
        
        for filepath in domain_path.glob("*.json"):
            with open(filepath, "r") as f:
                data = json.load(f)
            
            # Simple keyword search across all fields
            if any(query_lower in str(v).lower() for v in data.values()):
                results.append(data)
        
        return results
    
    async def list_all(self, domain: str) -> List[Dict]:
        """List all items in a domain"""
        domain_path = self.base_path / domain
        results = []
        
        for filepath in domain_path.glob("*.json"):
            with open(filepath, "r") as f:
                results.append(json.load(f))
        
        return results
    
    async def update(self, domain: str, key: str, updates: Dict[str, Any]):
        """Update existing item"""
        data = await self.retrieve(domain, key)
        if data:
            data.update(updates)
            data["_updated_at"] = datetime.utcnow().isoformat()
            await self.store(domain, key, data)
```

---

## Step 5: People Agent — Track Direct Reports

### Update `agents/people_agent.py`

```python
"""
People/Performance Agent - Track direct reports and feedback.
"""

import json
import uuid
from datetime import datetime
from config.settings import get_claude_client
from agents.base_agent import BaseAgent
from knowledge_base.kb_manager import KnowledgeBaseManager

class PeopleAgent(BaseAgent):
    """Track performance for direct reports"""

    subscribed_events = ["performance_note", "entity_detected"]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.kb = KnowledgeBaseManager()

    async def process_task(self, task):
        """Process performance-related tasks"""
        self.current_task = task
        await self.update_status("working")
        await self.db.update_task_status(task.task_id, "working")

        try:
            action = task.payload.get("action", "add_note")
            
            if action == "add_note":
                await self._handle_add_note(task)
            elif action == "calibration_summary":
                await self._handle_calibration(task)
            else:
                await self.report_blocked(task.task_id, f"Unknown action: {action}")
                return
            
            await self.db.update_task_status(task.task_id, "done")
            await self.update_status("idle")
        
        except Exception as e:
            print(f"[{self.agent_id}] Error: {e}")
            await self.report_blocked(task.task_id, str(e))

    async def _handle_add_note(self, task):
        """Add performance note for direct report"""
        person_name = task.payload.get("person_name")
        note_text = task.payload.get("note_text")
        
        if not person_name or not note_text:
            await self.report_blocked(task.task_id, "Missing person_name or note_text")
            return
        
        # Get or create person record
        person_data = await self.kb.retrieve("people", person_name)
        if not person_data:
            person_data = {
                "name": person_name,
                "notes": [],
                "created_at": datetime.utcnow().isoformat()
            }
        
        # Categorize note using Claude
        category = await self._categorize_note(note_text)
        
        # Add timestamped note
        person_data["notes"].append({
            "text": note_text,
            "category": category,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Store updated record
        await self.kb.store("people", person_name, person_data)
        
        # Report result
        await self.report_result(task.task_id, {
            "person": person_name,
            "note_added": True,
            "category": category
        })
        
        # Log action
        await self.db.log_action(
            self.agent_id,
            "performance_note_added",
            {"person": person_name, "category": category},
            "success"
        )

    async def _categorize_note(self, note_text: str) -> str:
        """Use Claude to categorize the note"""
        client = get_claude_client()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=50,
            system="Categorize this performance note as one of: strength, growth_area, accomplishment, observation. Return only the category.",
            messages=[{"role": "user", "content": note_text}]
        )
        
        category = response.content[0].text.strip().lower()
        valid_categories = ["strength", "growth_area", "accomplishment", "observation"]
        return category if category in valid_categories else "observation"

    async def _handle_calibration(self, task):
        """Generate calibration summary for person"""
        person_name = task.payload.get("person_name")
        
        # Get person data
        person_data = await self.kb.retrieve("people", person_name)
        if not person_data:
            await self.report_blocked(task.task_id, f"No data found for {person_name}")
            return
        
        # Use Claude to generate summary
        summary = await self._generate_summary(person_name, person_data)
        
        # Store summary
        person_data["calibration_summary"] = summary
        person_data["calibration_date"] = datetime.utcnow().isoformat()
        await self.kb.store("people", person_name, person_data)
        
        # Report result
        await self.report_result(task.task_id, {
            "person": person_name,
            "summary": summary
        })

    async def _generate_summary(self, person_name: str, person_data: dict) -> str:
        """Use Claude to generate calibration summary"""
        notes = person_data.get("notes", [])
        notes_text = "\n".join([f"- [{n['category']}] {n['text']}" for n in notes])
        
        client = get_claude_client()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            system="Generate a professional calibration summary based on performance notes.",
            messages=[{
                "role": "user",
                "content": f"Generate calibration summary for {person_name}:\n{notes_text}"
            }]
        )
        
        return response.content[0].text
```

---

## Step 6: Org Agent — Store/Retrieve Procedures

### Update `agents/org_agent.py`

```python
"""
Org Knowledge Agent - Store and retrieve organizational procedures.
"""

from agents.base_agent import BaseAgent
from knowledge_base.kb_manager import KnowledgeBaseManager

class OrgKnowledgeAgent(BaseAgent):
    """Manage organizational knowledge base"""

    subscribed_events = ["org_knowledge_signal", "query_org"]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.kb = KnowledgeBaseManager()

    async def process_task(self, task):
        """Process org knowledge tasks"""
        self.current_task = task
        await self.update_status("working")
        await self.db.update_task_status(task.task_id, "working")

        try:
            action = task.payload.get("action", "store")
            
            if action == "store":
                await self._handle_store(task)
            elif action == "retrieve":
                await self._handle_retrieve(task)
            else:
                await self.report_blocked(task.task_id, f"Unknown action: {action}")
                return
            
            await self.db.update_task_status(task.task_id, "done")
            await self.update_status("idle")
        
        except Exception as e:
            print(f"[{self.agent_id}] Error: {e}")
            await self.report_blocked(task.task_id, str(e))

    async def _handle_store(self, task):
        """Store org knowledge"""
        title = task.payload.get("title")
        content = task.payload.get("content")
        category = task.payload.get("category", "procedure")
        
        if not title or not content:
            await self.report_blocked(task.task_id, "Missing title or content")
            return
        
        # Store in knowledge base
        await self.kb.store("org", title, {
            "title": title,
            "content": content,
            "category": category,
            "keywords": task.payload.get("keywords", [])
        })
        
        await self.report_result(task.task_id, {
            "action": "stored",
            "title": title
        })
        
        await self.db.log_action(
            self.agent_id,
            "org_knowledge_stored",
            {"title": title, "category": category},
            "success"
        )

    async def _handle_retrieve(self, task):
        """Retrieve org knowledge"""
        query = task.payload.get("query")
        
        if not query:
            await self.report_blocked(task.task_id, "Missing query")
            return
        
        # Search knowledge base
        results = await self.kb.search("org", query)
        
        if results:
            answer = "\n\n".join([
                f"**{r['title']}**\n{r['content']}"
                for r in results[:3]
            ])
        else:
            answer = f"No information found for: {query}"
        
        await self.report_result(task.task_id, {
            "query": query,
            "answer": answer,
            "results_count": len(results)
        })
```

---

## Step 7: Project Agent — Track Projects

### Update `agents/project_agent.py`

```python
"""
Project Agent - Track projects and ideas dynamically.
"""

from agents.base_agent import BaseAgent
from knowledge_base.kb_manager import KnowledgeBaseManager
from datetime import datetime

class ProjectAgent(BaseAgent):
    """Track projects and ideas"""

    subscribed_events = ["project_signal", "project_update"]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.kb = KnowledgeBaseManager()

    async def process_task(self, task):
        """Process project tasks"""
        self.current_task = task
        await self.update_status("working")
        await self.db.update_task_status(task.task_id, "working")

        try:
            action = task.payload.get("action", "create")
            
            if action == "create":
                await self._handle_create(task)
            elif action == "update":
                await self._handle_update(task)
            elif action == "status":
                await self._handle_status(task)
            else:
                await self.report_blocked(task.task_id, f"Unknown action: {action}")
                return
            
            await self.db.update_task_status(task.task_id, "done")
            await self.update_status("idle")
        
        except Exception as e:
            print(f"[{self.agent_id}] Error: {e}")
            await self.report_blocked(task.task_id, str(e))

    async def _handle_create(self, task):
        """Create new project"""
        name = task.payload.get("name")
        description = task.payload.get("description", "")
        status = task.payload.get("status", "idea")
        
        if not name:
            await self.report_blocked(task.task_id, "Missing project name")
            return
        
        # Store in knowledge base
        await self.kb.store("projects", name, {
            "name": name,
            "description": description,
            "status": status,
            "decisions": [],
            "next_steps": [],
            "last_activity": datetime.utcnow().isoformat(),
            "created_at": datetime.utcnow().isoformat()
        })
        
        await self.report_result(task.task_id, {
            "action": "created",
            "project": name,
            "status": status
        })
        
        await self.db.log_action(
            self.agent_id,
            "project_created",
            {"project": name, "status": status},
            "success"
        )

    async def _handle_update(self, task):
        """Update existing project"""
        name = task.payload.get("name")
        update_text = task.payload.get("update", "")
        
        # Get project
        project = await self.kb.retrieve("projects", name)
        if not project:
            await self.report_blocked(task.task_id, f"Project {name} not found")
            return
        
        # Add update
        project["last_activity"] = datetime.utcnow().isoformat()
        project.setdefault("updates", []).append({
            "text": update_text,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Store updated project
        await self.kb.store("projects", name, project)
        
        await self.report_result(task.task_id, {
            "action": "updated",
            "project": name
        })

    async def _handle_status(self, task):
        """Get project status"""
        name = task.payload.get("name")
        
        # Get project
        project = await self.kb.retrieve("projects", name)
        if not project:
            await self.report_blocked(task.task_id, f"Project {name} not found")
            return
        
        status_text = f"""
PROJECT: {project['name']}
Status: {project.get('status')}
Last Activity: {project.get('last_activity')}
Description: {project.get('description')}
Next Steps: {', '.join(project.get('next_steps', []))}
"""
        
        await self.report_result(task.task_id, {
            "project": name,
            "status": status_text
        })
```

---

## Testing Phase 2

After implementing, test this flow:

```bash
# 1. Start system
set -a; source .env; set +a
python3 main.py

# 2. Natural language contact creation
> I just had a meeting with Sujeet, he is the PM for beauty cx at Zalando. His email is sujeet.mathew.jose@zalando.de
✓ Should create contact with all details extracted

# 3. Performance note
> Add note for John: delivered the search feature two days ahead of schedule
✓ Should create performance note

# 4. Org knowledge
> Save this: to access Workday, go to workday.com and use your company SSO login
✓ Should store procedure

# 5. Project tracking
> New project idea: build AI monitoring dashboard for mobile team
✓ Should create project

# 6. Query
> What do I know about Sujeet?
✓ Should search and return contact info

> How do I access Workday?
✓ Should search and return procedure
```

---

## What Comes Next

After Phase 2 is complete:
- **Phase 3** adds four full knowledge domains with unified search
- **Phase 4** adds Gmail/Chat integration and dashboard

---

## Key Implementation Notes

1. **Always use DatabaseInterface abstraction** — never call SQLite directly
2. **Confirm low-confidence decisions** — ask user before creating records
3. **Log everything** — every agent action to audit trail
4. **Keep skeletons** — don't remove agent stubs, just implement them
5. **Test after each step** — don't wait until the end
6. **Use AGENT_MODELS from settings** — for consistent model selection
7. **Extract metadata** — store creation/update timestamps on everything

---

## Files Summary

**New files:**
- `agents/nlp_router.py`
- `knowledge_base/kb_manager.py`

**Updated files:**
- `main.py` — NLP routing and natural language CLI
- `config/settings.py` — AGENT_MODELS config
- `agents/ingestion_agent.py` — Full implementation
- `agents/people_agent.py` — Full implementation
- `agents/org_agent.py` — Full implementation
- `agents/project_agent.py` — Full implementation

**Tests:**
- `tests/test_nlp_router.py`
- `tests/test_ingestion_agent.py`
- `tests/test_people_agent.py`

---

Ready to start building? Let's go! 🚀
