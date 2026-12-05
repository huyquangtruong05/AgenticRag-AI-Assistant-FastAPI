import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from app.services.google_oauth import (
    build_google_service_for_user,
    create_google_oauth_flow,
)


class GoogleOAuthFlowTests(unittest.TestCase):
    def test_callback_flow_reuses_pkce_verifier_from_authorization_flow(self):
        settings = SimpleNamespace(
            google_oauth_client_id="client-id.apps.googleusercontent.com",
            google_oauth_client_secret="client-secret",
            google_oauth_redirect_uri=(
                "http://localhost:8000/integrations/google/callback"
            ),
        )
        with patch("app.services.google_oauth.get_settings", return_value=settings):
            authorization_flow = create_google_oauth_flow(state="oauth-state")
            authorization_url, _ = authorization_flow.authorization_url(
                access_type="offline",
                include_granted_scopes="true",
                prompt="consent",
            )
            callback_flow = create_google_oauth_flow(
                state="oauth-state",
                code_verifier=authorization_flow.code_verifier,
            )
            with patch.object(
                callback_flow.oauth2session,
                "fetch_token",
                return_value={},
            ) as fetch_token:
                callback_flow.fetch_token(code="authorization-code")

        self.assertIsNotNone(authorization_flow.code_verifier)
        self.assertEqual(
            callback_flow.code_verifier,
            authorization_flow.code_verifier,
        )
        self.assertIn("code_challenge", parse_qs(urlparse(authorization_url).query))
        self.assertEqual(
            fetch_token.call_args.kwargs["code_verifier"],
            authorization_flow.code_verifier,
        )

    def test_expired_credentials_refresh_with_request_timeout(self):
        credentials = Mock()
        credentials.expired = True
        credentials.refresh_token = "refresh-token"
        credentials.valid = True
        credentials.refresh.side_effect = lambda request: request(
            "https://oauth2.googleapis.com/token",
            method="POST",
        )
        request_transport = Mock()
        connection = {"encrypted_credentials": "encrypted"}
        expected_service = object()

        with (
            patch(
                "app.services.google_oauth._get_user_connection",
                return_value=connection,
            ),
            patch(
                "app.services.google_oauth._credentials_from_connection",
                return_value=credentials,
            ),
            patch(
                "app.services.google_oauth.Request",
                return_value=request_transport,
            ),
            patch("app.services.google_oauth._persist_refreshed_credentials"),
            patch("app.services.google_oauth.AuthorizedHttp"),
            patch(
                "app.services.google_oauth.build",
                return_value=expected_service,
            ),
        ):
            service = build_google_service_for_user("user-id", "gmail", "v1")

        self.assertIs(service, expected_service)
        request_transport.assert_called_once_with(
            "https://oauth2.googleapis.com/token",
            method="POST",
            timeout=10,
        )


if __name__ == "__main__":
    unittest.main()
