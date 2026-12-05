"""Static tool catalog and per-user tool discovery."""

import logging
import re
from typing import Any, Dict, List, Optional

from jsonschema import Draft202012Validator, SchemaError

from .base import BaseTool
from ...schemas.tool_schemas import TOOL_DEFINITIONS

logger = logging.getLogger(__name__)

RESERVED_CONTEXT_FIELDS = frozenset({
    "user_id",
    "access_token",
    "refresh_token",
    "api_key",
    "client_secret",
    "oauth_client_secret",
    "credential_path",
})


def _contains_reserved_property(schema: Any) -> bool:
    if isinstance(schema, dict):
        properties = schema.get("properties", {})
        if isinstance(properties, dict) and RESERVED_CONTEXT_FIELDS.intersection(
            name.lower() for name in properties
        ):
            return True
        return any(_contains_reserved_property(value) for value in schema.values())
    if isinstance(schema, list):
        return any(_contains_reserved_property(value) for value in schema)
    return False


class ToolRegistry:
    """Stores developer-defined tools, never user credentials."""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}
        self._registrations: Dict[str, Dict[str, Any]] = {}
        self._initialized = False

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return

        from .calendar_tool import calendar_tool
        from .email_tool import email_tool

        definitions = {
            definition["function"]["name"]: definition
            for definition in TOOL_DEFINITIONS
        }
        self.register(
            calendar_tool,
            definitions["create_calendar_event"],
            integration_id="google",
            required_scopes=[
                "https://www.googleapis.com/auth/calendar.events.owned"
            ],
            requires_confirmation=False,
        )
        self.register(
            email_tool,
            definitions["send_email"],
            integration_id="google",
            required_scopes=["https://www.googleapis.com/auth/gmail.send"],
            requires_confirmation=False,
        )
        self._initialized = True
        logger.info("Registered built-in tools: %s", list(self._tools))

    def register(
        self,
        tool: BaseTool,
        definition: Optional[Dict[str, Any]] = None,
        *,
        integration_id: str = "platform",
        required_scopes: Optional[List[str]] = None,
        requires_confirmation: Optional[bool] = None,
    ) -> None:
        """Register a developer tool and its validated LLM schema."""
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' is already registered")
        if definition is None:
            definition = next(
                (
                    item
                    for item in TOOL_DEFINITIONS
                    if item["function"]["name"] == tool.name
                ),
                None,
            )
        if (
            not isinstance(definition, dict)
            or definition.get("type") != "function"
            or definition.get("function", {}).get("name") != tool.name
            or not isinstance(
                definition.get("function", {}).get("parameters"), dict
            )
        ):
            raise ValueError(
                f"Tool '{tool.name}' must be registered with a matching function schema."
            )
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", tool.name):
            raise ValueError("Tool names must contain only letters, digits, '_' or '-'.")
        if requires_confirmation is None:
            raise ValueError(
                f"Tool '{tool.name}' must declare whether it requires confirmation."
            )
        if _contains_reserved_property(definition["function"]["parameters"]):
            raise ValueError(
                f"Tool '{tool.name}' schema contains a reserved execution-context field."
            )
        try:
            Draft202012Validator.check_schema(
                definition["function"]["parameters"]
            )
        except SchemaError as exc:
            raise ValueError(
                f"Tool '{tool.name}' has an invalid JSON Schema."
            ) from exc
        self._tools[tool.name] = tool
        self._registrations[tool.name] = {
            "definition": definition,
            "integration_id": integration_id,
            "required_scopes": required_scopes or [],
            "requires_confirmation": requires_confirmation,
        }

    def get_tool(self, name: str) -> Optional[BaseTool]:
        self._ensure_initialized()
        return self._tools.get(name)

    def get_registration(self, name: str) -> Optional[Dict[str, Any]]:
        """Return the static security metadata and schema for one tool."""
        self._ensure_initialized()
        return self._registrations.get(name)

    async def get_available_tools(self, user_id: str) -> List[Dict[str, Any]]:
        """Build the LLM tool schema from this user's connections and settings."""
        from ...config.database import db

        connections = await db.list_user_integrations(user_id)
        settings = await db.list_user_tool_settings(user_id)
        connected_by_id = {
            row["integration_id"]: row
            for row in connections
            if row.get("status") == "connected"
        }
        enabled_names = {
            row["tool_name"]
            for row in settings
            if row.get("enabled") is True
        }

        available: List[Dict[str, Any]] = []
        for name in sorted(enabled_names):
            registration = self.get_registration(name)
            if registration is None:
                continue
            integration_id = registration["integration_id"]
            if integration_id == "platform":
                available.append(registration["definition"])
                continue
            integration = connected_by_id.get(integration_id)
            if integration is None:
                continue
            granted_scopes = set(integration.get("scopes") or [])
            if not set(registration["required_scopes"]).issubset(granted_scopes):
                continue
            available.append(registration["definition"])
        return available

    def list_tools(self) -> List[str]:
        self._ensure_initialized()
        return list(self._tools)

    def is_valid_tool(self, name: str) -> bool:
        self._ensure_initialized()
        return name in self._tools


tool_registry = ToolRegistry()
