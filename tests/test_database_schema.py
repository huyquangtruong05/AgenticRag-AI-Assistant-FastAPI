import unittest
from unittest.mock import Mock, call, patch

from app.config.database import Database


class DatabaseSchemaTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_required_table_fails_startup_clearly(self):
        client = Mock()
        client.table.return_value.select.return_value.limit.return_value.execute.side_effect = (
            RuntimeError("Could not find integration_catalog")
        )

        with patch.object(Database, "get_client", return_value=client):
            with self.assertRaisesRegex(
                RuntimeError,
                "schema or service-role permissions are incomplete",
            ) as error:
                await Database().initialize_schema()

        self.assertIn("STEP 8", str(error.exception))

    async def test_valid_schema_checks_required_tables(self):
        client = Mock()
        client.table.return_value.select.return_value.limit.return_value.execute.return_value = (
            Mock(data=[])
        )
        client.rpc.return_value.execute.return_value = Mock(data=[])

        with patch.object(Database, "get_client", return_value=client):
            await Database().initialize_schema()

        self.assertEqual(
            client.table.call_args_list,
            [
                call("rag_chunks"),
                call("integration_catalog"),
                call("user_integrations"),
                call("user_tool_settings"),
                call("oauth_states"),
                call("pending_tool_actions"),
                call("tool_executions"),
            ],
        )
        client.rpc.assert_called_once_with("get_chunk_stats")

    async def test_create_oauth_state_stores_encrypted_pkce_verifier(self):
        client = Mock()
        with patch.object(Database, "get_client", return_value=client):
            await Database().create_oauth_state(
                "state-hash",
                "user-id",
                "expiry",
                "encrypted-verifier",
            )

        client.table.assert_called_once_with("oauth_states")
        client.table.return_value.insert.assert_called_once_with(
            {
                "state_hash": "state-hash",
                "user_id": "user-id",
                "expires_at": "expiry",
                "encrypted_code_verifier": "encrypted-verifier",
            }
        )

    async def test_consume_oauth_state_returns_verifier_and_user(self):
        client = Mock()
        client.rpc.return_value.execute.return_value = Mock(
            data=[
                {
                    "user_id": "user-id",
                    "encrypted_code_verifier": "encrypted-verifier",
                }
            ]
        )
        with patch.object(Database, "get_client", return_value=client):
            state = await Database().consume_oauth_state("state-hash")

        client.rpc.assert_called_once_with(
            "consume_google_oauth_state_with_verifier",
            {"p_state_hash": "state-hash"},
        )
        self.assertEqual(
            state,
            {
                "user_id": "user-id",
                "encrypted_code_verifier": "encrypted-verifier",
            },
        )


if __name__ == "__main__":
    unittest.main()
