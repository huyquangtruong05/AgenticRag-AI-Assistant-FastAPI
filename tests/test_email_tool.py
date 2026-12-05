import json
import unittest
from unittest.mock import Mock, patch

import httplib2
from googleapiclient.errors import HttpError

from app.agents.tools.email_tool import EmailTool


class EmailToolTests(unittest.TestCase):
    def _service_with_error(self, status, reason):
        body = json.dumps(
            {
                "error": {
                    "code": status,
                    "message": "Provider error detail",
                    "errors": [
                        {
                            "domain": "global",
                            "reason": reason,
                            "message": "Provider error detail",
                        }
                    ],
                }
            }
        ).encode("utf-8")
        http_error = HttpError(httplib2.Response({"status": str(status)}), body)

        service = Mock()
        service.users.return_value.messages.return_value.send.return_value.execute.side_effect = (
            http_error
        )
        return service

    def test_api_disabled_error_is_actionable(self):
        service = self._service_with_error(403, "accessNotConfigured")
        with patch(
            "app.services.google_oauth.build_google_service_for_user",
            return_value=service,
        ):
            result = EmailTool()._execute_sync(
                "user-id",
                "recipient@example.com",
                "Test",
                "Test body",
            )

        self.assertFalse(result["success"])
        self.assertIn("Enable the Gmail API", result["error"])
        self.assertNotIn("Provider error detail", result["error"])

    def test_missing_gmail_permission_suggests_reconnection(self):
        service = self._service_with_error(403, "insufficientPermissions")
        with patch(
            "app.services.google_oauth.build_google_service_for_user",
            return_value=service,
        ):
            result = EmailTool()._execute_sync(
                "user-id",
                "recipient@example.com",
                "Test",
                "Test body",
            )

        self.assertFalse(result["success"])
        self.assertIn("Disconnect and reconnect Google", result["error"])

    def test_unexpected_error_warns_to_check_sent_before_retrying(self):
        service = Mock()
        service.users.return_value.messages.return_value.send.return_value.execute.side_effect = (
            TypeError("response processing failed")
        )
        with patch(
            "app.services.google_oauth.build_google_service_for_user",
            return_value=service,
        ):
            result = EmailTool()._execute_sync(
                "user-id",
                "recipient@example.com",
                "Test",
                "Test body",
            )

        self.assertFalse(result["success"])
        self.assertIn("Check Sent before retrying", result["error"])
        self.assertNotIn("recipient@example.com", result["error"])


if __name__ == "__main__":
    unittest.main()
