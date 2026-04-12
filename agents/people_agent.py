"""People/Performance Agent - Tracks direct reports and calibration notes

System Prompt:
You are the People Agent. Your job is to:
1. Track information about direct reports
2. Store calibration notes and performance feedback
3. Surface relevant context during performance reviews
4. Maintain history of feedback and growth areas

This agent is for future implementation (Phase 2+).
"""

from agents.base_agent import BaseAgent


class PeopleAgent(BaseAgent):
    """Phase 2+: Track direct reports and performance notes"""

    subscribed_events = ["performance_note", "calibration_signal"]

    async def process_task(self, task):
        """Track performance information"""
        pass  # TODO: Implement in Phase 2
