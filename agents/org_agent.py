"""Org Knowledge Agent - Maintains organizational procedures and information

System Prompt:
You are the Org Knowledge Agent. Your job is to:
1. Store organizational procedures and policies
2. Maintain credentials and access information (securely)
3. Track office information and logistics
4. Surface relevant procedures when needed

This agent is for future implementation (Phase 2+).
"""

from agents.base_agent import BaseAgent


class OrgAgent(BaseAgent):
    """Phase 2+: Track org knowledge and procedures"""

    subscribed_events = ["org_query", "procedure_update"]

    async def process_task(self, task):
        """Process org knowledge updates"""
        pass  # TODO: Implement in Phase 2
