
"""
Google OAuth 2.0 authentication shared by Gmail and Calendar tools.
"""

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# OAuth credential files
CREDENTIALS_DIR = PROJECT_ROOT / "credentials"

CLIENT_FILE = CREDENTIALS_DIR / "oauth_client_secret.json"
TOKEN_FILE = CREDENTIALS_DIR / "token.json"

# Minimum scopes required by this project
SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.events.owned",
]


def get_google_credentials():
    """
    Load and refresh Google OAuth credentials.

    The user must complete the OAuth flow once before using the tools.
    """

    if not TOKEN_FILE.exists():
        raise FileNotFoundError(
            "Google OAuth token not found. "
            "Run: python devtools/google_oauth_setup.py"
        )

    credentials = Credentials.from_authorized_user_file(
        str(TOKEN_FILE),
        SCOPES
    )

    # Refresh access token automatically when expired
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

        TOKEN_FILE.write_text(
            credentials.to_json(),
            encoding="utf-8"
        )

    if not credentials.valid:
        raise RuntimeError(
            "Google OAuth credentials are invalid or revoked. "
            "Run the OAuth setup script again."
        )

    return credentials


def build_google_service(api_name: str, api_version: str):
    """
    Build an authorized Google API service.

    Args:
        api_name: gmail or calendar
        api_version: v1 or v3

    Returns:
        Authorized Google API service.
    """

    credentials = get_google_credentials()

    return build(
        api_name,
        api_version,
        credentials=credentials,
        cache_discovery=False
    )
