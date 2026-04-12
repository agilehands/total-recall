# Phase 4: Full Monitoring + Google Integrations

## Overview

Phase 4 makes the orchestrator fully autonomous — it monitors your work life without you feeding it manually:

1. **Gmail Integration** — Ingestion Agent reads your emails, extracts context
2. **Google Chat Integration** — Monitor Spaces and DMs, extract decisions and action items
3. **Dashboard** — Web UI to see all agents, their status, what they're working on
4. **Notifications** — Get alerted when agents are blocked or workflows complete
5. **Journal Agent** — Visual timeline per project with decisions and milestones

**Goal:** System monitors your work automatically. You just work; the system learns and organizes.

---

## Architecture

```
Gmail (OAuth)
    ↓
Ingestion Agent (reads, extracts entities)
    ↓
Agents (update contacts, projects, knowledge)
    ↓
Dashboard (visualizes everything)

Google Chat (OAuth)
    ↓
Same pipeline

Calendar
    ↓
Same pipeline
```

### Autonomous Flow

1. **Gmail arrives** → Ingestion Agent reads it
2. **Extracts entities** → People, projects, decisions
3. **Routes to agents** → Contacts, Project Agent, Org Agent
4. **Updates knowledge** → Database updated
5. **Dashboard refreshes** → You see changes in real-time
6. **If blocked** → You get notified

---

## Step 1: Gmail Integration

### Setup

1. **Create OAuth App** in Google Cloud Console
   - Create credentials (OAuth 2.0 Client ID)
   - Download credentials.json

2. **Install libraries**
   ```bash
   pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
   ```

3. **Permissions needed**
   - `https://www.googleapis.com/auth/gmail.readonly` (read emails)
   - `https://www.googleapis.com/auth/gmail.modify` (label emails)

### Implementation

#### 1.1 Gmail Reader
```python
# agents/gmail_reader.py

from google.oauth2.service_account import Credentials
from google.auth.transport.requests import Request
from google.auth.oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import base64
from email.mime.text import MIMEText

class GmailReader:
    """Read and process Gmail messages"""
    
    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
    
    def __init__(self, credentials_path):
        self.service = self._build_service(credentials_path)
        self.processed_emails = set()  # Track already processed
    
    def _build_service(self, credentials_path):
        """Build Gmail service with OAuth"""
        flow = InstalledAppFlow.from_client_secrets_file(
            credentials_path,
            self.SCOPES
        )
        creds = flow.run_local_server(port=0)
        return build('gmail', 'v1', credentials=creds)
    
    async def get_unread_emails(self, max_results=10):
        """Get unread emails"""
        results = self.service.users().messages().list(
            userId='me',
            q='is:unread',
            maxResults=max_results
        ).execute()
        
        messages = results.get('messages', [])
        emails = []
        
        for msg in messages:
            email_data = self.service.users().messages().get(
                userId='me',
                id=msg['id'],
                format='full'
            ).execute()
            
            emails.append(self._parse_email(email_data))
        
        return emails
    
    def _parse_email(self, email_data):
        """Extract email details"""
        headers = email_data['payload']['headers']
        body = self._get_email_body(email_data['payload'])
        
        return {
            "id": email_data['id'],
            "subject": next((h['value'] for h in headers if h['name'] == 'Subject'), ''),
            "from": next((h['value'] for h in headers if h['name'] == 'From'), ''),
            "to": next((h['value'] for h in headers if h['name'] == 'To'), ''),
            "date": next((h['value'] for h in headers if h['name'] == 'Date'), ''),
            "body": body,
            "labels": email_data.get('labelIds', [])
        }
    
    def _get_email_body(self, payload):
        """Extract email body"""
        if 'parts' in payload:
            # Multipart email
            parts = payload['parts']
            text_part = next((p for p in parts if p['mimeType'] == 'text/plain'), None)
            if text_part:
                data = text_part['body'].get('data', '')
        else:
            # Simple email
            data = payload['body'].get('data', '')
        
        if data:
            return base64.urlsafe_b64decode(data).decode('utf-8')
        return ''
    
    async def mark_as_processed(self, email_id):
        """Mark email as processed (add label)"""
        self.service.users().messages().modify(
            userId='me',
            id=email_id,
            body={'addLabelIds': ['CATEGORY_PERSONAL']}  # Or custom label
        ).execute()
```

#### 1.2 Integrate Gmail with Ingestion Agent
```python
# agents/ingestion_agent.py - Update

class IngestionAgent(BaseAgent):
    
    async def monitor_gmail(self):
        """Periodically check for new emails and ingest"""
        gmail_reader = GmailReader(GMAIL_CREDENTIALS_PATH)
        
        while True:
            try:
                # Get unread emails
                emails = await gmail_reader.get_unread_emails(max_results=5)
                
                for email in emails:
                    # Check if already processed
                    if email['id'] in self.processed_emails:
                        continue
                    
                    # Create ingestion task
                    task_id = str(uuid.uuid4())
                    await self.db.create_task(
                        task_id,
                        None,
                        "ingestion",
                        {
                            "text": f"{email['subject']}\n\n{email['body']}",
                            "source": "gmail",
                            "email_id": email['id'],
                            "from": email['from'],
                            "subject": email['subject']
                        }
                    )
                    
                    # Trigger ingestion
                    await self.pubsub_client.publish("ingestion_signal", {
                        "task_id": task_id,
                        "source": "gmail"
                    })
                    
                    # Mark as processed
                    self.processed_emails.add(email['id'])
                    await gmail_reader.mark_as_processed(email['id'])
                
                # Check every 5 minutes
                await asyncio.sleep(300)
                
            except Exception as e:
                print(f"[Ingestion] Error reading Gmail: {e}")
                await asyncio.sleep(60)
```

#### 1.3 Testing
```python
# tests/test_gmail_integration.py

async def test_gmail_read_emails():
    """Test: Can read Gmail emails?"""
    reader = GmailReader(GMAIL_CREDENTIALS_PATH)
    emails = await reader.get_unread_emails()
    
    assert len(emails) > 0
    assert "subject" in emails[0]
    assert "body" in emails[0]
    assert "from" in emails[0]

async def test_gmail_extract_entities():
    """Test: Can extract entities from email?"""
    email_body = "Hi, Sujeet (sujeet@company.com) wants to discuss the Beauty CX project roadmap."
    
    entities = await ingestion_agent.extract_entities(email_body)
    
    assert "Sujeet" in [p["name"] for p in entities["people"]]
    assert "Beauty CX" in entities["projects"]
```

---

## Step 2: Google Chat Integration

### Setup

1. **Create OAuth App** for Google Chat
   - Add scopes: `chat.messages.readonly`, `chat.spaces.readonly`

2. **Create webhook** or use OAuth for reading

### Implementation

#### 2.1 Google Chat Reader
```python
# agents/chat_reader.py

from googleapiclient.discovery import build

class ChatReader:
    """Read Google Chat messages"""
    
    SCOPES = [
        'https://www.googleapis.com/auth/chat.messages.readonly',
        'https://www.googleapis.com/auth/chat.spaces.readonly'
    ]
    
    def __init__(self, credentials_path):
        self.service = build('chat', 'v1', credentials=self._get_creds())
    
    async def list_spaces(self):
        """List all Chat spaces you have access to"""
        results = self.service.spaces().list().execute()
        return results.get('spaces', [])
    
    async def get_space_messages(self, space_name, max_results=50):
        """Get recent messages from a space"""
        results = self.service.spaces().messages().list(
            parent=space_name,
            pageSize=max_results
        ).execute()
        
        messages = results.get('messages', [])
        return [self._parse_message(m) for m in messages]
    
    def _parse_message(self, msg):
        """Parse Chat message"""
        return {
            "id": msg.get('name'),
            "sender": msg.get('sender', {}).get('displayName'),
            "text": msg.get('text'),
            "timestamp": msg.get('createTime'),
            "thread": msg.get('thread', {}).get('name'),
            "reactions": msg.get('reactions', [])
        }
```

#### 2.2 Integrate with Ingestion Agent
```python
# In ingestion_agent.py

async def monitor_chat(self):
    """Monitor Google Chat spaces for important messages"""
    chat_reader = ChatReader(CHAT_CREDENTIALS_PATH)
    spaces = await chat_reader.list_spaces()
    
    while True:
        try:
            for space in spaces:
                messages = await chat_reader.get_space_messages(space['name'])
                
                for msg in messages:
                    if msg['id'] in self.processed_messages:
                        continue
                    
                    # Create ingestion task
                    task_id = str(uuid.uuid4())
                    await self.db.create_task(
                        task_id,
                        None,
                        "ingestion",
                        {
                            "text": msg['text'],
                            "source": "chat",
                            "message_id": msg['id'],
                            "sender": msg['sender'],
                            "space": space['displayName']
                        }
                    )
                    
                    # Trigger ingestion
                    await self.pubsub_client.publish("ingestion_signal", {
                        "task_id": task_id,
                        "source": "chat"
                    })
                    
                    self.processed_messages.add(msg['id'])
            
            # Check every 2 minutes
            await asyncio.sleep(120)
            
        except Exception as e:
            print(f"[Ingestion] Error reading Chat: {e}")
            await asyncio.sleep(60)
```

---

## Step 3: Dashboard (Web UI)

### Architecture

```
Frontend (React/Vue)
    ↓
FastAPI REST API
    ↓
Database
    ↓
Agents
```

### Implementation

#### 3.1 REST API Endpoints
```python
# main.py - Add new endpoints

from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles

@app.get("/api/status")
async def get_system_status():
    """Get overall system status"""
    agents = []
    for agent_id, agent in self.agents.items():
        status = await self.db.get_agent_status(agent_id)
        agents.append({
            "id": agent_id,
            "type": status.agent_type,
            "status": status.status,
            "current_task": status.current_task_id
        })
    
    return {"agents": agents, "timestamp": datetime.utcnow()}

@app.get("/api/agents/{agent_id}")
async def get_agent_details(agent_id: str):
    """Get detailed agent information"""
    status = await self.db.get_agent_status(agent_id)
    logs = await self.db.get_audit_logs(limit=20)
    logs = [log for log in logs if log.agent_id == agent_id]
    
    return {
        "agent_id": agent_id,
        "status": status.status,
        "current_task": status.current_task_id,
        "last_heartbeat": status.last_heartbeat,
        "recent_actions": [
            {
                "action": log.action,
                "outcome": log.outcome,
                "timestamp": log.timestamp
            }
            for log in logs
        ]
    }

@app.get("/api/dashboard")
async def get_dashboard_data():
    """Get comprehensive dashboard data"""
    contacts = await self.db.list_contacts()
    tasks = await self.db.get_tasks_by_status("pending")
    tasks += await self.db.get_tasks_by_status("working")
    logs = await self.db.get_audit_logs(limit=50)
    
    return {
        "contacts_count": len(contacts),
        "pending_tasks": len([t for t in tasks if t.status == "pending"]),
        "working_tasks": len([t for t in tasks if t.status == "working"]),
        "recent_activity": [
            {
                "action": log.action,
                "agent": log.agent_id,
                "outcome": log.outcome,
                "timestamp": log.timestamp
            }
            for log in logs
        ],
        "blocked_agents": await self._get_blocked_agents()
    }

@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket):
    """WebSocket for real-time dashboard updates"""
    await websocket.accept()
    
    while True:
        # Send status updates every 2 seconds
        status = await self.get_system_status()
        await websocket.send_json(status)
        await asyncio.sleep(2)
```

#### 3.2 Frontend Structure
```
frontend/
├── index.html
├── js/
│   ├── app.js
│   └── dashboard.js
└── css/
    └── style.css
```

```html
<!-- frontend/index.html -->

<!DOCTYPE html>
<html>
<head>
    <title>Personal Orchestrator - Dashboard</title>
    <link rel="stylesheet" href="css/style.css">
</head>
<body>
    <div class="dashboard">
        <header>
            <h1>🎯 Personal Orchestrator</h1>
            <div class="status" id="system-status">Ready</div>
        </header>
        
        <main>
            <!-- Agents Status -->
            <section class="agents">
                <h2>Agents</h2>
                <div id="agents-list"></div>
            </section>
            
            <!-- Tasks -->
            <section class="tasks">
                <h2>Tasks</h2>
                <div id="tasks-list"></div>
            </section>
            
            <!-- Recent Activity -->
            <section class="activity">
                <h2>Activity</h2>
                <div id="activity-log"></div>
            </section>
            
            <!-- Blocked Agents Alert -->
            <section class="alerts" id="alerts"></section>
        </main>
    </div>
    
    <script src="js/app.js"></script>
    <script src="js/dashboard.js"></script>
</body>
</html>
```

```javascript
// frontend/js/dashboard.js

class Dashboard {
    constructor() {
        this.ws = new WebSocket('ws://localhost:8000/ws/dashboard');
        this.ws.onmessage = (event) => this.updateDashboard(event.data);
    }
    
    updateDashboard(data) {
        const status = JSON.parse(data);
        
        // Update agents
        this.renderAgents(status.agents);
        
        // Update alerts
        this.checkBlockedAgents();
    }
    
    renderAgents(agents) {
        const list = document.getElementById('agents-list');
        list.innerHTML = agents.map(agent => `
            <div class="agent ${agent.status}">
                <h3>${agent.id}</h3>
                <p>Type: ${agent.type}</p>
                <p>Status: <span class="status-${agent.status}">${agent.status}</span></p>
            </div>
        `).join('');
    }
    
    checkBlockedAgents() {
        fetch('/api/dashboard')
            .then(r => r.json())
            .then(data => {
                if (data.blocked_agents.length > 0) {
                    this.showAlert(`${data.blocked_agents.length} agents blocked`);
                }
            });
    }
    
    showAlert(message) {
        const alerts = document.getElementById('alerts');
        const alert = document.createElement('div');
        alert.className = 'alert';
        alert.textContent = message;
        alerts.appendChild(alert);
    }
}

// Initialize
const dashboard = new Dashboard();
```

---

## Step 4: Notifications

### Implementation

#### 4.1 Notification System
```python
# agents/notification_agent.py

class NotificationAgent:
    """Send notifications when important events happen"""
    
    def __init__(self, db, pubsub):
        self.db = db
        self.pubsub = pubsub
    
    async def notify_agent_blocked(self, agent_id, task_id, reason):
        """Send notification when agent is blocked"""
        # Store notification
        await self.db.create_notification(
            "agent_blocked",
            f"Agent {agent_id} blocked: {reason}",
            task_id=task_id
        )
        
        # Send via multiple channels
        await self.notify_slack(f"🚨 {agent_id} blocked: {reason}")
        await self.notify_email(f"Agent blocked", f"{agent_id}: {reason}")
    
    async def notify_workflow_complete(self, workflow_id, results):
        """Send notification when workflow completes"""
        message = f"✓ Workflow completed with results: {results}"
        
        await self.notify_slack(message)
        await self.notify_email("Workflow Complete", message)
    
    async def notify_slack(self, message):
        """Send Slack notification"""
        # Use Slack Webhook
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if webhook_url:
            requests.post(webhook_url, json={"text": message})
    
    async def notify_email(self, subject, body):
        """Send email notification"""
        # Use SMTP
        pass
```

#### 4.2 Wire into Agents
```python
# When agent blocks
await self.report_blocked(task_id, reason)

# In BaseAgent.report_blocked
async def report_blocked(self, task_id: str, reason: str):
    """Agent is stuck — orchestrator will decide next step"""
    await self.db.update_task_status(task_id, "blocked", reason)
    await self.update_status("blocked")
    
    # NEW: Notify
    await notification_agent.notify_agent_blocked(
        self.agent_id,
        task_id,
        reason
    )
    
    # Publish blocked event so orchestrator knows
    await self.pubsub_client.publish("agent_blocked", {
        "agent_id": self.agent_id,
        "task_id": task_id,
        "reason": reason
    })
```

---

## Step 5: Journal Agent

### Purpose
Create a visual timeline per project with:
- Decisions made
- Milestones completed
- Key conversations
- Timeline view

### Implementation

#### 5.1 Journal Entry Model
```python
@dataclass
class JournalEntry:
    """Project journal entry"""
    entry_id: str
    project_id: str
    title: str
    content: str
    entry_type: str  # "decision", "milestone", "note", "conversation"
    
    related_people: List[str]  # Contact IDs
    attachments: List[str]  # File paths or URLs
    
    created_at: datetime
    tags: List[str]
```

#### 5.2 Journal Agent
```python
# agents/journal_agent.py

class JournalAgent(BaseAgent):
    """Create and manage project journals"""
    
    async def process_task(self, task):
        """Process journal entries"""
        action = task.payload.get("action")
        
        if action == "add_entry":
            await self._add_journal_entry(task)
        elif action == "create_timeline":
            await self._generate_timeline(task)
    
    async def _add_journal_entry(self, task):
        """Add entry to project journal"""
        project_id = task.payload.get("project_id")
        title = task.payload.get("title")
        content = task.payload.get("content")
        entry_type = task.payload.get("type", "note")
        
        # Use Claude to enhance and categorize
        enhanced = await self._enhance_entry(content)
        
        # Store entry
        entry_id = str(uuid.uuid4())
        await self.db.create_journal_entry(
            entry_id,
            project_id,
            title,
            enhanced["content"],
            enhanced["type"]
        )
        
        await self.report_result(task.task_id, {
            "entry_id": entry_id,
            "type": enhanced["type"]
        })
    
    async def _generate_timeline(self, project_id):
        """Generate visual timeline for project"""
        entries = await self.db.get_journal_entries_for_project(project_id)
        
        # Sort by date
        entries = sorted(entries, key=lambda e: e.created_at)
        
        timeline = "PROJECT TIMELINE\n"
        timeline += "=" * 50 + "\n\n"
        
        for entry in entries:
            timeline += f"{entry.created_at.strftime('%Y-%m-%d')}\n"
            timeline += f"[{entry.entry_type.upper()}] {entry.title}\n"
            timeline += f"{entry.content}\n"
            timeline += "-" * 50 + "\n\n"
        
        return timeline
```

---

## Phase 4 Checklist

- [ ] Gmail: Setup OAuth and credentials
- [ ] Gmail: Implement GmailReader class
- [ ] Gmail: Integrate with IngestionAgent
- [ ] Gmail: Test email reading
- [ ] Chat: Setup OAuth for Google Chat
- [ ] Chat: Implement ChatReader class
- [ ] Chat: Integrate with IngestionAgent
- [ ] Chat: Test Chat message reading
- [ ] Dashboard: Add REST API endpoints
- [ ] Dashboard: Create frontend HTML/CSS/JS
- [ ] Dashboard: WebSocket real-time updates
- [ ] Notifications: Setup Slack webhook
- [ ] Notifications: Setup email notifications
- [ ] Notifications: Wire into agents
- [ ] Journal: Implement JournalEntry model
- [ ] Journal: Implement JournalAgent
- [ ] Journal: Generate timeline views
- [ ] Tests: Test integrations thoroughly

---

## Phase 4 Success Criteria

✅ **Gmail Works**
- System reads your unread emails
- Extracts entities and context
- Routes to appropriate agents
- Marks emails as processed

✅ **Google Chat Works**
- System reads Chat spaces and DMs
- Monitors for important messages
- Extracts decisions and action items
- Doesn't duplicate processing

✅ **Dashboard Works**
- Web UI shows all agents and status
- Real-time updates via WebSocket
- Shows recent activity
- Visual alerts for blocked agents

✅ **Notifications Work**
- You get alerted when agents are blocked
- You get notified when workflows complete
- Slack and email notifications work
- Don't spam — only important alerts

✅ **Journal Works**
- Timeline view for each project
- Shows decisions and milestones
- Visualizes project progression
- Queryable by date and type

---

## Next Steps

Phase 4 is the final core phase. Future enhancements:

**Phase 4.5 (Advanced)**
- Slack integration (read messages directly)
- Jira integration (track issues)
- GitHub integration (track PRs and issues)
- Custom AI models for entity extraction
- Multi-user support

**Phase 5 (Mobile)**
- iOS app that talks to orchestrator
- Push notifications
- Quick actions from phone
- Offline mode with sync

---

## Environment Variables

```bash
# Gmail
GMAIL_CREDENTIALS_PATH=/path/to/gmail_credentials.json

# Google Chat
CHAT_CREDENTIALS_PATH=/path/to/chat_credentials.json

# Google Calendar
CALENDAR_CREDENTIALS_PATH=/path/to/calendar_credentials.json

# Notifications
SLACK_WEBHOOK_URL=https://hooks.slack.com/...
NOTIFICATION_EMAIL=your@email.com
SMTP_SERVER=smtp.gmail.com
SMTP_PASSWORD=app_password
```

---

## Dependencies to Add

```txt
google-auth-oauthlib==1.2.0
google-auth-httplib2==0.2.0
google-api-python-client==2.100.0
requests==2.31.0
```

---

## Deployment Considerations

- Run on VPS or cloud (not laptop) for 24/7 monitoring
- Use process manager (systemd, supervisor) to keep running
- Setup SSL for dashboard access
- Secure credentials with environment variables
- Backup database daily
- Monitor resource usage (CPU, memory, disk)

---

See `PHASE_1_SUMMARY.md` for Phase 1 recap, or `QUICKSTART.md` for setup help!
