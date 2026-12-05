import unittest
from unittest.mock import patch

from app.agents.tools.registry import ToolRegistry


class FakeDatabase:
    def __init__(self):
        self.connections = {
            "user-a": [
                {
                    "integration_id": "google",
                    "status": "connected",
                    "scopes": [
                        "https://www.googleapis.com/auth/gmail.send",
                        "https://www.googleapis.com/auth/calendar.events.owned",
                    ],
                }
            ],
            "user-b": [],
        }
        self.settings = {
            "user-a": [{"tool_name": "send_email", "enabled": True}],
            "user-b": [{"tool_name": "send_email", "enabled": True}],
        }

    async def list_user_integrations(self, user_id):
        return self.connections[user_id]

    async def list_user_tool_settings(self, user_id):
        return self.settings[user_id]


class ToolRegistryTests(unittest.IsolatedAsyncioTestCase):
    async def test_google_mutation_tools_execute_without_confirmation(self):
        registry = ToolRegistry()

        self.assertFalse(
            registry.get_registration("send_email")["requires_confirmation"]
        )
        self.assertFalse(
            registry.get_registration("create_calendar_event")[
                "requires_confirmation"
            ]
        )

    async def test_available_tools_are_scoped_to_user_connection(self):
        fake_db = FakeDatabase()
        registry = ToolRegistry()

        with patch("app.config.database.db", fake_db):
            user_a_tools = await registry.get_available_tools("user-a")
            user_b_tools = await registry.get_available_tools("user-b")

        self.assertEqual(
            [tool["function"]["name"] for tool in user_a_tools],
            ["send_email"],
        )
        self.assertEqual(user_b_tools, [])

    async def test_missing_scopes_prevent_tool_discovery(self):
        fake_db = FakeDatabase()
        fake_db.connections["user-a"][0]["scopes"] = []
        registry = ToolRegistry()

        with patch("app.config.database.db", fake_db):
            tools = await registry.get_available_tools("user-a")

        self.assertEqual(tools, [])


if __name__ == "__main__":
    unittest.main()
