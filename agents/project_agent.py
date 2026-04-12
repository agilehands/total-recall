"""
Project Agent - Track projects and ideas dynamically.
"""

from datetime import datetime
from agents.base_agent import BaseAgent
from knowledge_base.kb_manager import KnowledgeBaseManager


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
