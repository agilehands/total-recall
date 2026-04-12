import aiosqlite
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
import json

from .base import DatabaseInterface
from .models import Task, AgentStatus, Result, AuditLog, Contact


class SQLiteDatabase(DatabaseInterface):
    """SQLite implementation of DatabaseInterface"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = None

    async def initialize(self):
        """Initialize database and create schema"""
        self.conn = await aiosqlite.connect(self.db_path)
        await self._create_schema()

    async def _create_schema(self):
        """Create all tables"""
        await self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            topic_id TEXT,
            agent_type TEXT NOT NULL,
            payload TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            started_at TEXT,
            completed_at TEXT,
            blocked_reason TEXT
        );

        CREATE TABLE IF NOT EXISTS agent_status (
            agent_id TEXT PRIMARY KEY,
            agent_type TEXT NOT NULL,
            status TEXT NOT NULL,
            current_task_id TEXT,
            last_heartbeat TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS results (
            result_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            agent_id TEXT NOT NULL,
            result_data TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (task_id) REFERENCES tasks(task_id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            log_id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            agent_id TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT NOT NULL,
            outcome TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS contacts (
            contact_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT,
            github TEXT,
            jira_id TEXT,
            last_interaction TEXT,
            notes TEXT,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_task_status ON tasks(status);
        CREATE INDEX IF NOT EXISTS idx_task_agent ON tasks(agent_type);
        CREATE INDEX IF NOT EXISTS idx_contacts_name ON contacts(name);
        """)
        await self.conn.commit()

    async def create_task(self, task_id: str, topic_id: Optional[str], agent_type: str,
                         payload: Dict[str, Any]) -> Task:
        """Create a new task"""
        now = datetime.utcnow()
        await self.conn.execute(
            """INSERT INTO tasks (task_id, topic_id, agent_type, payload, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (task_id, topic_id, agent_type, json.dumps(payload), "pending", now.isoformat())
        )
        await self.conn.commit()
        return Task(task_id, topic_id, agent_type, payload, "pending", now)

    async def get_task(self, task_id: str) -> Optional[Task]:
        """Retrieve task details"""
        cursor = await self.conn.execute(
            "SELECT task_id, topic_id, agent_type, payload, status, created_at, started_at, completed_at, blocked_reason FROM tasks WHERE task_id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return self._row_to_task(row)

    async def get_tasks_by_status(self, status: str) -> List[Task]:
        """Get all tasks with a specific status"""
        cursor = await self.conn.execute(
            "SELECT task_id, topic_id, agent_type, payload, status, created_at, started_at, completed_at, blocked_reason FROM tasks WHERE status = ?",
            (status,)
        )
        rows = await cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    async def get_tasks_for_agent(self, agent_type: str, status: str = "pending") -> List[Task]:
        """Get tasks assigned to a specific agent type"""
        cursor = await self.conn.execute(
            "SELECT task_id, topic_id, agent_type, payload, status, created_at, started_at, completed_at, blocked_reason FROM tasks WHERE agent_type = ? AND status = ?",
            (agent_type, status)
        )
        rows = await cursor.fetchall()
        return [self._row_to_task(row) for row in rows]

    async def update_task_status(self, task_id: str, status: str, blocked_reason: Optional[str] = None) -> Task:
        """Update task status"""
        now = datetime.utcnow()
        started_at = now if status == "working" else None
        completed_at = now if status == "done" else None

        await self.conn.execute(
            """UPDATE tasks SET status = ?, started_at = COALESCE(started_at, ?), completed_at = ?, blocked_reason = ? WHERE task_id = ?""",
            (status, started_at.isoformat() if started_at else None, completed_at.isoformat() if completed_at else None, blocked_reason, task_id)
        )
        await self.conn.commit()
        return await self.get_task(task_id)

    async def create_result(self, task_id: str, agent_id: str, result_data: Dict[str, Any]) -> Result:
        """Store result from an agent"""
        result_id = str(uuid.uuid4())
        now = datetime.utcnow()
        await self.conn.execute(
            """INSERT INTO results (result_id, task_id, agent_id, result_data, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (result_id, task_id, agent_id, json.dumps(result_data), now.isoformat())
        )
        await self.conn.commit()
        return Result(result_id, task_id, agent_id, result_data, now)

    async def get_results_for_task(self, task_id: str) -> List[Result]:
        """Retrieve all results for a task"""
        cursor = await self.conn.execute(
            "SELECT result_id, task_id, agent_id, result_data, created_at FROM results WHERE task_id = ?",
            (task_id,)
        )
        rows = await cursor.fetchall()
        return [self._row_to_result(row) for row in rows]

    async def log_action(self, agent_id: str, action: str, details: Dict[str, Any], outcome: str) -> AuditLog:
        """Audit log for orchestrator decisions"""
        log_id = str(uuid.uuid4())
        now = datetime.utcnow()
        await self.conn.execute(
            """INSERT INTO audit_logs (log_id, timestamp, agent_id, action, details, outcome)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (log_id, now.isoformat(), agent_id, action, json.dumps(details), outcome)
        )
        await self.conn.commit()
        return AuditLog(log_id, now, agent_id, action, details, outcome)

    async def get_audit_logs(self, limit: int = 100) -> List[AuditLog]:
        """Retrieve recent audit logs"""
        cursor = await self.conn.execute(
            """SELECT log_id, timestamp, agent_id, action, details, outcome FROM audit_logs
               ORDER BY timestamp DESC LIMIT ?""",
            (limit,)
        )
        rows = await cursor.fetchall()
        return [self._row_to_audit_log(row) for row in rows]

    async def create_contact(self, contact_id: str, name: str, email: Optional[str] = None,
                            github: Optional[str] = None, jira_id: Optional[str] = None,
                            notes: Optional[str] = None) -> Contact:
        """Create a new contact"""
        now = datetime.utcnow()
        await self.conn.execute(
            """INSERT INTO contacts (contact_id, name, email, github, jira_id, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (contact_id, name, email, github, jira_id, notes, now.isoformat())
        )
        await self.conn.commit()
        return Contact(contact_id, name, email, github, jira_id, None, notes, now)

    async def get_contact(self, contact_id: str) -> Optional[Contact]:
        """Retrieve contact by ID"""
        cursor = await self.conn.execute(
            "SELECT contact_id, name, email, github, jira_id, last_interaction, notes, created_at FROM contacts WHERE contact_id = ?",
            (contact_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return self._row_to_contact(row)

    async def get_contact_by_name(self, name: str) -> Optional[Contact]:
        """Retrieve contact by name"""
        cursor = await self.conn.execute(
            "SELECT contact_id, name, email, github, jira_id, last_interaction, notes, created_at FROM contacts WHERE name = ?",
            (name,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return self._row_to_contact(row)

    async def list_contacts(self) -> List[Contact]:
        """List all contacts"""
        cursor = await self.conn.execute(
            "SELECT contact_id, name, email, github, jira_id, last_interaction, notes, created_at FROM contacts ORDER BY name"
        )
        rows = await cursor.fetchall()
        return [self._row_to_contact(row) for row in rows]

    async def update_contact(self, contact_id: str, **kwargs) -> Contact:
        """Update contact details"""
        fields = []
        values = []
        for key, value in kwargs.items():
            if key in ['name', 'email', 'github', 'jira_id', 'notes', 'last_interaction']:
                fields.append(f"{key} = ?")
                values.append(value)

        if not fields:
            return await self.get_contact(contact_id)

        values.append(contact_id)
        query = f"UPDATE contacts SET {', '.join(fields)} WHERE contact_id = ?"
        await self.conn.execute(query, values)
        await self.conn.commit()
        return await self.get_contact(contact_id)

    async def create_agent_status(self, agent_id: str, agent_type: str) -> AgentStatus:
        """Create agent status record"""
        now = datetime.utcnow()
        await self.conn.execute(
            """INSERT INTO agent_status (agent_id, agent_type, status, last_heartbeat)
               VALUES (?, ?, ?, ?)""",
            (agent_id, agent_type, "idle", now.isoformat())
        )
        await self.conn.commit()
        return AgentStatus(agent_id, agent_type, "idle", None, now)

    async def get_agent_status(self, agent_id: str) -> Optional[AgentStatus]:
        """Get agent status"""
        cursor = await self.conn.execute(
            "SELECT agent_id, agent_type, status, current_task_id, last_heartbeat FROM agent_status WHERE agent_id = ?",
            (agent_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return self._row_to_agent_status(row)

    async def update_agent_status(self, agent_id: str, status: str, current_task_id: Optional[str] = None) -> AgentStatus:
        """Update agent status"""
        now = datetime.utcnow()
        await self.conn.execute(
            """UPDATE agent_status SET status = ?, current_task_id = ?, last_heartbeat = ? WHERE agent_id = ?""",
            (status, current_task_id, now.isoformat(), agent_id)
        )
        await self.conn.commit()
        return await self.get_agent_status(agent_id)

    # Helper methods
    @staticmethod
    def _row_to_task(row) -> Task:
        return Task(
            task_id=row[0],
            topic_id=row[1],
            agent_type=row[2],
            payload=json.loads(row[3]),
            status=row[4],
            created_at=datetime.fromisoformat(row[5]),
            started_at=datetime.fromisoformat(row[6]) if row[6] else None,
            completed_at=datetime.fromisoformat(row[7]) if row[7] else None,
            blocked_reason=row[8]
        )

    @staticmethod
    def _row_to_result(row) -> Result:
        return Result(
            result_id=row[0],
            task_id=row[1],
            agent_id=row[2],
            result_data=json.loads(row[3]),
            created_at=datetime.fromisoformat(row[4])
        )

    @staticmethod
    def _row_to_audit_log(row) -> AuditLog:
        return AuditLog(
            log_id=row[0],
            timestamp=datetime.fromisoformat(row[1]),
            agent_id=row[2],
            action=row[3],
            details=json.loads(row[4]),
            outcome=row[5]
        )

    @staticmethod
    def _row_to_contact(row) -> Contact:
        return Contact(
            contact_id=row[0],
            name=row[1],
            email=row[2],
            github=row[3],
            jira_id=row[4],
            last_interaction=datetime.fromisoformat(row[5]) if row[5] else None,
            notes=row[6],
            created_at=datetime.fromisoformat(row[7])
        )

    @staticmethod
    def _row_to_agent_status(row) -> AgentStatus:
        return AgentStatus(
            agent_id=row[0],
            agent_type=row[1],
            status=row[2],
            current_task_id=row[3],
            last_heartbeat=datetime.fromisoformat(row[4])
        )

    async def close(self):
        """Close database connection"""
        if self.conn:
            await self.conn.close()
