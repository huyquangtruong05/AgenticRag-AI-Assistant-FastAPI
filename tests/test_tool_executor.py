import unittest

from app.agents.tools.executor import ToolExecutionError, ToolExecutor


EMAIL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "send_email",
        "description": "Send an email.",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "to": {"type": "string", "format": "email"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to", "subject", "body"],
        },
    },
}


class FakeTool:
    def __init__(self):
        self.calls = []

    async def execute(self, user_id, **arguments):
        self.calls.append((user_id, arguments))
        return {"success": True, "result": {"message_id": "message-1"}, "error": None}


class FakeRegistry:
    def __init__(self, tool, requires_confirmation=True):
        self.tool = tool
        self.requires_confirmation = requires_confirmation

    def get_registration(self, name):
        if name != "send_email":
            return None
        return {
            "definition": EMAIL_SCHEMA,
            "integration_id": "google",
            "required_scopes": ["gmail.send"],
            "requires_confirmation": self.requires_confirmation,
        }

    def get_tool(self, name):
        return self.tool if name == "send_email" else None


class FakeDatabase:
    def __init__(self):
        self.enabled = True
        self.pending = {}
        self.executions = []

    async def get_user_integration(self, user_id, integration_id):
        return {"status": "connected", "scopes": ["gmail.send"]}

    async def is_tool_enabled(self, user_id, tool_name):
        return self.enabled

    async def create_pending_action(self, **action):
        action_id = "pending-a"
        self.pending[action_id] = {**action, "id": action_id, "status": "pending"}
        return {"id": action_id, "expires_at": action["expires_at"]}

    async def consume_tool_rate_limit(self, user_id, limit):
        return True

    async def start_tool_execution(self, **execution):
        self.executions.append({"user_id": execution["user_id"], "status": "started"})
        return "execution-a"

    async def finish_tool_execution(self, **execution):
        self.executions[-1].update(status=execution["status"])

    async def claim_pending_action(self, user_id, confirmation_id):
        action = self.pending.get(confirmation_id)
        if (
            not action
            or action["user_id"] != user_id
            or action["status"] != "pending"
        ):
            return None
        action["status"] = "executing"
        return action

    async def finish_pending_action(self, user_id, confirmation_id, status):
        action = self.pending[confirmation_id]
        action["status"] = status


class ToolExecutorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tool = FakeTool()
        self.database = FakeDatabase()
        self.executor = ToolExecutor(
            registry=FakeRegistry(self.tool),
            database=self.database,
        )
        self.arguments = {
            "to": "person@example.com",
            "subject": "Hello",
            "body": "A message",
        }

    async def test_schema_rejects_untrusted_execution_context(self):
        result, pending = await self.executor.execute_tool(
            "user-a",
            "send_email",
            {**self.arguments, "user_id": "user-b"},
        )
        self.assertFalse(result["success"])
        self.assertIsNone(pending)
        self.assertEqual(self.tool.calls, [])

    async def test_mutation_requires_confirmation_and_is_single_use(self):
        result, pending = await self.executor.execute_tool(
            "user-a", "send_email", self.arguments
        )
        self.assertTrue(result["result"]["confirmation_required"])
        self.assertEqual(self.tool.calls, [])
        self.assertIsNotNone(pending)

        with self.assertRaises(ToolExecutionError):
            await self.executor.confirm_pending_action("user-b", pending["confirmation_id"])

        confirmed = await self.executor.confirm_pending_action(
            "user-a", pending["confirmation_id"]
        )
        self.assertTrue(confirmed["success"])
        self.assertEqual(len(self.tool.calls), 1)

        with self.assertRaises(ToolExecutionError):
            await self.executor.confirm_pending_action(
                "user-a", pending["confirmation_id"]
            )

    async def test_action_executes_immediately_when_confirmation_is_disabled(self):
        self.executor.registry.requires_confirmation = False

        result, pending = await self.executor.execute_tool(
            "user-a", "send_email", self.arguments
        )

        self.assertTrue(result["success"])
        self.assertIsNone(pending)
        self.assertEqual(len(self.tool.calls), 1)

    async def test_disabled_tool_cannot_execute(self):
        self.database.enabled = False
        result, _ = await self.executor.execute_tool(
            "user-a", "send_email", self.arguments, confirmed=True
        )
        self.assertFalse(result["success"])
        self.assertEqual(self.tool.calls, [])

    async def test_invalid_email_address_is_rejected(self):
        result, _ = await self.executor.execute_tool(
            "user-a",
            "send_email",
            {**self.arguments, "to": "not-an-email"},
        )
        self.assertFalse(result["success"])
        self.assertEqual(self.tool.calls, [])


if __name__ == "__main__":
    unittest.main()
