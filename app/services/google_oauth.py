"""Per-user Google OAuth 2.0 helpers for Gmail and Calendar."""

import json
import logging
from functools import partial
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import AuthorizedHttp
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
import httplib2
import requests

from ..config.database import db
from ..config.settings import get_settings
from .secret_encryption import decrypt_secret, encrypt_secret

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.events.owned",
]


def create_google_oauth_flow(
    state: Optional[str] = None,
    code_verifier: Optional[str] = None,
) -> Flow:
    settings = get_settings()
    if not all(
        [
            settings.google_oauth_client_id,
            settings.google_oauth_client_secret,
            settings.google_oauth_redirect_uri,
        ]
    ):
        raise RuntimeError(
            "Google OAuth client ID, secret, and redirect URI must be configured."
        )

    client_config = {
        "web": {
            "client_id": settings.google_oauth_client_id,
            "client_secret": settings.google_oauth_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.google_oauth_redirect_uri],
        }
    }
    flow = Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        state=state,
        code_verifier=code_verifier,
        autogenerate_code_verifier=code_verifier is None,
    )
    flow.redirect_uri = settings.google_oauth_redirect_uri
    return flow


async def store_google_credentials_for_user(
    credentials: Credentials,
    user_id: str,
) -> None:
    connection = await db.get_user_integration(user_id, "google")
    encrypted_credentials = encrypt_secret(credentials.to_json())
    granted_scopes = sorted(credentials.granted_scopes or [])
    required_scopes = set(SCOPES)
    await db.upsert_user_integration(
        {
            "user_id": user_id,
            "integration_id": "google",
            "status": (
                "connected"
                if required_scopes.issubset(granted_scopes)
                else "authorization_required"
            ),
            "scopes": granted_scopes,
            "encrypted_credentials": encrypted_credentials,
            "account_email": connection.get("account_email") if connection else None,
        }
    )


def _credentials_from_connection(connection: dict) -> Credentials:
    if not connection or connection.get("status") != "connected":
        raise RuntimeError("The user's Google integration is not connected.")
    credentials_info = json.loads(
        decrypt_secret(connection["encrypted_credentials"])
    )
    return Credentials.from_authorized_user_info(credentials_info, SCOPES)


def build_google_service_for_user(
    user_id: str,
    api_name: str,
    api_version: str,
):
    """Build a short-lived Google client using only the selected user's token."""
    connection = _get_user_connection(user_id)
    credentials = _credentials_from_connection(connection)

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(partial(Request(), timeout=10))
        _persist_refreshed_credentials(user_id, connection, credentials)
    if not credentials.valid:
        raise RuntimeError("Google authorization is expired or revoked.")

    authorized_http = AuthorizedHttp(
        credentials,
        http=httplib2.Http(timeout=10),
    )
    return build(
        api_name,
        api_version,
        http=authorized_http,
        cache_discovery=False,
    )


def _get_user_connection(user_id: str) -> dict:
    """Sync adapter used by Google API tools running in worker threads."""
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(db.get_user_integration(user_id, "google"))
    raise RuntimeError("Google credentials must be loaded outside the event loop.")


def _persist_refreshed_credentials(
    user_id: str,
    connection: dict,
    credentials: Credentials,
) -> None:
    import asyncio

    update = {
        **connection,
        "encrypted_credentials": encrypt_secret(credentials.to_json()),
        "scopes": sorted(credentials.scopes or connection.get("scopes") or []),
    }
    asyncio.run(db.upsert_user_integration(update))


def revoke_google_credentials(credentials_json: str) -> None:
    credentials_info = json.loads(decrypt_secret(credentials_json))
    token = credentials_info.get("refresh_token") or credentials_info.get("token")
    if not token:
        return
    response = requests.post(
        "https://oauth2.googleapis.com/revoke",
        data={"token": token},
        timeout=10,
    )
    if not response.ok:
        raise RuntimeError(
            f"Google token revocation failed with HTTP {response.status_code}."
        )


def get_credentials_from_authorization_code(
    code: str,
    state: str,
    code_verifier: str,
) -> Credentials:
    flow = create_google_oauth_flow(state=state, code_verifier=code_verifier)
    flow.fetch_token(code=code, timeout=10)
    return flow.credentials
