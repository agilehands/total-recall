import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import Dict, Set, List
import asyncio

from .events import Event


class PubSubServer:
    """WebSocket Pub/Sub server for agent event bus"""

    def __init__(self):
        self.app = FastAPI()
        self.subscribers: Dict[str, Set[WebSocket]] = {}  # event_type -> set of websockets
        self.agent_connections: Dict[str, WebSocket] = {}  # agent_id -> websocket
        self._setup_routes()

    def _setup_routes(self):
        """Setup FastAPI routes"""

        @self.app.websocket("/ws/{agent_id}")
        async def websocket_endpoint(websocket: WebSocket, agent_id: str):
            await websocket.accept()
            self.agent_connections[agent_id] = websocket
            print(f"[PubSub] Agent {agent_id} connected")

            try:
                while True:
                    data = await websocket.receive_text()
                    message = json.loads(data)

                    # Handle subscription requests
                    if message.get("action") == "subscribe":
                        event_type = message.get("event_type")
                        if event_type not in self.subscribers:
                            self.subscribers[event_type] = set()
                        self.subscribers[event_type].add(websocket)
                        print(f"[PubSub] Agent {agent_id} subscribed to {event_type}")

            except WebSocketDisconnect:
                print(f"[PubSub] Agent {agent_id} disconnected")
                self.agent_connections.pop(agent_id, None)
                # Remove from all subscriptions
                for subscribers in self.subscribers.values():
                    subscribers.discard(websocket)
            except Exception as e:
                print(f"[PubSub] Error with agent {agent_id}: {e}")

        @self.app.post("/publish/{event_type}")
        async def publish_event(event_type: str, event_data: dict):
            """Publish event to all subscribers"""
            await self.broadcast(event_type, event_data)
            return {"status": "published", "event_type": event_type}

        @self.app.get("/health")
        async def health():
            return {"status": "ok"}

    async def broadcast(self, event_type: str, payload: dict):
        """Broadcast event to all subscribers"""
        if event_type not in self.subscribers:
            return

        event = Event(event_type, payload)
        message = json.dumps(event.to_dict())

        # Send to all subscribers of this event type
        disconnected = set()
        for websocket in self.subscribers[event_type]:
            try:
                await websocket.send_text(message)
            except Exception as e:
                print(f"[PubSub] Failed to send to subscriber: {e}")
                disconnected.add(websocket)

        # Clean up disconnected websockets
        for ws in disconnected:
            self.subscribers[event_type].discard(ws)

    async def publish_from_agent(self, agent_id: str, event_type: str, payload: dict):
        """Publish event from an agent"""
        print(f"[PubSub] Agent {agent_id} publishing {event_type}")
        await self.broadcast(event_type, payload)

    def get_app(self):
        """Return FastAPI app for uvicorn"""
        return self.app
