import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

from database.base import DatabaseInterface
from pubsub.client import PubSubClient


class BaseAgent:
    """Base class for all agents. Handles WebSocket subscription, task polling, status updates."""

    def __init__(self, agent_id: str, agent_type: str, subscribed_events: List[str], db: DatabaseInterface, pubsub_url: str):
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.subscribed_events = subscribed_events
        self.db = db
        self.pubsub_url = pubsub_url

        self.status = "idle"  # idle, working, blocked
        self.current_task = None
        self.pubsub_client = PubSubClient(agent_id, pubsub_url)

    async def initialize(self):
        """Initialize agent — connect to Pub/Sub and create status record"""
        # Create status record in database
        try:
            status = await self.db.get_agent_status(self.agent_id)
            if not status:
                await self.db.create_agent_status(self.agent_id, self.agent_type)
        except Exception as e:
            print(f"[{self.agent_id}] Error initializing status: {e}")

        # Connect to Pub/Sub server
        try:
            await self.pubsub_client.connect()
            print(f"[{self.agent_id}] Connected to Pub/Sub")
        except Exception as e:
            print(f"[{self.agent_id}] Failed to connect to Pub/Sub: {e}")

    async def connect_pubsub(self):
        """Connect to WebSocket Pub/Sub server"""
        await self.pubsub_client.connect()

    async def listen_for_events(self):
        """Infinite loop — waits for events, wakes up when relevant event fires"""
        # Subscribe to all events
        for event_type in self.subscribed_events:
            callback = self._create_event_callback(event_type)
            await self.pubsub_client.subscribe(event_type, callback)
            print(f"[{self.agent_id}] Subscribed to {event_type}")

        # Start listening
        await self.pubsub_client.listen()

    def _create_event_callback(self, event_type: str):
        """Create a callback for an event type"""
        async def callback(event_data):
            print(f"[{self.agent_id}] Received event: {event_type}")
            payload = event_data.get("payload", {})

            # For task-assigned events, process the task
            if event_type == "task_assigned" and "task_id" in payload:
                task_id = payload["task_id"]
                task = await self.db.get_task(task_id)
                if task:
                    await self.process_task(task)

            # For other events, override in subclass
            elif event_type != "task_assigned":
                await self.handle_event(event_type, payload)

        return callback

    async def process_task(self, task):
        """Override in subclasses — actual work happens here"""
        raise NotImplementedError("Subclasses must implement process_task()")

    async def handle_event(self, event_type: str, payload: Dict[str, Any]):
        """Override in subclasses to handle non-task events"""
        pass

    async def update_status(self, status: str):
        """Update self.status in database"""
        self.status = status
        await self.db.update_agent_status(self.agent_id, status, self.current_task.task_id if self.current_task else None)
        print(f"[{self.agent_id}] Status updated to {status}")

    async def report_result(self, task_id: str, result_data: Dict[str, Any]):
        """Write result to database and publish event"""
        result = await self.db.create_result(task_id, self.agent_id, result_data)
        print(f"[{self.agent_id}] Result reported: {result.result_id}")

        # Publish result event
        await self.pubsub_client.publish("task_completed", {
            "task_id": task_id,
            "result_id": result.result_id,
            "agent_id": self.agent_id
        })

    async def report_blocked(self, task_id: str, reason: str):
        """Agent is stuck — orchestrator will decide next step"""
        await self.db.update_task_status(task_id, "blocked", reason)
        await self.update_status("blocked")
        print(f"[{self.agent_id}] Task {task_id} blocked: {reason}")

        # Publish blocked event so orchestrator knows
        await self.pubsub_client.publish("agent_blocked", {
            "agent_id": self.agent_id,
            "task_id": task_id,
            "reason": reason
        })

    async def run(self):
        """Main agent loop"""
        await self.initialize()
        await self.listen_for_events()

    async def stop(self):
        """Stop agent gracefully"""
        await self.pubsub_client.disconnect()
        print(f"[{self.agent_id}] Stopped")
