"""Centralized, user-scoped validation and execution for agent tools."""

import asyncio
import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from jsonschema import FormatChecker, ValidationError, validate

from ...config.database import db
from ...config.settings import get_settings
from .registry import RESERVED_CONTEXT_FIELDS, ToolRegistry, tool_registry

logger = logging.getLogger(__name__)


class ToolExecutionError(Exception):
    """Raised when an execution is denied by a platform policy."""


class ToolExecutor:
    def __init__(
        self,
        registry: ToolRegistry = tool_registry,
        database: Any = db,
        timeout_seconds: int = 30,
        max_executions_per_minute: int = 10,
    ) -> None:
        self.registry = registry
        self.database = database
        self.timeout_seconds = timeout_seconds
        self.max_executions_per_minute = max_executions_per_minute

    async def execute_tool(
        self,
        user_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
        *,
        confirmed: bool = False,
    ) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]]]:
        registration = self.registry.get_registration(tool_name)
        tool = self.registry.get_tool(tool_name)
        if registration is None or tool is None:
            return self._failure("Unknown tool."), None
        if not isinstance(arguments, dict):
            return self._failure("Tool arguments must be a JSON object."), None
        if RESERVED_CONTEXT_FIELDS.intersection(
            name.lower() for name in arguments
        ):
            return self._failure(
                "Tool arguments contain a reserved execution-context field."
            ), None

        try:
            validate(
                arguments,
                registration["definition"]["function"]["parameters"],
                format_checker=FormatChecker(),
            )
        except ValidationError as exc:
            return self._failure(f"Invalid tool arguments: {exc.message}"), None

        integration_id = registration["integration_id"]
        connection: Optional[Dict[str, Any]] = None
        if integration_id != "platform":
            connection = await self.database.get_user_integration(
                user_id, integration_id
            )
            if not connection or connection.get("status") != "connected":
                return self._failure("The required integration is not connected."), None

        enabled = await self.database.is_tool_enabled(user_id, tool_name)
        if not enabled:
            return self._failure("This tool is disabled for your account."), None

        granted_scopes = set((connection or {}).get("scopes") or [])
        if not set(registration["required_scopes"]).issubset(granted_scopes):
            return self._failure(
                "The integration is missing permissions required by this tool."
            ), None

        if registration["requires_confirmation"] and not confirmed:
            action_json = json.dumps(
                arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
            action_hash = hashlib.sha256(action_json.encode("utf-8")).hexdigest()
            expires_at = datetime.now(timezone.utc).timestamp() + 300
            pending = await self.database.create_pending_action(
                user_id=user_id,
                tool_name=tool_name,
                arguments=arguments,
                arguments_hash=action_hash,
                expires_at=datetime.fromtimestamp(expires_at, timezone.utc).isoformat(),
            )
            return (
                {
                    "success": True,
                    "result": {"confirmation_required": True},
                    "error": None,
                },
                {
                    "confirmation_id": pending["id"],
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "expires_at": pending["expires_at"],
                },
            )

        allowed = await self.database.consume_tool_rate_limit(
            user_id, self.max_executions_per_minute
        )
        if not allowed:
            return self._failure("Tool rate limit exceeded. Try again shortly."), None

        execution_id = await self.database.start_tool_execution(
            user_id=user_id,
            tool_name=tool_name,
            integration_id=integration_id,
        )
        started = time.monotonic()
        try:
            result = await asyncio.wait_for(
                tool.execute(user_id=user_id, **arguments),
                timeout=self.timeout_seconds,
            )
            if not isinstance(result, dict) or not isinstance(
                result.get("success"), bool
            ):
                raise TypeError("Tool returned an invalid response.")
            status = "success" if result["success"] else "error"
            safe_error = "tool_error" if not result["success"] else None
        except asyncio.TimeoutError:
            result = self._failure("Tool execution timed out.")
            status = "error"
            safe_error = "timeout"
        except Exception:
            logger.exception("Tool execution failed for %s", tool_name)
            result = self._failure("Tool execution failed.")
            status = "error"
            safe_error = "execution_error"
        finally:
            duration_ms = int((time.monotonic() - started) * 1000)

        await self.database.finish_tool_execution(
            user_id=user_id,
            execution_id=execution_id,
            status=status,
            duration_ms=duration_ms,
            error_code=safe_error,
        )
        return result, None

    async def confirm_pending_action(
        self, user_id: str, confirmation_id: str
    ) -> Dict[str, Any]:
        pending = await self.database.claim_pending_action(
            user_id=user_id,
            confirmation_id=confirmation_id,
        )
        if not pending:
            raise ToolExecutionError(
                "Confirmation is invalid, expired, or has already been used."
            )

        arguments = pending["arguments"]
        action_json = json.dumps(
            arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        action_hash = hashlib.sha256(action_json.encode("utf-8")).hexdigest()
        if action_hash != pending["arguments_hash"]:
            await self.database.finish_pending_action(
                user_id, confirmation_id, "failed"
            )
            raise ToolExecutionError("The pending action failed integrity validation.")

        result, unexpected_pending = await self.execute_tool(
            user_id,
            pending["tool_name"],
            arguments,
            confirmed=True,
        )
        if unexpected_pending:
            await self.database.finish_pending_action(
                user_id, confirmation_id, "failed"
            )
            raise ToolExecutionError("The action could not be confirmed.")

        await self.database.finish_pending_action(
            user_id,
            confirmation_id,
            "completed" if result["success"] else "failed",
        )
        return result

    @staticmethod
    def _failure(message: str) -> Dict[str, Any]:
        return {"success": False, "result": None, "error": message}


tool_executor = ToolExecutor(
    max_executions_per_minute=get_settings().max_tool_executions_per_minute
)
