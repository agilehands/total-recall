"""Ingestion Agent - Parse raw input and extract entities.
Routes to appropriate agents based on entity type.

System Prompt:
You are the Ingestion Agent. Your job is to analyze text and extract:
1. People mentioned (names, roles, emails, companies)
2. Projects or topics
3. Organizations
4. Action items or decisions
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
    """Phase 2: Ingestion — receives inputs via CLI, calendar, email, chat"""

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
