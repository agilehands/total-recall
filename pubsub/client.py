import json
import websockets
from typing import Callable, Optional, Dict, Any
import asyncio

from .events import Event


class PubSubClient:
    """Client library for agents to connect to Pub/Sub server"""

    def __init__(self, agent_id: str, server_url: str):
        self.agent_id = agent_id
        self.server_url = server_url
        self.websocket = None
        self.subscriptions: Dict[str, Callable] = {}

    async def subscribe(self, event_type: str, callback: Optional[Callable] = None):
        """Subscribe agent to event type with optional callback"""
        self.subscriptions[event_type] = callback

    async def connect(self):
        """Connect to WebSocket Pub/Sub server"""
        try:
            # Initial connection to register
            self.websocket = await websockets.connect(
                f"{self.server_url}/ws/{self.agent_id}"
            )
        except Exception as e:
            print(f"[{self.agent_id}] Failed to connect: {e}")
            raise

    async def listen(self):
        """Infinite loop — waits for events, wakes up when relevant event fires"""
        if not self.websocket:
            await self.connect()

        try:
            async for message in self.websocket:
                event_data = json.loads(message)
                event_type = event_data.get("event_type")

                # Check if we're subscribed to this event
                if event_type in self.subscriptions:
                    callback = self.subscriptions[event_type]
                    if callback:
                        # Call the callback if provided
                        await callback(event_data)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"[{self.agent_id}] Error listening: {e}")
            raise

    async def publish(self, event_type: str, payload: Dict[str, Any]):
        """Publish event to all subscribers"""
        event = Event(event_type, payload)
        # This would normally make an HTTP request to the server
        # For now, just log it
        print(f"[{self.agent_id}] Publishing event: {event_type}")

    async def disconnect(self):
        """Disconnect from server"""
        if self.websocket:
            await self.websocket.close()
