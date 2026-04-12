from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, Dict, Any
import json


@dataclass
class Task:
    """Unit of work in the orchestrator"""
    task_id: str
    topic_id: Optional[str]  # if project-related
    agent_type: str  # which agent should handle this
    payload: Dict[str, Any]  # what the task is
    status: str  # pending, working, done, blocked
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    blocked_reason: Optional[str] = None

    def to_dict(self):
        d = asdict(self)
        d['created_at'] = self.created_at.isoformat()
        d['started_at'] = self.started_at.isoformat() if self.started_at else None
        d['completed_at'] = self.completed_at.isoformat() if self.completed_at else None
        d['payload'] = json.dumps(d['payload']) if isinstance(d['payload'], dict) else d['payload']
        return d


@dataclass
class AgentStatus:
    """Track what each agent is doing"""
    agent_id: str
    agent_type: str
    status: str  # idle, working, blocked
    current_task_id: Optional[str]
    last_heartbeat: datetime

    def to_dict(self):
        d = asdict(self)
        d['last_heartbeat'] = self.last_heartbeat.isoformat()
        return d


@dataclass
class Result:
    """Output from an agent"""
    result_id: str
    task_id: str
    agent_id: str
    result_data: Dict[str, Any]
    created_at: datetime

    def to_dict(self):
        d = asdict(self)
        d['created_at'] = self.created_at.isoformat()
        d['result_data'] = json.dumps(d['result_data']) if isinstance(d['result_data'], dict) else d['result_data']
        return d


@dataclass
class AuditLog:
    """Every decision orchestrator made"""
    log_id: str
    timestamp: datetime
    agent_id: str
    action: str  # e.g., "auto_resolved_blocker", "escalated_to_user", "task_routed"
    details: Dict[str, Any]
    outcome: str  # success, pending, failed

    def to_dict(self):
        d = asdict(self)
        d['timestamp'] = self.timestamp.isoformat()
        d['details'] = json.dumps(d['details']) if isinstance(d['details'], dict) else d['details']
        return d


@dataclass
class Contact:
    """Contact profile stored in knowledge base"""
    contact_id: str
    name: str
    email: Optional[str]
    github: Optional[str]
    jira_id: Optional[str]
    last_interaction: Optional[datetime]
    notes: Optional[str]
    created_at: datetime

    def to_dict(self):
        d = asdict(self)
        d['created_at'] = self.created_at.isoformat()
        d['last_interaction'] = self.last_interaction.isoformat() if self.last_interaction else None
        return d
