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
from agents.people_agent import PeopleAgent
from agents.org_agent import OrgKnowledgeAgent
from agents.project_agent import ProjectAgent
from agents.nlp_router import NLPRouter


class OrchestratorCLI:
    """CLI for manual testing and interaction with the orchestrator"""

    def __init__(self):
        self.db = None
        self.pubsub_server = None
        self.agents = {}
        self.running = False
        self.claude_client = get_claude_client()
        self.nlp_router = NLPRouter()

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
            elif agent_type == "people":
                agent = PeopleAgent(
                    agent_name, agent_type, subscribed_events, self.db, f"ws://{PUBSUB_HOST}:{PUBSUB_PORT}"
                )
            elif agent_type == "org":
                agent = OrgKnowledgeAgent(
                    agent_name, agent_type, subscribed_events, self.db, f"ws://{PUBSUB_HOST}:{PUBSUB_PORT}"
                )
            elif agent_type == "project":
                agent = ProjectAgent(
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
        """Parse natural language using NLPRouter and execute appropriate action"""
        try:
            # Use NLPRouter to understand intent
            routing = await self.nlp_router.route(text)

            intent = routing.get("intent")
            entities = routing.get("entities", {})
            confidence = routing.get("confidence")
            missing_mandatory = routing.get("missing_mandatory", [])

            # For low confidence, ask user to clarify
            if confidence == "low":
                print(f"❌ Couldn't understand that clearly. Type 'help' for available commands.")
                return

            # For missing mandatory fields, ask user to provide them
            if missing_mandatory:
                print(f"\n⚠️  Missing required information:")
                for field in missing_mandatory:
                    value = input(f"   {field}: ").strip()
                    if value:
                        entities[field] = value
                    else:
                        print(f"❌ {field} is required. Cancelled.")
                        return

            # For medium confidence, ask user to confirm
            if confidence == "medium":
                if not await self.nlp_router.confirm_with_user(routing):
                    print("✗ Cancelled.")
                    return

            # Route to appropriate handler based on intent
            if intent == "create_contact":
                await self._create_contact_from_nl(entities)
            elif intent == "update_contact":
                print("✓ Update contact (TODO: implement)")
            elif intent == "add_performance_note":
                await self._add_performance_note(entities)
            elif intent == "store_org_knowledge":
                await self._store_org_knowledge(entities)
            elif intent == "create_project":
                await self._create_project_from_nl(entities)
            elif intent == "update_project":
                print("✓ Update project (TODO: implement)")
            elif intent == "query":
                await self._handle_query(entities)
            else:
                print(f"❌ Couldn't understand: {intent}. Type 'help' for available commands.")

        except Exception as e:
            print(f"❌ Error: {e}")

    async def _add_performance_note(self, entities: dict):
        """Add performance note from NL parsed data"""
        person_name = entities.get("person_name")
        note_text = entities.get("note_text")

        if not person_name or not note_text:
            print("❌ Need both person name and note")
            return

        task_id = str(uuid.uuid4())
        await self.db.create_task(task_id, None, "people", {
            "action": "add_note",
            "person_name": person_name,
            "note_text": note_text
        })

        await self.pubsub_server.broadcast("task_assigned", {
            "task_id": task_id,
            "agent_type": "people"
        })

        print(f"✓ Performance note task created for {person_name}")

    async def _store_org_knowledge(self, entities: dict):
        """Store org knowledge from NL parsed data"""
        title = entities.get("title")
        content = entities.get("content")
        category = entities.get("category", "procedure")

        if not title or not content:
            print("❌ Need both title and content")
            return

        task_id = str(uuid.uuid4())
        await self.db.create_task(task_id, None, "org", {
            "action": "store",
            "title": title,
            "content": content,
            "category": category
        })

        await self.pubsub_server.broadcast("task_assigned", {
            "task_id": task_id,
            "agent_type": "org"
        })

        print(f"✓ Org knowledge storage task created: {title}")

    async def _create_project_from_nl(self, entities: dict):
        """Create project from NL parsed data"""
        name = entities.get("name")
        description = entities.get("description", "")
        status = entities.get("status", "idea")

        if not name:
            print("❌ Need a project name")
            return

        task_id = str(uuid.uuid4())
        await self.db.create_task(task_id, None, "project", {
            "action": "create",
            "name": name,
            "description": description,
            "status": status
        })

        await self.pubsub_server.broadcast("task_assigned", {
            "task_id": task_id,
            "agent_type": "project"
        })

        print(f"✓ Project creation task created: {name}")

    async def _handle_query(self, entities: dict):
        """Handle query intent"""
        query_type = entities.get("query_type")
        search_terms = entities.get("search_terms")

        if query_type == "specific_question":
            # Search org knowledge
            task_id = str(uuid.uuid4())
            await self.db.create_task(task_id, None, "org", {
                "action": "retrieve",
                "query": search_terms
            })

            await self.pubsub_server.broadcast("task_assigned", {
                "task_id": task_id,
                "agent_type": "org"
            })

            print(f"✓ Query task created: {search_terms}")
        else:
            print("✓ Query (TODO: implement full search)")

    async def _create_contact_from_nl(self, entities: dict):
        """Create contact from NL parsed data"""
        name = entities.get("name")
        if not name:
            print("❌ Need at least a name. Example: 'create contact John email:john@example.com'")
            return

        payload = {"name": name}

        # Add optional fields if provided
        for key in ["email", "github", "jira_id", "role", "project", "company"]:
            if key in entities and entities[key]:
                payload[key] = entities[key]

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
