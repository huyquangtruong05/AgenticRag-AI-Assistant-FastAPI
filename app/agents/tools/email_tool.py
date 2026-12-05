"""Send email through the authenticated user's Gmail account."""

import asyncio
import base64
import logging
import os
import traceback
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict

from .base import BaseTool

logger = logging.getLogger(__name__)

GMAIL_ERROR_MESSAGES = {
    "accessNotConfigured": (
        "Gmail API is not enabled in the Google Cloud project for this OAuth "
        "client. Enable the Gmail API, then retry."
    ),
    "serviceDisabled": (
        "Gmail API is disabled in the Google Cloud project for this OAuth "
        "client. Enable it, then retry."
    ),
    "insufficientPermissions": (
        "Google did not grant the Gmail send permission. Disconnect and reconnect "
        "Google, then grant Gmail send access."
    ),
    "domainPolicy": (
        "A Google Workspace administrator policy blocked this Gmail send request."
    ),
    "userRateLimitExceeded": (
        "The Gmail user rate limit was exceeded. Wait before retrying."
    ),
    "rateLimitExceeded": (
        "The Gmail API rate limit was exceeded. Wait before retrying."
    ),
    "quotaExceeded": (
        "The Gmail API quota was exceeded. Check Google Cloud quotas before retrying."
    ),
}


class EmailTool(BaseTool):
    @property
    def name(self) -> str:
        return "send_email"

    @property
    def description(self) -> str:
        return "Send an email through the user's connected Gmail account"

    async def execute(
        self,
        user_id: str,
        to: str,
        subject: str,
        body: str,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        return await asyncio.to_thread(
            self._execute_sync, user_id, to, subject, body
        )

    def _execute_sync(
        self, user_id: str, to: str, subject: str, body: str
    ) -> Dict[str, Any]:
        is_valid, missing = self.validate_params(
            required=["to", "subject", "body"],
            provided={"to": to, "subject": subject, "body": body},
        )
        if not is_valid:
            return self._error_response(
                f"Missing required parameters: {', '.join(missing)}"
            )

        stage = "building Gmail client"
        try:
            from googleapiclient.errors import HttpError
            from ...services.google_oauth import build_google_service_for_user

            service = build_google_service_for_user(
                user_id, api_name="gmail", api_version="v1"
            )
            stage = "building email"
            message = MIMEMultipart()
            message["to"] = to
            message["subject"] = subject
            message.attach(MIMEText(body, "plain", "utf-8"))
            raw_message = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode("utf-8")
            stage = "submitting email to Gmail"
            sent_message = (
                service.users()
                .messages()
                .send(userId="me", body={"raw": raw_message})
                .execute()
            )
            stage = "processing Gmail response"
            if not isinstance(sent_message, dict):
                logger.error(
                    "Gmail returned an unexpected response type: %s",
                    type(sent_message).__name__,
                )
                return self._error_response(
                    "Gmail may have accepted the email, but the app could not "
                    "verify the result. Check Sent before retrying to avoid a "
                    "duplicate."
                )
            logger.info("Gmail send completed for user %s", user_id)
            return self._success_response(
                {
                    "message_id": sent_message.get("id"),
                    "thread_id": sent_message.get("threadId"),
                    "to": to,
                    "subject": subject,
                    "labels": sent_message.get("labelIds", []),
                }
            )
        except HttpError as exc:
            status = getattr(getattr(exc, "resp", None), "status", None)
            if not isinstance(status, int) or not 400 <= status <= 599:
                status = None
            reason = next(
                (
                    detail.get("reason")
                    for detail in (getattr(exc, "error_details", None) or [])
                    if isinstance(detail, dict)
                    and isinstance(detail.get("reason"), str)
                    and detail.get("reason") in GMAIL_ERROR_MESSAGES
                ),
                None,
            )
            logger.error(
                "Gmail API request failed: status=%s reason=%s",
                status if status is not None else "unknown",
                reason or "unknown",
            )
            if reason:
                message = GMAIL_ERROR_MESSAGES[reason]
            elif status == 401:
                message = (
                    "Google rejected the Gmail access token. Reconnect Google "
                    "and grant Gmail send access."
                )
            else:
                message = (
                    "Gmail rejected the send request "
                    f"(HTTP {status if status is not None else 'unknown'}). "
                    "Check Gmail API enablement, Gmail send access, and "
                    "Google Workspace policies."
                )
            return self._error_response(message)
        except Exception as exc:
            frames = traceback.extract_tb(exc.__traceback__)
            origin = frames[-1] if frames else None
            logger.error(
                "Gmail send failed: exception=%s stage=%s location=%s:%s function=%s",
                type(exc).__name__,
                stage,
                os.path.basename(origin.filename) if origin else "unknown",
                origin.lineno if origin else "unknown",
                origin.name if origin else "unknown",
            )
            return self._error_response(
                "The app could not verify the email send outcome "
                f"({type(exc).__name__}). Check Sent before retrying to avoid "
                "a duplicate."
            )


email_tool = EmailTool()
