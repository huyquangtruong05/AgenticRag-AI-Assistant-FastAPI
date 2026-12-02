"""
Email Tool - Send Emails via Gmail API.

This tool allows the agent to send emails with:
- Plain text body
- Custom subject lines
- Sent from the Google account authorized through OAuth 2.0

Uses Google OAuth 2.0 user credentials.
No Service Account or Domain-Wide Delegation is required.
"""

import base64
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict

from .base import BaseTool

logger = logging.getLogger(__name__)


class EmailTool(BaseTool):
    """
    Tool for sending emails via Gmail API using Google OAuth 2.0.

    The user must authorize the application with the Gmail scope:
    https://www.googleapis.com/auth/gmail.send

    OAuth credentials are loaded by app.services.google_oauth.
    """

    def __init__(self):
        """Initialize the Email tool."""
        self._service = None
        self._initialized = False

    @property
    def name(self) -> str:
        """Tool name matching TOOL_DEFINITIONS."""
        return "send_email"

    @property
    def description(self) -> str:
        """Human-readable description."""
        return "Send an email via Gmail"

    def _get_service(self):
        """
        Lazily initialize and return the Gmail service using OAuth 2.0.

        Returns:
            Authenticated Gmail API service instance.

        Raises:
            FileNotFoundError: If the OAuth token file has not been created.
            Exception: If OAuth credentials are invalid or Gmail API setup fails.
        """
        if not self._initialized:
            try:
                # Shared OAuth helper used by both Gmail and Calendar.
                from ...services.google_oauth import build_google_service

                self._service = build_google_service(
                    api_name="gmail",
                    api_version="v1",
                )
                self._initialized = True

                logger.info("Gmail service initialized using Google OAuth 2.0.")

            except FileNotFoundError:
                logger.exception(
                    "Google OAuth token file was not found. "
                    "Run: python devtools/google_oauth_setup.py"
                )
                raise
            except Exception:
                logger.exception("Failed to initialize Gmail service.")
                raise

        return self._service

    async def execute(
        self,
        to: str,
        subject: str,
        body: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Send an email.

        Args:
            to: Recipient email address.
            subject: Email subject line.
            body: Email body content (plain text).
            **kwargs: Additional arguments (ignored).

        Returns:
            Dict with success status and message details or an error.
        """
        # Validate required parameters.
        is_valid, missing = self.validate_params(
            required=["to", "subject", "body"],
            provided={"to": to, "subject": subject, "body": body},
        )

        if not is_valid:
            return self._error_response(
                f"Missing required parameters: {', '.join(missing)}"
            )

        try:
            from googleapiclient.errors import HttpError
            from ...config.settings import get_settings

            settings = get_settings()
            service = self._get_service()

            # This should be the same Gmail address used in the OAuth login.
            sender_email = settings.google_calendar_email
            if not sender_email:
                raise ValueError(
                    "GOOGLE_CALENDAR_EMAIL is not configured in the .env file."
                )

            # Create the email message.
            message = MIMEMultipart()
            message["to"] = to
            message["from"] = sender_email
            message["subject"] = subject
            message.attach(MIMEText(body, "plain", "utf-8"))

            # Encode the message for Gmail API.
            raw_message = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode("utf-8")

            # 'me' means the Gmail account that completed OAuth authorization.
            sent_message = (
                service.users()
                .messages()
                .send(
                    userId="me",
                    body={"raw": raw_message},
                )
                .execute()
            )

            logger.info(
                "Email sent successfully: ID=%s, To='%s', Subject='%s'",
                sent_message.get("id"),
                to,
                subject,
            )

            return self._success_response(
                {
                    "message_id": sent_message.get("id"),
                    "thread_id": sent_message.get("threadId"),
                    "to": to,
                    "subject": subject,
                    "from": sender_email,
                    "labels": sent_message.get("labelIds", []),
                }
            )

        except ImportError as e:
            return self._error_response(
                "Google API packages are not installed. Run: "
                "pip install google-api-python-client google-auth "
                f"google-auth-oauthlib. Error: {str(e)}"
            )
        except HttpError as e:
            logger.exception("Gmail API error.")
            return self._error_response(f"Gmail API error: {str(e)}")
        except Exception as e:
            logger.exception("Failed to send email.")
            return self._error_response(f"Failed to send email: {str(e)}")


# Global tool instance.
email_tool = EmailTool()
