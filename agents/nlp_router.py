"""
NLPRouter: Parse natural language and route to agents.
Uses Claude to understand intent and extract entities.
"""

import json
from typing import Optional
from config.settings import get_claude_client


class NLPRouter:
    """
    Routes natural language input to appropriate handlers.
    Extracts intent and entities using Claude API.
    """

    SYSTEM_PROMPT = """You are an intent router for a personal AI orchestrator.

Given free-form user input, extract:
1. intent: one of [create_contact, update_contact, add_performance_note,
                    store_org_knowledge, create_project, update_project,
                    query, unknown]
2. entities: dict of extracted values based on intent
3. confidence: "high", "medium", or "low"

INTENT DEFINITIONS:
- create_contact: Add new person to contacts
- update_contact: Update existing contact info
- add_performance_note: Add feedback/note for direct report
- store_org_knowledge: Store procedure or policy info
- create_project: Create new project or idea
- update_project: Update existing project status/info
- query: Ask question about stored information
- unknown: Couldn't determine intent

ENTITY EXTRACTION:
For contacts:
  - name: person's name
  - email: email address
  - github: GitHub handle
  - jira_id: Jira ID
  - role: job title or role
  - project: what project they work on
  - company: company name

For performance notes:
  - person_name: who the note is about
  - note_text: the actual note/feedback
  - category: "strength", "growth_area", "accomplishment", "observation"

For org knowledge:
  - title: what is this about?
  - content: the actual procedure/info
  - category: "procedure", "policy", "tool", "credential"

For projects:
  - name: project name
  - description: what is it about?
  - status: "idea", "exploring", "active", "idle", "blocked", "closed"
  - next_action: what's the next step?
  - follow_up_date: when to follow up? (extract date if mentioned)

For queries:
  - query_type: "search" or "specific_question"
  - search_terms: what are they looking for?

CONFIDENCE LEVELS:
- high: Clear intent, ALL MANDATORY entities present, unambiguous
- medium: Intent clear but SOME MANDATORY entities missing, needs user confirmation
- low: Intent unclear or MOST entities missing, cannot proceed

MANDATORY FIELDS BY INTENT:
- create_contact: name (REQUIRED), email (REQUIRED). Optional: github, jira_id, role, project, company
- add_performance_note: person_name (REQUIRED), note_text (REQUIRED)
- store_org_knowledge: title (REQUIRED), content (REQUIRED)
- create_project: name (REQUIRED). Optional: description, status
- update_contact: contact_id or name (REQUIRED), at least one field to update (REQUIRED)
- update_project: project_id or name (REQUIRED), at least one field to update (REQUIRED)

Return ONLY valid JSON. No markdown. No explanation.

Example 1:
Input: "I met Sujeet today, he's the PM for beauty cx. His email is sujeet@zalando.de"
Output: {"intent": "create_contact", "entities": {"name": "Sujeet", "role": "Product Manager", "project": "beauty cx", "email": "sujeet@zalando.de"}, "confidence": "high"}

Example 2:
Input: "Add note for John: great job on the presentation"
Output: {"intent": "add_performance_note", "entities": {"person_name": "John", "note_text": "great job on the presentation", "category": "accomplishment"}, "confidence": "high"}

Example 3:
Input: "How do I access Workday?"
Output: {"intent": "query", "entities": {"query_type": "specific_question", "search_terms": "access Workday"}, "confidence": "high"}

Example 4 (Missing mandatory field):
Input: "I met Haein today, she is Commercial manager"
Output: {"intent": "create_contact", "entities": {"name": "Haein", "role": "Commercial manager"}, "confidence": "medium", "missing_mandatory": ["email"]}

IMPORTANT: For create_contact, if EMAIL is missing, set confidence to "medium" and include "missing_mandatory": ["email"]
           The CLI will ask the user for the missing mandatory field."""

    def __init__(self):
        self.claude_client = get_claude_client()

    async def route(self, user_input: str) -> dict:
        """
        Parse user input and return routing decision.

        Returns: {
            "intent": str,
            "entities": dict,
            "confidence": "high" | "medium" | "low",
            "raw_response": str (for debugging)
        }
        """
        try:
            response = self.claude_client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=512,
                system=self.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_input}]
            )

            response_text = response.content[0].text.strip()

            # Handle markdown code blocks if Claude returns them
            if response_text.startswith("```"):
                response_text = response_text.split("```")[1]
                if response_text.startswith("json"):
                    response_text = response_text[4:]
                response_text = response_text.strip()

            # Parse JSON
            parsed = json.loads(response_text)

            return {
                "intent": parsed.get("intent", "unknown"),
                "entities": parsed.get("entities", {}),
                "confidence": parsed.get("confidence", "low"),
                "missing_mandatory": parsed.get("missing_mandatory", []),
                "raw_response": response_text
            }

        except json.JSONDecodeError as e:
            return {
                "intent": "unknown",
                "entities": {},
                "confidence": "low",
                "missing_mandatory": [],
                "error": f"Failed to parse: {e}",
                "raw_response": response_text
            }
        except Exception as e:
            return {
                "intent": "unknown",
                "entities": {},
                "confidence": "low",
                "missing_mandatory": [],
                "error": str(e)
            }

    async def confirm_with_user(self, routing_decision: dict) -> bool:
        """
        For medium/low confidence decisions, ask user to confirm.

        Example: "I think you want to create a contact for Sujeet.
        Is that right? (yes/no)"
        """
        intent = routing_decision.get("intent")
        entities = routing_decision.get("entities")
        confidence = routing_decision.get("confidence")

        # Build confirmation message
        if intent == "create_contact":
            name = entities.get("name", "Unknown")
            email = entities.get("email", "")
            role = entities.get("role", "")
            msg = f"I think you want to create contact: {name}"
            if role:
                msg += f" ({role})"
            if email:
                msg += f", email: {email}"
            msg += ". Is that right? (yes/no): "

        elif intent == "add_performance_note":
            person = entities.get("person_name", "Unknown")
            note = entities.get("note_text", "")[:100]
            msg = f"Add note for {person}: \"{note}...\" OK? (yes/no): "

        elif intent == "create_project":
            name = entities.get("name", "Unknown")
            msg = f"Create project: {name}. OK? (yes/no): "

        else:
            msg = f"Proceed with: {intent}? (yes/no): "

        # Get user confirmation
        response = input(f"\n⚠️  {msg}").strip().lower()
        return response in ["yes", "y"]
