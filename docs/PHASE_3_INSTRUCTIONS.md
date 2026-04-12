# Phase 3: Knowledge Domains

## Overview

Phase 3 implements the four knowledge domains that make the orchestrator truly useful:

1. **People/Performance Agent** — Direct reports, calibration notes, feedback, patterns
2. **Org Knowledge Agent** — Procedures, policies, credentials, "how do I" answers
3. **Project Agent** — Ideas, status, last activity, follow-ups, decisions
4. **Knowledge Base** — Unified search across all domains with embeddings

**Goal:** You have a complete knowledge management system across all four domains with intelligent querying.

---

## Architecture

### Knowledge Domains

```
Orchestrator
    ├── Contacts Agent
    │   └── People profiles (interactions, last seen, notes)
    │
    ├── People/Performance Agent
    │   └── Direct reports (feedback, calibration, growth areas)
    │
    ├── Org Knowledge Agent
    │   └── Procedures, credentials, office info
    │
    ├── Project Agent
    │   └── Projects, status, decisions, timeline
    │
    └── Knowledge Base
        └── Unified search + embeddings
```

### Data Models

Each domain stores structured data with full-text search + semantic search.

---

## Step 1: People/Performance Agent

### Purpose
Track your direct reports and their professional development:
- Performance feedback and calibration notes
- Growth areas and development plans
- One-on-one meeting notes
- Promotion readiness, skill gaps, achievements

### Implementation

#### 1.1 Data Model
```python
# database/models.py - Add new model

@dataclass
class DirectReport:
    """Track direct report profile and feedback"""
    report_id: str
    name: str
    email: str
    title: str
    start_date: datetime
    manager_id: str  # Your employee ID
    
    # Feedback & calibration
    calibration_notes: Optional[str]
    performance_rating: Optional[str]  # "exceeds", "meets", "below", etc
    feedback_history: List[str]  # Previous feedback entries
    
    # Development
    growth_areas: List[str]
    strengths: List[str]
    development_plan: Optional[str]
    
    # Meetings
    last_1on1: Optional[datetime]
    upcoming_1on1: Optional[datetime]
    
    created_at: datetime
    updated_at: datetime
```

#### 1.2 Database Methods
```python
# database/base.py - Add to DatabaseInterface

async def create_direct_report(self, report_id, name, email, title, manager_id):
    """Create direct report record"""
    pass

async def get_direct_report(self, report_id):
    """Get report details"""
    pass

async def list_direct_reports(self, manager_id):
    """Get all reports for a manager"""
    pass

async def add_feedback(self, report_id, feedback_text, category):
    """Add feedback entry to history"""
    pass

async def update_calibration(self, report_id, rating, notes):
    """Update calibration data"""
    pass

async def add_development_goal(self, report_id, goal):
    """Add development plan item"""
    pass
```

#### 1.3 SQLite Implementation
```python
# database/sqlite_impl.py

async def create_direct_report(self, report_id, name, email, title, manager_id):
    now = datetime.utcnow()
    await self.conn.execute(
        """INSERT INTO direct_reports 
           (report_id, name, email, title, manager_id, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (report_id, name, email, title, manager_id, now.isoformat(), now.isoformat())
    )
    await self.conn.commit()

async def add_feedback(self, report_id, feedback_text, category):
    """Append feedback to history"""
    feedback_id = str(uuid.uuid4())
    now = datetime.utcnow()
    await self.conn.execute(
        """INSERT INTO feedback_history 
           (feedback_id, report_id, text, category, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (feedback_id, report_id, feedback_text, category, now.isoformat())
    )
    await self.conn.commit()
```

#### 1.4 People Agent
```python
# agents/people_agent.py

SYSTEM_PROMPT = """You are the People Agent. You manage performance feedback and development for direct reports.

When given feedback, extract:
- Who is it about? (name, email)
- What category? (performance, behavior, achievement, growth)
- What is the feedback?
- Any growth areas identified?
- Any strengths shown?

Return JSON with structured feedback.
"""

class PeopleAgent(BaseAgent):
    subscribed_events = ["performance_note", "calibration_signal", "feedback_added"]
    
    async def process_task(self, task):
        """Process performance or feedback update"""
        action = task.payload.get("action")
        
        if action == "add_feedback":
            await self._handle_feedback(task)
        elif action == "update_calibration":
            await self._handle_calibration(task)
        elif action == "update_1on1":
            await self._handle_1on1(task)
    
    async def _handle_feedback(self, task):
        """Add performance feedback"""
        report_id = task.payload.get("report_id")
        feedback_text = task.payload.get("feedback")
        
        # Use Claude to structure feedback
        structured = await self._structure_feedback(feedback_text)
        
        # Store feedback
        await self.db.add_feedback(
            report_id,
            feedback_text,
            structured.get("category")
        )
        
        # Log action
        await self.db.log_action(
            self.agent_id,
            "feedback_added",
            {"report_id": report_id, "category": structured.get("category")},
            "success"
        )
        
        # Mark task done
        await self.db.update_task_status(task.task_id, "done")
    
    async def _structure_feedback(self, text):
        """Use Claude to structure free-form feedback"""
        client = get_claude_client()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": text}]
        )
        
        return json.loads(response.content[0].text)
    
    async def generate_1on1_agenda(self, report_id):
        """Generate 1-on-1 agenda based on recent feedback"""
        report = await self.db.get_direct_report(report_id)
        feedback_history = await self.db.get_feedback_history(report_id, limit=10)
        
        # Use Claude to generate agenda
        client = get_claude_client()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system="You are an expert manager. Generate a 1-on-1 agenda.",
            messages=[
                {
                    "role": "user",
                    "content": f"""Generate a 1-on-1 agenda for {report.name}.
Recent feedback: {feedback_history}
Focus areas: {report.growth_areas}"""
                }
            ]
        )
        
        return response.content[0].text
```

---

## Step 2: Org Knowledge Agent

### Purpose
Store and retrieve organizational knowledge:
- Procedures and processes ("How do I onboard a new person?")
- Policies and guidelines
- Credentials and access info (securely)
- Office info (locations, hours, contacts)

### Implementation

#### 2.1 Data Model
```python
@dataclass
class OrgKnowledge:
    """Organizational knowledge entry"""
    knowledge_id: str
    title: str
    category: str  # "procedure", "policy", "credential", "office"
    content: str
    
    # For search
    tags: List[str]
    last_updated: datetime
    updated_by: str
    
    # For access control
    access_level: str  # "public", "team", "secret"
    created_at: datetime
```

#### 2.2 Database Methods
```python
# database/base.py

async def create_knowledge(self, knowledge_id, title, category, content, tags, access_level):
    """Store organizational knowledge"""
    pass

async def search_knowledge(self, query: str, category: Optional[str] = None):
    """Full-text search of knowledge base"""
    pass

async def get_knowledge_by_tag(self, tag):
    """Get all knowledge with a tag"""
    pass

async def update_knowledge(self, knowledge_id, **updates):
    """Update knowledge entry"""
    pass
```

#### 2.3 Org Agent
```python
# agents/org_agent.py

SYSTEM_PROMPT = """You are the Org Knowledge Agent. You help with organizational procedures and information.

When asked a question, first try to find the answer in stored knowledge.
If found, surface it. If not found, ask the user to provide it.

When given new knowledge, extract:
- Title: What is this about?
- Category: procedure/policy/credential/office
- Tags: searchable tags
- Content: The actual information
"""

class OrgAgent(BaseAgent):
    subscribed_events = ["org_query", "procedure_update"]
    
    async def process_task(self, task):
        """Process org knowledge tasks"""
        action = task.payload.get("action")
        
        if action == "store_procedure":
            await self._store_procedure(task)
        elif action == "query":
            await self._answer_query(task)
    
    async def _store_procedure(self, task):
        """Store a new procedure or policy"""
        text = task.payload.get("text")
        category = task.payload.get("category", "procedure")
        
        # Use Claude to extract structure
        structured = await self._extract_knowledge(text, category)
        
        # Store in database
        knowledge_id = str(uuid.uuid4())
        await self.db.create_knowledge(
            knowledge_id,
            structured["title"],
            category,
            structured["content"],
            structured["tags"],
            "public"
        )
        
        await self.db.log_action(
            self.agent_id,
            "procedure_stored",
            {"knowledge_id": knowledge_id, "title": structured["title"]},
            "success"
        )
        
        await self.db.update_task_status(task.task_id, "done")
    
    async def _answer_query(self, task):
        """Answer organizational questions"""
        query = task.payload.get("query")
        
        # Search knowledge base
        results = await self.db.search_knowledge(query)
        
        if results:
            # Format results and show to user
            response = "Found:\n" + "\n".join([r.title for r in results])
        else:
            response = f"No knowledge found for: {query}"
        
        await self.report_result(task.task_id, {"answer": response})
        await self.db.update_task_status(task.task_id, "done")
    
    async def _extract_knowledge(self, text, category):
        """Use Claude to extract structured knowledge"""
        client = get_claude_client()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": text}]
        )
        
        return json.loads(response.content[0].text)
```

---

## Step 3: Project Agent

### Purpose
Track projects, ideas, status, decisions, and timeline:
- Project status and health
- Key decisions and rationale
- Next steps and follow-ups
- Timeline and milestones
- Related people and contacts

### Implementation

#### 3.1 Data Model
```python
@dataclass
class Project:
    """Project tracking"""
    project_id: str
    name: str
    description: str
    status: str  # "idea", "active", "paused", "completed"
    
    # Details
    owner_id: str  # Who owns this project
    team: List[str]  # Team member IDs
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    
    # Context
    goals: List[str]
    key_decisions: List[str]
    blockers: List[str]
    next_steps: List[str]
    
    # Timeline
    last_activity: datetime
    last_update: str
    
    created_at: datetime
```

#### 3.2 Project Agent
```python
# agents/project_agent.py

class ProjectAgent(BaseAgent):
    subscribed_events = ["project_update", "topic_detected"]
    
    async def process_task(self, task):
        """Process project updates"""
        action = task.payload.get("action")
        
        if action == "create_project":
            await self._create_project(task)
        elif action == "update_status":
            await self._update_status(task)
        elif action == "add_decision":
            await self._add_decision(task)
        elif action == "add_blocker":
            await self._add_blocker(task)
        elif action == "add_next_step":
            await self._add_next_step(task)
    
    async def _create_project(self, task):
        """Create new project"""
        payload = task.payload
        project_id = str(uuid.uuid4())
        
        project = await self.db.create_project(
            project_id,
            payload.get("name"),
            payload.get("description"),
            "idea",  # Start as idea
            payload.get("owner_id")
        )
        
        await self.report_result(task.task_id, {
            "project_id": project.project_id,
            "name": project.name,
            "status": project.status
        })
        
        await self.db.update_task_status(task.task_id, "done")
    
    async def _update_status(self, task):
        """Update project status"""
        project_id = task.payload.get("project_id")
        new_status = task.payload.get("status")
        
        project = await self.db.update_project(
            project_id,
            status=new_status,
            last_activity=datetime.utcnow()
        )
        
        await self.report_result(task.task_id, {
            "project_id": project.project_id,
            "status": project.status
        })
        
        await self.db.update_task_status(task.task_id, "done")
    
    async def generate_project_summary(self, project_id):
        """Generate visual summary of project"""
        project = await self.db.get_project(project_id)
        
        summary = f"""
PROJECT: {project.name}
Status: {project.status}
Owner: {project.owner_id}
Team: {', '.join(project.team)}

GOALS:
{chr(10).join('  • ' + g for g in project.goals)}

BLOCKERS:
{chr(10).join('  • ' + b for b in project.blockers)}

NEXT STEPS:
{chr(10).join('  • ' + s for s in project.next_steps)}

KEY DECISIONS:
{chr(10).join('  • ' + d for d in project.key_decisions)}

Last Activity: {project.last_activity}
"""
        return summary
```

---

## Step 4: Knowledge Base with Search

### Purpose
Unified search across all knowledge domains with semantic understanding.

### Implementation

#### 4.1 Embedding Manager
```python
# knowledge_base/embeddings.py

from anthropic import Anthropic

class EmbeddingManager:
    """Manage embeddings for semantic search"""
    
    def __init__(self, client):
        self.client = client
    
    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for text using Claude API (or external service)"""
        # Note: Claude API doesn't have embeddings yet
        # For now, use simple TF-IDF or cosine similarity
        # Future: Use OpenAI embeddings or other service
        pass
    
    async def search_similar(self, query: str, documents: List[dict], top_k: int = 5):
        """Find most similar documents to query"""
        # For Phase 3, use keyword search + Claude ranking
        # Future: Use vector similarity search
        pass
```

#### 4.2 Knowledge Base Manager
```python
# knowledge_base/kb_manager.py

class KBManager:
    """Unified knowledge base across all domains"""
    
    def __init__(self, db, embeddings):
        self.db = db
        self.embeddings = embeddings
    
    async def search(self, query: str, domains: Optional[List[str]] = None):
        """Search across all knowledge domains"""
        results = {
            "contacts": [],
            "people": [],
            "org": [],
            "projects": []
        }
        
        # Search each domain
        if not domains or "contacts" in domains:
            results["contacts"] = await self.db.list_contacts()
            results["contacts"] = self._filter_by_query(results["contacts"], query)
        
        if not domains or "people" in domains:
            results["people"] = await self.db.list_direct_reports()
            results["people"] = self._filter_by_query(results["people"], query)
        
        if not domains or "org" in domains:
            results["org"] = await self.db.search_knowledge(query)
        
        if not domains or "projects" in domains:
            results["projects"] = await self.db.list_projects()
            results["projects"] = self._filter_by_query(results["projects"], query)
        
        return results
    
    def _filter_by_query(self, items, query):
        """Simple keyword filter (future: semantic search)"""
        query_lower = query.lower()
        return [
            item for item in items
            if query_lower in str(item).lower()
        ]
```

---

## Step 5: CLI Integration

### New Commands

```bash
# People/Performance
> add feedback for Alice: "Great work on the Q2 planning, showed strong leadership"
> show 1-on-1 agenda for Alice
> calibration Alice: exceeds expectations

# Org Knowledge
> store procedure: "To request access to Jira, email tech-team@company.com"
> how do I add a new developer?
> show credentials for aws

# Projects
> create project "Beauty CX 2025" for Sujeet
> update project status for beauty-cx to active
> add blocker: waiting for design review
> add next step: schedule sync with team

# Global Search
> search: "Beauty project"
> find: Alice
```

---

## Phase 3 Checklist

- [ ] People Agent: Create DirectReport model
- [ ] People Agent: Add database methods
- [ ] People Agent: Implement feedback storage
- [ ] People Agent: Implement calibration tracking
- [ ] People Agent: Generate 1-on-1 agendas
- [ ] Org Agent: Create OrgKnowledge model
- [ ] Org Agent: Implement full-text search
- [ ] Org Agent: Store procedures and policies
- [ ] Project Agent: Create Project model
- [ ] Project Agent: Track project status
- [ ] Project Agent: Track decisions and blockers
- [ ] Knowledge Base: Implement unified search
- [ ] CLI: Add commands for each domain
- [ ] Tests: Test each agent thoroughly

---

## Phase 3 Success Criteria

✅ **People Management Works**
- Add feedback for direct reports
- Track calibration and ratings
- Generate 1-on-1 agendas
- View performance history

✅ **Org Knowledge Works**
- Store procedures and policies
- Search organizational knowledge
- Find answers to "how do I..." questions
- Access office information

✅ **Project Tracking Works**
- Create and track projects
- Add decisions, blockers, next steps
- See project timeline and status
- Relate people to projects

✅ **Unified Search Works**
- Search across all domains
- Find people, projects, knowledge
- Get relevant results quickly
- Natural language queries

---

## Database Schema Changes

```sql
CREATE TABLE direct_reports (
    report_id TEXT PRIMARY KEY,
    name TEXT,
    email TEXT,
    title TEXT,
    manager_id TEXT,
    calibration_notes TEXT,
    performance_rating TEXT,
    growth_areas TEXT,  -- JSON array
    strengths TEXT,     -- JSON array
    last_1on1 TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE feedback_history (
    feedback_id TEXT PRIMARY KEY,
    report_id TEXT,
    text TEXT,
    category TEXT,
    created_at TEXT,
    FOREIGN KEY (report_id) REFERENCES direct_reports(report_id)
);

CREATE TABLE org_knowledge (
    knowledge_id TEXT PRIMARY KEY,
    title TEXT,
    category TEXT,
    content TEXT,
    tags TEXT,  -- JSON array
    access_level TEXT,
    updated_by TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE projects (
    project_id TEXT PRIMARY KEY,
    name TEXT,
    description TEXT,
    status TEXT,
    owner_id TEXT,
    team TEXT,  -- JSON array
    goals TEXT,  -- JSON array
    key_decisions TEXT,  -- JSON array
    blockers TEXT,  -- JSON array
    next_steps TEXT,  -- JSON array
    start_date TEXT,
    end_date TEXT,
    last_activity TEXT,
    created_at TEXT
);
```

---

## Next Steps After Phase 3

Phase 4 adds full monitoring and integrations:
- Gmail integration (auto-ingest emails)
- Google Chat integration (monitor spaces and DMs)
- Dashboard to see all agents and their status
- Notifications when agents are blocked
- Journal Agent for project timelines

See `PHASE_4_INSTRUCTIONS.md` for details.
