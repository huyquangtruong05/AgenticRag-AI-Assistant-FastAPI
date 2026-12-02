
"""
Run this script once to authorize your personal Google account.
"""

import os
import sys
from pathlib import Path

# Add project root to Python import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from google_auth_oauthlib.flow import InstalledAppFlow

from app.services.google_oauth import (
    CLIENT_FILE,
    TOKEN_FILE,
    SCOPES,
)


def main():

    # 1. Check OAuth client file
    if not CLIENT_FILE.exists():
        raise FileNotFoundError(
            f"OAuth client file not found: {CLIENT_FILE}\n"
            "Download the Desktop App JSON from Google Cloud Console."
        )

    # 2. Create OAuth flow
    flow = InstalledAppFlow.from_client_secrets_file(
        str(CLIENT_FILE),
        SCOPES
    )

    print("Starting Google OAuth 2.0 authentication...")
    print("A browser window will open. Sign in with your personal Gmail.")

    # 3. Open browser and request offline access
    credentials = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent"
    )

    # 4. Save tokens
    TOKEN_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    TOKEN_FILE.write_text(
        credentials.to_json(),
        encoding="utf-8"
    )

    # Restrict permissions where supported
    try:
        os.chmod(TOKEN_FILE, 0o600)
    except OSError:
        pass

    print("\nGoogle OAuth authentication successful!")
    print(f"Token saved at: {TOKEN_FILE}")
    print("Gmail and Google Calendar are ready to use.")


if __name__ == "__main__":
    main()
