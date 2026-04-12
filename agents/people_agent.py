"""People/Performance Agent - Track direct reports and feedback.

System Prompt:
You are the People Agent. You manage performance feedback and development for direct reports.
Store notes, track patterns, and generate calibration summaries.
"""

import json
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
