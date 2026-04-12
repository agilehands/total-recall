from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from datetime import datetime
from .models import Task, AgentStatus, Result, AuditLog, Contact


class DatabaseInterface(ABC):
    """Abstract base class for all database implementations.

    This allows swapping SQLite for Redis/PostgreSQL later without changing agent code.
    """

    @abstractmethod
    async def initialize(self):
        """Initialize database and create schema"""
        pass

    @abstractmethod
    async def create_task(self, task_id: str, topic_id: Optional[str], agent_type: str,
                         payload: Dict[str, Any]) -> Task:
        """Create a new task"""
        pass

    @abstractmethod
    async def get_task(self, task_id: str) -> Optional[Task]:
        """Retrieve task details"""
        pass

    @abstractmethod
    async def get_tasks_by_status(self, status: str) -> List[Task]:
        """Get all tasks with a specific status"""
        pass

    @abstractmethod
    async def get_tasks_for_agent(self, agent_type: str, status: str = "pending") -> List[Task]:
        """Get tasks assigned to a specific agent type"""
        pass

    @abstractmethod
    async def update_task_status(self, task_id: str, status: str, blocked_reason: Optional[str] = None) -> Task:
        """Update task status (pending, working, done, blocked)"""
        pass

    @abstractmethod
    async def create_result(self, task_id: str, agent_id: str, result_data: Dict[str, Any]) -> Result:
        """Store result from an agent"""
        pass

    @abstractmethod
    async def get_results_for_task(self, task_id: str) -> List[Result]:
        """Retrieve all results for a task"""
        pass

    @abstractmethod
    async def log_action(self, agent_id: str, action: str, details: Dict[str, Any], outcome: str) -> AuditLog:
        """Audit log for orchestrator decisions"""
        pass

    @abstractmethod
    async def get_audit_logs(self, limit: int = 100) -> List[AuditLog]:
        """Retrieve recent audit logs"""
        pass

    @abstractmethod
    async def create_contact(self, contact_id: str, name: str, email: Optional[str] = None,
                            github: Optional[str] = None, jira_id: Optional[str] = None,
                            notes: Optional[str] = None) -> Contact:
        """Create a new contact"""
        pass

    @abstractmethod
    async def get_contact(self, contact_id: str) -> Optional[Contact]:
        """Retrieve contact by ID"""
        pass

    @abstractmethod
    async def get_contact_by_name(self, name: str) -> Optional[Contact]:
        """Retrieve contact by name"""
        pass

    @abstractmethod
    async def list_contacts(self) -> List[Contact]:
        """List all contacts"""
        pass

    @abstractmethod
    async def update_contact(self, contact_id: str, **kwargs) -> Contact:
        """Update contact details"""
        pass

    @abstractmethod
    async def create_agent_status(self, agent_id: str, agent_type: str) -> AgentStatus:
        """Create agent status record"""
        pass

    @abstractmethod
    async def get_agent_status(self, agent_id: str) -> Optional[AgentStatus]:
        """Get agent status"""
        pass

    @abstractmethod
    async def update_agent_status(self, agent_id: str, status: str, current_task_id: Optional[str] = None) -> AgentStatus:
        """Update agent status"""
        pass
