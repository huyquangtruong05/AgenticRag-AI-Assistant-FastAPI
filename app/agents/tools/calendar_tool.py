"""
Calendar Tool - Schedule Meetings via Google Calendar API.

This tool allows the agent to create calendar events with:
- Automatic Google Meet link generation
- Multiple attendees
- Timezone support
- RAG-informed durations (e.g., "standard consultation = 30 min")

Uses Google OAuth 2.0 user credentials.
No Service Account or Domain-Wide Delegation is required.
"""

import logging
import uuid
import asyncio
from typing import Any, Dict, List, Optional

from .base import BaseTool

logger = logging.getLogger(__name__)


class CalendarTool(BaseTool):
    """
    Tool for creating Google Calendar events using Google OAuth 2.0.

    The user must authorize the application with the Calendar scope:
    https://www.googleapis.com/auth/calendar.events.owned

    OAuth credentials are loaded by app.services.google_oauth.
    """

    def __init__(self):
        """Initialize a stateless Calendar tool."""

    @property
    def name(self) -> str:
        """Tool name matching TOOL_DEFINITIONS."""
        return "create_calendar_event"

    @property
    def description(self) -> str:
        """Human-readable description."""
        return "Create a calendar event/meeting on Google Calendar"

    async def execute(
        self,
        user_id: str,
        summary: str,
        start_datetime: str,
        end_datetime: str,
        description: str = "",
        attendees: Optional[List[str]] = None,
        timezone: str = "Asia/Ho_Chi_Minh",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create a calendar event.

        Args:
            summary: Event title/summary.
            start_datetime: Start time in ISO 8601 format
                (e.g. '2026-12-15T14:00:00').
            end_datetime: End time in ISO 8601 format
                (e.g. '2026-12-15T15:00:00').
            description: Optional event description.
            attendees: Optional list of attendee email addresses.
            timezone: IANA timezone name. Defaults to Asia/Ho_Chi_Minh.
            **kwargs: Additional arguments (ignored).

        Returns:
            Dict with success status and event details or an error message.
        """
        return await asyncio.to_thread(
            self._execute_sync,
            user_id,
            summary,
            start_datetime,
            end_datetime,
            description,
            attendees,
            timezone,
        )

    def _execute_sync(
        self,
        user_id: str,
        summary: str,
        start_datetime: str,
        end_datetime: str,
        description: str,
        attendees: Optional[List[str]],
        timezone: str,
    ) -> Dict[str, Any]:
        # Validate required parameters.
        is_valid, missing = self.validate_params(
            required=["summary", "start_datetime", "end_datetime"],
            provided={
                "summary": summary,
                "start_datetime": start_datetime,
                "end_datetime": end_datetime,
            },
        )

        if not is_valid:
            return self._error_response(
                f"Missing required parameters: {', '.join(missing)}"
            )

        try:
            from googleapiclient.errors import HttpError
            from ...config.settings import get_settings
            from ...services.google_oauth import build_google_service_for_user

            settings = get_settings()
            service = build_google_service_for_user(
                user_id, api_name="calendar", api_version="v3"
            )
            # Build the event body and request a new Google Meet conference.
            event = {
                "summary": summary,
                "description": description or "Scheduled via Agentic RAG Assistant",
                "start": {
                    "dateTime": start_datetime,
                    "timeZone": timezone,
                },
                "end": {
                    "dateTime": end_datetime,
                    "timeZone": timezone,
                },
                "conferenceData": {
                    "createRequest": {
                        # Each event should have a unique conference request ID.
                        "requestId": f"agentic-rag-{uuid.uuid4().hex}",
                        "conferenceSolutionKey": {
                            "type": "hangoutsMeet",
                        },
                    },
                },
            }

            # Add only invited guests. Google Calendar identifies the
            # authenticated account as the organizer automatically.
            # Do not set attendees[].organizer because it is read-only.
            attendee_list = []
            if attendees:
                seen_emails = set()
                for attendee_email in attendees:
                    normalized_email = attendee_email.strip()

                    if not normalized_email:
                        continue

                    # Avoid duplicate invitations.
                    email_key = normalized_email.lower()
                    if email_key in seen_emails:
                        continue

                    seen_emails.add(email_key)
                    attendee_list.append({"email": normalized_email})

            if attendee_list:
                event["attendees"] = attendee_list

            # Create the event. conferenceDataVersion=1 is required
            # to request Google Meet conference details.
            created_event = (
                service.events()
                .insert(
                    calendarId=settings.google_calendar_id,
                    body=event,
                    conferenceDataVersion=1,
                    sendUpdates="all",
                )
                .execute()
            )

            # Extract the Google Meet link, if Google returned one.
            meet_link = None
            conference_data = created_event.get("conferenceData", {})
            for entry_point in conference_data.get("entryPoints", []):
                if entry_point.get("entryPointType") == "video":
                    meet_link = entry_point.get("uri")
                    break

            logger.info("Calendar event created for user %s", user_id)

            return self._success_response(
                {
                    "event_id": created_event.get("id"),
                    "event_link": created_event.get("htmlLink"),
                    "meet_link": meet_link,
                    "summary": created_event.get("summary"),
                    "organizer": created_event.get("organizer", {}).get("email"),
                    "start": created_event.get("start"),
                    "end": created_event.get("end"),
                    "attendees": [
                        attendee.get("email")
                        for attendee in created_event.get("attendees", [])
                    ],
                    "status": created_event.get("status"),
                }
            )

        except ImportError as e:
            return self._error_response(
                "Google API packages are not installed. Run: "
                "pip install google-api-python-client google-auth "
                f"google-auth-oauthlib. Error: {str(e)}"
            )
        except HttpError as e:
            logger.error("Calendar API request failed for user %s", user_id)
            return self._error_response("Google Calendar rejected the event request.")
        except Exception as e:
            logger.error(
                "Calendar event creation failed for user %s (%s)",
                user_id,
                type(e).__name__,
            )
            return self._error_response(
                "Could not create the event. Check the Calendar connection and permissions."
            )


# Global tool instance.
calendar_tool = CalendarTool()
