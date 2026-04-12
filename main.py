#!/usr/bin/env python3
"""
Personal Orchestrator - Main Entry Point

Starts the WebSocket Pub/Sub server and orchestrator, with a CLI for manual testing.
"""

import asyncio
import sys
import uuid
from datetime import datetime
from typing import Optional
import uvicorn

import json
from config.settings import PUBSUB_HOST, PUBSUB_PORT, AGENT_REGISTRY, DATABASE_CONFIG, get_claude_client
from database.sqlite_impl import SQLiteDatabase
from pubsub.server import PubSubServer
from agents.orchestrator_agent import OrchestratorAgent
from agents.contacts_agent import ContactsAgent
from agents.ingestion_agent import IngestionAgent


class OrchestratorCLI:
    """CLI for manual testing and interaction with the orchestrator"""

    def __init__(self):
        self.db = None
        self.pubsub_server = None
        self.agents = {}
        self.running = False
        self.claude_client = get_claude_client()

    async def initialize(self):
        """Initialize database and Pub/Sub server"""
        # Initialize database
        self.db = SQLiteDatabase(DATABASE_CONFIG["path"])
        await self.db.initialize()
        print("[Orchestrator] Database initialized")

        # Initialize Pub/Sub server
        self.pubsub_server = PubSubServer()
        print("[Orchestrator] Pub/Sub server initialized")

    async def start_agents(self):
        """Start all agents from registry"""
        for agent_config in AGENT_REGISTRY:
            agent_type = agent_config["type"]
            agent_name = agent_config["name"]
            subscribed_events = agent_config["subscribed_events"]

            # Instantiate appropriate agent class
            if agent_type == "orchestrator":
                agent = OrchestratorAgent(
                    agent_name, agent_type, subscribed_events, self.db, f"ws://{PUBSUB_HOST}:{PUBSUB_PORT}"
                )
            elif agent_type == "contacts":
                agent = ContactsAgent(
                    agent_name, agent_type, subscribed_events, self.db, f"ws://{PUBSUB_HOST}:{PUBSUB_PORT}"
                )
            elif agent_type == "ingestion":
                agent = IngestionAgent(
                    agent_name, agent_type, subscribed_events, self.db, f"ws://{PUBSUB_HOST}:{PUBSUB_PORT}"
                )
            else:
                print(f"[Orchestrator] Unknown agent type: {agent_type}")
                continue

            self.agents[agent_name] = agent
            print(f"[Orchestrator] Agent {agent_name} created")

    async def run_pubsub_server(self):
        """Run Pub/Sub server in background"""
        config = uvicorn.Config(
            self.pubsub_server.get_app(),
            host=PUBSUB_HOST,
            port=PUBSUB_PORT,
            log_level="error"
        )
        server = uvicorn.Server(config)
        await server.serve()

    async def run_agents(self):
        """Run all agents (orchestrator starts polling loop)"""
        # Run all agents
        tasks = []
        for agent_name, agent in self.agents.items():
            if agent_name == "orchestrator":
                # Orchestrator runs polling loop
                task = asyncio.create_task(agent.run_polling_loop())
            else:
                # Other agents run event listeners
                task = asyncio.create_task(agent.run())
            tasks.append(task)

        await asyncio.gather(*tasks)

    async def start_system(self):
        """Start the orchestrator system"""
        print("\n🚀 Starting Personal Orchestrator...")
        print(f"   Pub/Sub Server: ws://{PUBSUB_HOST}:{PUBSUB_PORT}")
        print(f"   Database: {DATABASE_CONFIG['path']}\n")

        # Initialize
        await self.initialize()

        # Start agents
        await self.start_agents()

        # Run Pub/Sub server and agents concurrently
        self.running = True
        await asyncio.gather(
            self.run_pubsub_server(),
            self.run_agents(),
            self.run_cli()
        )

    async def run_cli(self):
        """Interactive CLI for testing"""
        print("💬 CLI Ready. Type 'help' for commands.\n")

        loop = asyncio.get_event_loop()
        while self.running:
            try:
                # Run input in thread pool since input() is blocking
                command = await loop.run_in_executor(None, input, "> ")
                await self.handle_command(command)
            except EOFError:
                break
            except KeyboardInterrupt:
                self.running = False
                break
            except Exception as e:
                print(f"Error: {e}")

    async def handle_command(self, command: str):
        """Handle CLI commands - supports both strict syntax and natural language"""
        command = command.strip()
        if not command:
            return

        parts = command.split()
        cmd = parts[0].lower()

        # Check for explicit commands first
        if cmd == "help":
            self.print_help()
        elif cmd == "list":
            await self.cmd_list(parts[1:] if len(parts) > 1 else [])
        elif cmd == "exit" or cmd == "quit":
            self.running = False
            print("Shutting down...")
        # For "create" and "show", check if it's strict syntax or natural language
        elif cmd == "create" and len(parts) > 1:
            # Check if it's strict syntax (contact <name> email:...) or natural language
            if parts[1] == "contact" and len(parts) >= 3 and (not parts[2].startswith("new")):
                # Strict syntax: create contact <name> ...
                await self.cmd_create(parts[1:])
            else:
                # Natural language: "create new contact ...", "create contact John, ..."
                await self._parse_natural_language(command)
        elif cmd == "show" and len(parts) > 1:
            # Check if it's strict syntax (show contacts/tasks/agents/audit)
            if parts[1] in ["contacts", "tasks", "agents", "audit", "audit log"]:
                await self.cmd_show(parts[1:])
            else:
                # Natural language
                await self._parse_natural_language(command)
        else:
            # Try natural language parsing with Claude
            await self._parse_natural_language(command)

    def print_help(self):
        """Print available commands"""
        print("""
Available commands:
  create contact <name> [email:<email>] [github:<handle>] [jira:<id>]
    Create a new contact

  show contacts
    Show all contacts

  show audit log
    Show recent orchestrator decisions

  show tasks [status]
    Show tasks (optionally filter by status)

  show agents
    Show agent status

  list
    List all available commands

  help
    Show this message

  exit/quit
    Shutdown the system

Or just chat naturally! Examples:
  "create new contact Sujeet, product manager, email: sujeet@company.com"
  "add Alice to contacts, github: alice-dev"
  "who are my contacts?"
        """)

    async def _parse_natural_language(self, text: str):
        """Parse natural language input using Claude and execute appropriate action"""
        try:
            # Use Claude to understand intent and extract entities
            response = self.claude_client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=512,
                system="""You are a CLI command parser. Parse the user's natural language input and extract structured data.

RULES:
1. Return ONLY valid JSON (no markdown, no code blocks, no explanation)
2. Extract ALL available information
3. For contact creation, include: name, email, github, jira_id, role, project, any other details

Return format for contact creation:
{"action": "create_contact", "name": "string", "email": "string or null", "github": "string or null", "jira_id": "string or null", "role": "string or null", "project": "string or null", "other_details": "string or null"}

Return format for queries:
{"action": "show", "target": "contacts"}

For unknown:
{"action": "unknown"}

Examples:
Input: "create new contact Sujeet, product manager for beauty cx, email: sujeet@example.com"
Output: {"action": "create_contact", "name": "Sujeet", "email": "sujeet@example.com", "role": "product manager", "project": "beauty cx"}

Input: "show all contacts"
Output: {"action": "show", "target": "contacts"}""",
                messages=[{"role": "user", "content": text}]
            )

            # Parse Claude's response
            response_text = response.content[0].text.strip()

            # Clean up response - remove markdown code blocks if present
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
                response_text = response_text.strip()

            # Try to extract JSON from response
            if response_text.startswith("{"):
                parsed = json.loads(response_text)
            else:
                # Try to find JSON in the response
                start = response_text.find("{")
                end = response_text.rfind("}") + 1
                if start >= 0 and end > start:
                    parsed = json.loads(response_text[start:end])
                else:
                    print(f"DEBUG: Couldn't parse response: {response_text}")
                    parsed = {"action": "unknown", "reason": "Could not parse response"}

            # Route to appropriate handler
            action = parsed.get("action", "unknown")

            if action == "create_contact":
                # Convert to contact creation
                await self._create_contact_from_nl(parsed)
            elif action == "show":
                # Convert to show command
                target = parsed.get("target", "contacts")
                await self.cmd_show([target])
            else:
                print(f"❌ Couldn't understand that. Type 'help' for available commands.")

        except json.JSONDecodeError as e:
            print(f"❌ Error parsing command: {e}")
        except Exception as e:
            print(f"❌ Error: {e}")

    async def _create_contact_from_nl(self, parsed: dict):
        """Create contact from natural language parsed data"""
        name = parsed.get("name")
        if not name:
            print("❌ Need at least a name. Example: 'create contact John email:john@example.com'")
            return

        payload = {"name": name}

        # Add optional fields if provided
        if parsed.get("email"):
            payload["email"] = parsed["email"]
        if parsed.get("github"):
            payload["github"] = parsed["github"]
        if parsed.get("jira_id"):
            payload["jira_id"] = parsed["jira_id"]
        if parsed.get("role"):
            payload["notes"] = f"Role: {parsed['role']}"
        if parsed.get("project"):
            if "notes" in payload:
                payload["notes"] += f" | Project: {parsed['project']}"
            else:
                payload["notes"] = f"Project: {parsed['project']}"

        # Create task for contacts agent
        task_id = str(uuid.uuid4())
        await self.db.create_task(task_id, None, "contacts", payload)

        # Publish task_assigned event
        await self.pubsub_server.broadcast("task_assigned", {
            "task_id": task_id,
            "agent_type": "contacts"
        })

        print(f"✓ Contact creation task created: {task_id}")
        print(f"  Name: {name}")
        for key, value in payload.items():
            if key != "name":
                print(f"  {key}: {value}")

    async def cmd_create(self, args):
        """Handle 'create' command"""
        if len(args) < 2:
            print("Usage: create contact <name> [email:<email>] [github:<handle>] [jira:<id>]")
            return

        if args[0] == "contact":
            name = args[1]
            payload = {"name": name}

            # Parse optional fields
            for arg in args[2:]:
                if ":" in arg:
                    key, value = arg.split(":", 1)
                    payload[key] = value

            # Create task for contacts agent
            task_id = str(uuid.uuid4())
            await self.db.create_task(task_id, None, "contacts", payload)

            # Publish task_assigned event
            await self.pubsub_server.broadcast("task_assigned", {
                "task_id": task_id,
                "agent_type": "contacts"
            })

            print(f"✓ Contact creation task created: {task_id}")
            print(f"  Name: {name}")
            for key, value in payload.items():
                if key != "name":
                    print(f"  {key}: {value}")

        else:
            print(f"Unknown create target: {args[0]}")

    async def cmd_show(self, args):
        """Handle 'show' command"""
        if len(args) < 1:
            print("Usage: show <contacts|tasks|agents|audit>")
            return

        target = args[0].lower()

        if target == "contacts":
            contacts = await self.db.list_contacts()
            if not contacts:
                print("No contacts found.")
            else:
                print(f"\n📋 Contacts ({len(contacts)}):")
                for contact in contacts:
                    print(f"  • {contact.name}")
                    if contact.email:
                        print(f"    Email: {contact.email}")
                    if contact.github:
                        print(f"    GitHub: {contact.github}")
                    if contact.jira_id:
                        print(f"    Jira: {contact.jira_id}")
                    if contact.notes:
                        print(f"    Notes: {contact.notes}")

        elif target == "tasks":
            status = args[1] if len(args) > 1 else None
            if status:
                tasks = await self.db.get_tasks_by_status(status)
            else:
                # Get all tasks
                tasks = await self.db.get_tasks_by_status("pending")
                tasks += await self.db.get_tasks_by_status("working")
                tasks += await self.db.get_tasks_by_status("done")
                tasks += await self.db.get_tasks_by_status("blocked")

            print(f"\n📝 Tasks ({len(tasks)}):")
            for task in tasks:
                print(f"  • {task.task_id}")
                print(f"    Status: {task.status}")
                print(f"    Agent: {task.agent_type}")
                print(f"    Payload: {task.payload}")

        elif target == "agents":
            print(f"\n🤖 Agents ({len(self.agents)}):")
            for agent_name, agent in self.agents.items():
                status = await self.db.get_agent_status(agent_name)
                if status:
                    print(f"  • {agent_name}")
                    print(f"    Type: {status.agent_type}")
                    print(f"    Status: {status.status}")
                    if status.current_task_id:
                        print(f"    Current Task: {status.current_task_id}")

        elif target == "audit" or target == "log":
            logs = await self.db.get_audit_logs(limit=20)
            print(f"\n📊 Audit Log (last {len(logs)}):")
            for log in reversed(logs):
                print(f"  • {log.timestamp.strftime('%H:%M:%S')} - {log.action}")
                print(f"    Agent: {log.agent_id}")
                print(f"    Outcome: {log.outcome}")
                if log.details:
                    print(f"    Details: {log.details}")

        else:
            print(f"Unknown show target: {target}")

    async def cmd_list(self, args):
        """List all available commands"""
        self.print_help()


async def main():
    """Main entry point"""
    cli = OrchestratorCLI()
    try:
        await cli.start_system()
    except KeyboardInterrupt:
        print("\n\nShutting down...")
    finally:
        if cli.db:
            await cli.db.close()


if __name__ == "__main__":
    asyncio.run(main())
