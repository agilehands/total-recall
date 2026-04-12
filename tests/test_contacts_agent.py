"""Tests for contacts agent"""

import asyncio
import tempfile
from pathlib import Path

from database.sqlite_impl import SQLiteDatabase
from agents.contacts_agent import ContactsAgent
from database.models import Task
from datetime import datetime


async def test_contacts_agent_create_contact():
    """Test: Can contacts agent process contact creation task?"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = SQLiteDatabase(str(db_path))
        await db.initialize()

        # Create contacts agent
        agent = ContactsAgent(
            "contacts1",
            "contacts",
            ["entity_detected"],
            db,
            "ws://localhost:8000"
        )

        # Create a contact task
        task = await db.create_task(
            "task1",
            None,
            "contacts",
            {
                "name": "John Doe",
                "email": "john@example.com",
                "github": "johndoe",
                "jira_id": "john.doe@company.com"
            }
        )

        # Process task
        await agent.process_task(task)

        # Verify contact was created
        contact = await db.get_contact_by_name("John Doe")
        assert contact is not None
        assert contact.email == "john@example.com"
        assert contact.github == "johndoe"

        # Verify task is done
        updated_task = await db.get_task("task1")
        assert updated_task.status == "done"

        print("✓ Contacts agent create contact test passed")
        await db.close()


async def test_contacts_agent_update_contact():
    """Test: Can contacts agent update existing contact?"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = SQLiteDatabase(str(db_path))
        await db.initialize()

        # Create initial contact
        await db.create_contact(
            "contact1",
            "Jane Smith",
            email="jane@old.com"
        )

        # Create contacts agent
        agent = ContactsAgent(
            "contacts1",
            "contacts",
            ["entity_detected"],
            db,
            "ws://localhost:8000"
        )

        # Create update task
        task = await db.create_task(
            "task2",
            None,
            "contacts",
            {
                "name": "Jane Smith",
                "email": "jane@new.com",
                "github": "janesmith"
            }
        )

        # Process task
        await agent.process_task(task)

        # Verify contact was updated
        contact = await db.get_contact_by_name("Jane Smith")
        assert contact.email == "jane@new.com"
        assert contact.github == "janesmith"

        print("✓ Contacts agent update contact test passed")
        await db.close()


async def run_tests():
    """Run all contacts agent tests"""
    print("\n🧪 Running Contacts Agent Tests...\n")
    await test_contacts_agent_create_contact()
    await test_contacts_agent_update_contact()
    print("\n✅ All contacts agent tests passed!\n")


if __name__ == "__main__":
    asyncio.run(run_tests())
