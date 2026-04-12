"""
Org Knowledge Agent - Store and retrieve organizational procedures.
"""

from datetime import datetime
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
            "keywords": task.payload.get("keywords", []),
            "created_at": datetime.utcnow().isoformat()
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
