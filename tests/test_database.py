"""Tests for database operations"""

import asyncio
import tempfile
from pathlib import Path
from datetime import datetime

from database.sqlite_impl import SQLiteDatabase


async def test_database_create_and_retrieve_task():
    """Test: Can you create tasks and query them?"""
    # Use temporary database
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = SQLiteDatabase(str(db_path))
        await db.initialize()

        # Create a task
        task = await db.create_task(
            "task1",
            None,
            "contacts",
            {"name": "John", "email": "john@example.com"}
        )

        assert task.task_id == "task1"
        assert task.status == "pending"
        assert task.agent_type == "contacts"

        # Retrieve the task
        retrieved = await db.get_task("task1")
        assert retrieved is not None
        assert retrieved.task_id == "task1"
        assert retrieved.payload["name"] == "John"

        print("✓ Database create/retrieve task test passed")
        await db.close()


async def test_database_create_contact():
    """Test: Can you create and retrieve contacts?"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = SQLiteDatabase(str(db_path))
        await db.initialize()

        # Create a contact
        contact = await db.create_contact(
            "contact1",
            "John Doe",
            email="john@example.com",
            github="johndoe"
        )

        assert contact.name == "John Doe"
        assert contact.email == "john@example.com"

        # Retrieve by name
        retrieved = await db.get_contact_by_name("John Doe")
        assert retrieved is not None
        assert retrieved.github == "johndoe"

        # List all contacts
        contacts = await db.list_contacts()
        assert len(contacts) == 1

        print("✓ Database contact test passed")
        await db.close()


async def test_database_audit_log():
    """Test: Can you log actions?"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = SQLiteDatabase(str(db_path))
        await db.initialize()

        # Log an action
        log = await db.log_action(
            "orchestrator",
            "task_routed",
            {"task_id": "task1", "agent_type": "contacts"},
            "success"
        )

        assert log.agent_id == "orchestrator"
        assert log.action == "task_routed"
        assert log.outcome == "success"

        # Retrieve logs
        logs = await db.get_audit_logs(limit=10)
        assert len(logs) >= 1

        print("✓ Database audit log test passed")
        await db.close()


async def run_tests():
    """Run all database tests"""
    print("\n🧪 Running Database Tests...\n")
    await test_database_create_and_retrieve_task()
    await test_database_create_contact()
    await test_database_audit_log()
    print("\n✅ All database tests passed!\n")


if __name__ == "__main__":
    asyncio.run(run_tests())
