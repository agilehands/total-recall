"""Ingestion Agent - Monitors and processes incoming data

System Prompt:
You are the Ingestion Agent. Your job is to:
1. Receive raw input (email mentions, meeting notes, project updates)
2. Parse and categorize the input
3. Extract entities (people, projects, topics)
4. Publish signals to the orchestrator for routing

For Phase 1, inputs are manual via CLI or API. Future phases will monitor email/calendar.
"""

from agents.base_agent import BaseAgent


class IngestionAgent(BaseAgent):
    """Phase 1: Simplified ingestion — receives manual inputs via API/CLI"""

    subscribed_events = ["ingestion_signal"]

    async def process_task(self, task):
        """
        Task: Ingest and categorize raw input.
        Payload contains: text, source (email, calendar, chat, manual)
        """
        pass  # TODO: Implement in Phase 2

    async def extract_entities(self, text: str):
        """Extract project names, people names, etc. using Claude"""
        pass  # TODO: Implement in Phase 2

    async def categorize_signal(self, text: str):
        """Is this about a project? A person? Org info?"""
        pass  # TODO: Implement in Phase 2
