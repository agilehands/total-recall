"""Project Agent - Dynamic project tracking with topics

System Prompt:
You are the Project Agent. Your job is to:
1. Track active projects and their status
2. Organize projects by topics
3. Maintain project context and dependencies
4. Surface relevant project information when needed

This agent is for future implementation (Phase 2+).
"""

from agents.base_agent import BaseAgent


class ProjectAgent(BaseAgent):
    """Phase 2+: Track projects and topics"""

    subscribed_events = ["project_update", "topic_detected"]

    async def process_task(self, task):
        """Process project updates"""
        pass  # TODO: Implement in Phase 2
