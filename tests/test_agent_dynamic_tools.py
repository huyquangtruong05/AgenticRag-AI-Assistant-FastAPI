import unittest
from unittest.mock import AsyncMock, patch

from app.agents.orchestrator import agent_service


class AgentDynamicToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_user_available_tools_are_sent_to_model(self):
        user_tools = [
            {
                "type": "function",
                "function": {
                    "name": "send_email",
                    "description": "Send an email.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": [],
                    },
                },
            }
        ]
        get_tools = AsyncMock(return_value=user_tools)
        call_model = AsyncMock(return_value={"content": "Ready.", "tool_calls": None})

        with (
            patch(
                "app.agents.orchestrator.tool_registry.get_available_tools",
                get_tools,
            ),
            patch.object(agent_service, "_get_rag_context", AsyncMock(return_value=[])),
            patch.object(agent_service, "_call_llm_with_tools", call_model),
        ):
            result = await agent_service.process_query("hi", user_id="authenticated-user")

        self.assertEqual(call_model.await_args.args[1], user_tools)
        self.assertEqual(get_tools.await_args.args, ("authenticated-user",))
        self.assertEqual(result["text"], "Ready.")

    async def test_pending_confirmation_id_is_not_forwarded_to_model(self):
        user_tools = [
            {
                "type": "function",
                "function": {
                    "name": "send_email",
                    "description": "Send an email.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": [],
                    },
                },
            }
        ]
        call_model = AsyncMock(
            side_effect=[
                {
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "function": {
                                "name": "send_email",
                                "arguments": '{"to":"person@example.com"}',
                            },
                        }
                    ],
                },
                {"content": "This will be sent.", "tool_calls": None},
            ]
        )
        execute = AsyncMock(
            return_value=(
                {
                    "success": True,
                    "result": {"confirmation_required": True},
                    "error": None,
                },
                {
                    "confirmation_id": "private-confirmation-id",
                    "tool_name": "send_email",
                    "arguments": {"to": "person@example.com"},
                    "expires_at": "soon",
                },
            )
        )

        with (
            patch(
                "app.agents.orchestrator.tool_registry.get_available_tools",
                AsyncMock(return_value=user_tools),
            ),
            patch.object(agent_service, "_get_rag_context", AsyncMock(return_value=[])),
            patch.object(agent_service, "_call_llm_with_tools", call_model),
            patch("app.agents.orchestrator.tool_executor.execute_tool", execute),
        ):
            result = await agent_service.process_query(
                "send email", user_id="authenticated-user"
            )

        second_call_messages = call_model.await_args_list[1].args[0]
        self.assertNotIn(
            "private-confirmation-id",
            second_call_messages[-1]["content"],
        )
        self.assertIn("has not been performed", result["text"])
        self.assertEqual(
            result["pending_actions"][0]["confirmation_id"],
            "private-confirmation-id",
        )


if __name__ == "__main__":
    unittest.main()
