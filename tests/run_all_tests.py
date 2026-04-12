#!/usr/bin/env python3
"""Run all smoke tests for Phase 1"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tests.test_database import run_tests as run_db_tests
from tests.test_contacts_agent import run_tests as run_contacts_tests


async def main():
    """Run all test suites"""
    print("\n" + "=" * 50)
    print("  Personal Orchestrator - Phase 1 Smoke Tests")
    print("=" * 50)

    try:
        await run_db_tests()
        await run_contacts_tests()

        print("=" * 50)
        print("  ✅ ALL TESTS PASSED!")
        print("=" * 50 + "\n")
    except Exception as e:
        print(f"\n❌ Test failed: {e}\n")
        raise


if __name__ == "__main__":
    asyncio.run(main())
