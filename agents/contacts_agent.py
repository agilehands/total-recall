"""Contacts Agent - Manages contact profiles and interaction history

System Prompt:
You are the Contacts Agent in an AI orchestrator. Your job is to maintain a database of people
the user interacts with. When a new person is mentioned, you extract their details (email, GitHub,
Jira ID) and create a profile. You track when and how the user last interacted with each person.

You update contact profiles as you learn more about them. You surface interaction history
when relevant to current tasks.
"""

import uuid
from datetime import datetime
from typing import Dict, Any

from agents.base_agent import BaseAgent
from config.settings import get_claude_client


SYSTEM_PROMPT = """You are the Contacts Agent. Your responsibilities:
1. Extract person information from text (name, email, GitHub, Jira ID)
2. Create new contact profiles when people are mentioned
3. Update existing profiles with new information
4. Track interaction history
5. Answer queries about people

Respond in JSON with the action to take and the details.
"""


class ContactsAgent(BaseAgent):
    """First real agent — manages contacts and interaction history"""

    subscribed_events = ["entity_detected"]

    async def process_task(self, task):
        """
        Task: Create or update a contact.
        Payload contains: name, email, github, jira_id, etc.
        """
        self.current_task = task
        await self.update_status("working")
        await self.db.update_task_status(task.task_id, "working")

        try:
            payload = task.payload
            name = payload.get("name")

            if not name:
                await self.report_blocked(task.task_id, "Missing contact name")
                return

            # Check if contact already exists
            existing_contact = await self.db.get_contact_by_name(name)

            if existing_contact:
                # Update existing contact
                contact = await self.db.update_contact(
                    existing_contact.contact_id,
                    email=payload.get("email") or existing_contact.email,
                    github=payload.get("github") or existing_contact.github,
                    jira_id=payload.get("jira_id") or existing_contact.jira_id,
                    last_interaction=datetime.utcnow(),
                    notes=payload.get("notes") or existing_contact.notes
                )
                action = "updated"
            else:
                # Create new contact
                contact_id = str(uuid.uuid4())
                contact = await self.db.create_contact(
                    contact_id,
                    name=name,
                    email=payload.get("email"),
                    github=payload.get("github"),
                    jira_id=payload.get("jira_id"),
                    notes=payload.get("notes")
                )
                action = "created"

            # Report result
            result_data = {
                "action": action,
                "contact_id": contact.contact_id,
                "name": contact.name,
                "email": contact.email,
                "github": contact.github,
                "jira_id": contact.jira_id,
                "notes": contact.notes
            }
            await self.report_result(task.task_id, result_data)

            # Mark task as done
            await self.db.update_task_status(task.task_id, "done")
            await self.update_status("idle")

            # Log action
            await self.db.log_action(
                self.agent_id,
                f"contact_{action}",
                {"contact_id": contact.contact_id, "name": name},
                "success"
            )

            print(f"[{self.agent_id}] Contact {action}: {name}")

        except Exception as e:
            print(f"[{self.agent_id}] Error processing contact task: {e}")
            await self.report_blocked(task.task_id, f"Error: {str(e)}")
            await self.db.log_action(
                self.agent_id,
                "contact_error",
                {"error": str(e)},
                "failed"
            )

    async def extract_entities(self, text: str) -> Dict[str, Any]:
        """Extract person names and details from text using Claude"""
        client = get_claude_client()
        try:
            message = client.messages.create(
                model="claude-opus-4-6",
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[
                    {
                        "role": "user",
                        "content": f"Extract person information from this text:\n{text}"
                    }
                ]
            )
            # Parse response (would need JSON parsing in real implementation)
            return {"text": message.content[0].text}
        except Exception as e:
            print(f"[{self.agent_id}] Error extracting entities: {e}")
            return {}

    async def ask_for_contact_details(self, person_name: str) -> Dict[str, Any]:
        """Ask orchestrator to ask user for contact details"""
        # This would trigger a user prompt through orchestrator
        return {
            "person_name": person_name,
            "needs_user_input": True
        }

    async def create_contact_profile(self, name: str, details: Dict[str, Any]):
        """Create contact profile"""
        contact_id = str(uuid.uuid4())
        return await self.db.create_contact(
            contact_id,
            name=name,
            email=details.get("email"),
            github=details.get("github"),
            jira_id=details.get("jira_id"),
            notes=details.get("notes")
        )

    async def update_last_interaction(self, contact_id: str, context: str):
        """Record when/how you last interacted"""
        return await self.db.update_contact(
            contact_id,
            last_interaction=datetime.utcnow(),
            notes=context
        )
