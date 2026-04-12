"""Event types for the Pub/Sub system"""

EVENTS = {
    "task_assigned": "New task assigned to agent",
    "code_ready": "Code written, ready for testing",
    "tests_passed": "Tests passed, ready for security review",
    "security_cleared": "Security review passed, ready for PR",
    "ingestion_signal": "Ingestion agent detected something important",
    "workflow_complete": "Multi-agent workflow finished",
    "agent_blocked": "Agent is blocked, needs help",
    "entity_detected": "New entity (person, project) detected",
    "contact_created": "New contact created",
}


class Event:
    """Base event class"""
    def __init__(self, event_type: str, payload: dict):
        self.event_type = event_type
        self.payload = payload

    def to_dict(self):
        return {
            "event_type": self.event_type,
            "payload": self.payload
        }
