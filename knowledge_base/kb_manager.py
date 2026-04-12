"""
Knowledge Base Manager - Store and retrieve knowledge across domains.
Phase 2: Simple file-based storage
Phase 4: Upgrade to vector database with embeddings
"""

import json
import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime


class KnowledgeBaseManager:
    """
    Manages knowledge across domains:
    - contacts/ — Contact information
    - people/ — Performance notes for direct reports
    - org/ — Organizational procedures and knowledge
    - projects/ — Project tracking and status
    """

    def __init__(self, base_path: str = "knowledge_base"):
        self.base_path = Path(base_path)
        self._ensure_directories()

    def _ensure_directories(self):
        """Create knowledge base directory structure"""
        for domain in ["contacts", "people", "org", "projects", "personal"]:
            (self.base_path / domain).mkdir(parents=True, exist_ok=True)

    async def store(self, domain: str, key: str, data: Dict[str, Any]):
        """
        Store data in knowledge base.

        Args:
            domain: "contacts", "people", "org", "projects", "personal"
            key: unique identifier (e.g., contact name, person name)
            data: dict to store
        """
        filepath = self.base_path / domain / f"{key}.json"

        # Add metadata
        data["_stored_at"] = datetime.utcnow().isoformat()
        data["_key"] = key

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2, default=str)

    async def retrieve(self, domain: str, key: str) -> Optional[Dict]:
        """
        Retrieve specific item from knowledge base.

        Returns None if not found.
        """
        filepath = self.base_path / domain / f"{key}.json"

        if not filepath.exists():
            return None

        with open(filepath, "r") as f:
            return json.load(f)

    async def search(self, domain: str, query: str) -> List[Dict]:
        """
        Simple keyword search in a domain.
        Phase 4 will upgrade this to semantic search.

        Returns list of matching items.
        """
        domain_path = self.base_path / domain
        results = []
        query_lower = query.lower()

        if not domain_path.exists():
            return results

        for filepath in domain_path.glob("*.json"):
            with open(filepath, "r") as f:
                data = json.load(f)

            # Simple keyword search across all fields
            if any(query_lower in str(v).lower() for v in data.values()):
                results.append(data)

        return results

    async def list_all(self, domain: str) -> List[Dict]:
        """List all items in a domain"""
        domain_path = self.base_path / domain
        results = []

        if not domain_path.exists():
            return results

        for filepath in domain_path.glob("*.json"):
            with open(filepath, "r") as f:
                results.append(json.load(f))

        return results

    async def update(self, domain: str, key: str, updates: Dict[str, Any]):
        """Update existing item"""
        data = await self.retrieve(domain, key)
        if data:
            data.update(updates)
            data["_updated_at"] = datetime.utcnow().isoformat()
            await self.store(domain, key, data)
            return data
        return None
