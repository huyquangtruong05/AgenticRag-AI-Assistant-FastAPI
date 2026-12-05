import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.auth import authenticated_user, optional_authenticated_user


class UserAuthRouteTests(unittest.TestCase):
    def test_request_body_user_id_does_not_authorize_agent_tools(self):
        app.dependency_overrides[optional_authenticated_user] = lambda: None
        result = {
            "text": "RAG answer",
            "tool_calls": [],
            "tool_results": [],
            "pending_actions": [],
            "citations": [],
            "debug": {
                "rag_context_used": False,
                "rag_chunk_ids": [],
                "tools_called": [],
                "iterations": 1,
                "latency_ms": 1,
            },
        }
        try:
            with patch(
                "app.main.agent_service.process_query",
                new=AsyncMock(return_value=result),
            ) as process_query:
                response = TestClient(app).post(
                    "/agent",
                    json={"query": "hello", "user_id": "another-user"},
                )
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(process_query.await_args.kwargs["user_id"])
        finally:
            app.dependency_overrides.pop(optional_authenticated_user, None)

    def test_user_tool_endpoint_requires_authentication(self):
        response = TestClient(app).get("/tools/available")
        self.assertEqual(response.status_code, 401)

    def test_google_connect_names_missing_oauth_configuration(self):
        app.dependency_overrides[authenticated_user] = lambda: "user-id"
        try:
            with (
                patch("app.main.settings.google_oauth_client_id", "client-id"),
                patch("app.main.settings.google_oauth_client_secret", ""),
                patch(
                    "app.main.settings.google_oauth_redirect_uri",
                    "http://localhost:8000/integrations/google/callback",
                ),
            ):
                response = TestClient(app).post("/integrations/google/connect")
        finally:
            app.dependency_overrides.pop(authenticated_user, None)

        self.assertEqual(response.status_code, 503)
        self.assertIn("GOOGLE_OAUTH_CLIENT_SECRET", response.json()["detail"])

    def test_google_connect_encrypts_and_persists_pkce_verifier(self):
        app.dependency_overrides[authenticated_user] = lambda: "user-id"
        flow = Mock()
        flow.code_verifier = "generated-code-verifier"
        flow.authorization_url.return_value = ("https://accounts.google.test/auth", None)
        try:
            with (
                patch("app.main.settings.google_oauth_client_id", "client-id"),
                patch(
                    "app.main.settings.google_oauth_client_secret",
                    "client-secret",
                ),
                patch(
                    "app.main.settings.google_oauth_redirect_uri",
                    "http://localhost:8000/integrations/google/callback",
                ),
                patch("app.main.validate_encryption_key"),
                patch("app.main.create_google_oauth_flow", return_value=flow),
                patch(
                    "app.main.encrypt_secret",
                    return_value="encrypted-code-verifier",
                ),
                patch(
                    "app.main.db.create_oauth_state",
                    new=AsyncMock(),
                ) as create_oauth_state,
            ):
                response = TestClient(app).post("/integrations/google/connect")
        finally:
            app.dependency_overrides.pop(authenticated_user, None)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            create_oauth_state.await_args.args[3],
            "encrypted-code-verifier",
        )

    def test_google_callback_reports_invalid_grant_without_exposing_code(self):
        oauth_error = RuntimeError("authorization code must not appear in response")
        oauth_error.error = "invalid_grant"
        oauth_error.status_code = 400
        with (
            patch(
                "app.main.db.consume_oauth_state",
                new=AsyncMock(
                    return_value={
                        "user_id": "user-id",
                        "encrypted_code_verifier": "encrypted-verifier",
                    }
                ),
            ),
            patch("app.main.decrypt_secret", return_value="code-verifier"),
            patch(
                "app.main.get_credentials_from_authorization_code",
                side_effect=oauth_error,
            ),
        ):
            response = TestClient(app).get(
                "/integrations/google/callback",
                params={"state": "oauth-state", "code": "one-time-code"},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("invalid_grant", response.json()["detail"])
        self.assertNotIn("one-time-code", response.text)
        self.assertNotIn(str(oauth_error), response.text)

    def test_google_callback_distinguishes_credential_storage_failure(self):
        with (
            patch(
                "app.main.db.consume_oauth_state",
                new=AsyncMock(
                    return_value={
                        "user_id": "user-id",
                        "encrypted_code_verifier": "encrypted-verifier",
                    }
                ),
            ),
            patch("app.main.decrypt_secret", return_value="code-verifier"),
            patch(
                "app.main.get_credentials_from_authorization_code",
                return_value=object(),
            ),
            patch(
                "app.main.store_google_credentials_for_user",
                new=AsyncMock(side_effect=RuntimeError("database unavailable")),
            ),
        ):
            response = TestClient(app).get(
                "/integrations/google/callback",
                params={"state": "oauth-state", "code": "one-time-code"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("credentials could not be stored", response.json()["detail"])
        self.assertNotIn("database unavailable", response.text)

    def test_google_callback_uses_the_stored_pkce_verifier(self):
        with (
            patch(
                "app.main.db.consume_oauth_state",
                new=AsyncMock(
                    return_value={
                        "user_id": "user-id",
                        "encrypted_code_verifier": "encrypted-verifier",
                    }
                ),
            ),
            patch("app.main.decrypt_secret", return_value="stored-code-verifier"),
            patch(
                "app.main.get_credentials_from_authorization_code",
                return_value=object(),
            ) as exchange_code,
            patch(
                "app.main.store_google_credentials_for_user",
                new=AsyncMock(),
            ),
        ):
            response = TestClient(app).get(
                "/integrations/google/callback",
                params={"state": "oauth-state", "code": "one-time-code"},
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(
            exchange_code.call_args.args,
            ("one-time-code", "oauth-state", "stored-code-verifier"),
        )

    def test_auth_config_exposes_only_public_supabase_settings(self):
        response = TestClient(app).get("/auth/config")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.json()),
            {"supabase_url", "supabase_anon_key"},
        )

    def test_marketplace_page_is_served(self):
        response = TestClient(app).get("/marketplace")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Tool Marketplace", response.text)
        self.assertIn("SUPABASE_URL must be the project base URL", response.text)
        self.assertIn("Send sign-in link", response.text)
        self.assertIn("create_user: true", response.text)
        self.assertNotIn('type="password"', response.text)

    def test_chat_refreshes_expired_supabase_session_before_agent_requests(self):
        response = TestClient(app).get("/chat")

        self.assertEqual(response.status_code, 200)
        self.assertIn("grant_type=refresh_token", response.text)
        self.assertIn("authenticatedFetch", response.text)
        self.assertIn("getAccessToken(true)", response.text)

    def test_home_redirects_to_marketplace(self):
        response = TestClient(app).get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/marketplace")

    def test_catalog_lists_registered_platform_tools(self):
        catalog = [
            {
                "id": "platform",
                "implemented": True,
                "tool_names": [],
            }
        ]
        with (
            patch(
                "app.main.db.list_integration_catalog",
                new=AsyncMock(return_value=catalog),
            ),
            patch(
                "app.main.tool_registry.list_tools",
                return_value=["developer_tool", "send_email"],
            ),
            patch(
                "app.main.tool_registry.get_registration",
                side_effect=lambda name: {
                    "integration_id": "platform" if name == "developer_tool" else "google"
                },
            ),
        ):
            response = TestClient(app).get("/tools/catalog")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["integrations"][0]["tool_names"],
            ["developer_tool"],
        )


if __name__ == "__main__":
    unittest.main()
