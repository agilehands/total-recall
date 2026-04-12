"""Orchestrator Agent - Main orchestration logic

System Prompt:
You are the Orchestrator Agent. You are the always-on brain of the system.

Your responsibilities:
1. Monitor database for new tasks
2. Route tasks to appropriate agents based on agent_type
3. Check for blocked agents and try to resolve them
4. Manage the task lifecycle (pending → assigned → working → done)
5. Log all decisions in audit trail
6. Trigger multi-agent workflows when needed

You never perform the actual work — you coordinate and route.
"""

import asyncio
import uuid
from typing import Dict, Any

from agents.base_agent import BaseAgent


class OrchestratorAgent(BaseAgent):
    """Main orchestrator — monitors, routes tasks, manages lifecycle"""

    subscribed_events = ["task_assigned", "agent_blocked", "ingestion_signal"]

    async def process_task(self, task):
        """
        Main orchestrator loop:
        1. Check if any agents are blocked
        2. Try to auto-resolve blockers from knowledge base
        3. If can't resolve, escalate to user
        4. Monitor task status, log decisions
        5. Trigger next agents when dependencies met
        """
        self.current_task = task
        await self.update_status("working")

        try:
            # Main orchestration logic
            await self._route_task(task)
            await self.update_status("idle")
        except Exception as e:
            print(f"[{self.agent_id}] Error in orchestrator: {e}")
            await self.db.log_action(
                self.agent_id,
                "orchestrator_error",
                {"error": str(e)},
                "failed"
            )

    async def _route_task(self, task):
        """Route task to appropriate agent"""
        agent_type = task.agent_type
        print(f"[{self.agent_id}] Routing task {task.task_id} to {agent_type}")

        # Update task status to assigned
        await self.db.update_task_status(task.task_id, "assigned")

        # Log routing decision
        await self.db.log_action(
            self.agent_id,
            "task_routed",
            {
                "task_id": task.task_id,
                "agent_type": agent_type,
                "payload": task.payload
            },
            "success"
        )

        # Publish task_assigned event so agent wakes up
        await self.pubsub_client.publish("task_assigned", {
            "task_id": task.task_id,
            "agent_type": agent_type
        })

    async def handle_event(self, event_type: str, payload: Dict[str, Any]):
        """Handle orchestrator-specific events"""
        if event_type == "agent_blocked":
            await self._handle_blocked_agent(payload)
        elif event_type == "ingestion_signal":
            await self._handle_ingestion_signal(payload)

    async def _handle_blocked_agent(self, payload: Dict[str, Any]):
        """Agent is blocked — try to resolve or escalate"""
        agent_id = payload.get("agent_id")
        task_id = payload.get("task_id")
        reason = payload.get("reason")

        print(f"[{self.agent_id}] Agent {agent_id} blocked on task {task_id}: {reason}")

        # Log the blocking
        await self.db.log_action(
            self.agent_id,
            "agent_blocked",
            {
                "agent_id": agent_id,
                "task_id": task_id,
                "reason": reason
            },
            "pending"
        )

        # For Phase 1, just log it — escalate to user
        # (Future phases: try to auto-resolve from knowledge base)
        print(f"[{self.agent_id}] ESCALATION NEEDED: {agent_id} blocked - {reason}")

    async def _handle_ingestion_signal(self, payload: Dict[str, Any]):
        """Ingestion agent found something relevant. Route to right topic or create new topic."""
        text = payload.get("text")
        source = payload.get("source", "manual")
        print(f"[{self.agent_id}] Ingestion signal from {source}: {text}")
        # TODO: Implement categorization and routing logic

    async def check_blocked_agents(self):
        """Poll database for agents in 'blocked' state"""
        blocked_tasks = await self.db.get_tasks_by_status("blocked")
        for task in blocked_tasks:
            print(f"[{self.agent_id}] Found blocked task: {task.task_id}")

    async def resolve_blocker(self, agent_id: str, reason: str):
        """Try to resolve automatically, escalate if needed"""
        print(f"[{self.agent_id}] Attempting to resolve blocker: {reason}")
        # TODO: Implement auto-resolution logic

    async def trigger_workflow(self, workflow_type: str, payload: Dict[str, Any]):
        """
        Start a multi-agent workflow (e.g., "build feature").
        Break into subtasks, write DAG to database.
        Agents pick up subtasks as dependencies are met.
        """
        print(f"[{self.agent_id}] Triggering workflow: {workflow_type}")
        # TODO: Implement workflow orchestration

    async def run_polling_loop(self):
        """Poll database periodically for new tasks"""
        while True:
            try:
                # Check for pending tasks
                pending_tasks = await self.db.get_tasks_by_status("pending")
                for task in pending_tasks:
                    await self._route_task(task)

                # Check for blocked tasks
                await self.check_blocked_agents()

                # Wait before next poll
                await asyncio.sleep(2)
            except Exception as e:
                print(f"[{self.agent_id}] Error in polling loop: {e}")
                await asyncio.sleep(5)
