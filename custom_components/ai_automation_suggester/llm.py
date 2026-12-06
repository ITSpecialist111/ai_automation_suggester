"""Home Assistant 2026.12+ LLM tools platform for AI Automation Suggester."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, callback

from .const import ATTR_CUSTOM_PROMPT, ATTR_PROVIDER_CONFIG, DOMAIN
from .coordinator import AIAutomationCoordinator
from .error_utils import sanitize_provider_error
from .store import async_get_suggestion_store

try:
    from homeassistant.components.llm import LLMTools
    from homeassistant.helpers.llm import (
        LLM_API_HOME_ASSISTANT,
        LLMContext,
        Tool,
        ToolAnnotations,
        ToolInput,
        ToolResult,
    )

    _HAS_HA_LLM_PLATFORM = True
except ImportError:  # pragma: no cover - Home Assistant < 2026.12 fallback
    LLMTools = Any  # type: ignore[assignment,misc]
    LLM_API_HOME_ASSISTANT = "home_assistant"
    LLMContext = Any  # type: ignore[assignment,misc]
    Tool = object  # type: ignore[assignment,misc]
    ToolAnnotations = None  # type: ignore[assignment,misc]
    ToolInput = Any  # type: ignore[assignment,misc]
    ToolResult = None  # type: ignore[assignment,misc]
    _HAS_HA_LLM_PLATFORM = False

_MAX_LIST_LIMIT = 25

LLM_PROMPT = (
    "Use the ai_automation_suggester tools to list, generate, or update review-only "
    "Home Assistant automation suggestions. Generated suggestions are never installed "
    "automatically; present the YAML for the user to review."
)


def _resolve_coordinator(
    hass: HomeAssistant, provider_config: str | None = None
) -> AIAutomationCoordinator | None:
    domain_data = hass.data.get(DOMAIN, {})
    if not isinstance(domain_data, dict):
        return None
    if provider_config:
        candidate = domain_data.get(provider_config)
        return candidate if isinstance(candidate, AIAutomationCoordinator) else None
    for value in domain_data.values():
        if isinstance(value, AIAutomationCoordinator):
            return value
    return None


def _serialize_suggestion(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item.get("id"),
        "title": item.get("title"),
        "description": item.get("description"),
        "yaml": item.get("yamlCode") or item.get("yaml_block"),
        "status": item.get("status"),
        "provider": item.get("provider"),
        "model": item.get("model"),
        "created_at": item.get("created_at"),
        "entities_used": item.get("entities_used", []),
        "services_used": item.get("services_used", []),
        "confidence": item.get("confidence"),
        "warnings": item.get("warnings", []),
    }


if _HAS_HA_LLM_PLATFORM:

    class ListSuggestionsTool(Tool):
        """Read-only LLM tool to inspect stored automation suggestions."""

        name = f"{DOMAIN}__list_suggestions"
        title = "List AI automation suggestions"
        description = (
            "List stored review-only automation suggestions from AI Automation Suggester, "
            "optionally filtered by review status (new, accepted, declined, dismissed)."
        )
        annotations = ToolAnnotations(
            read_only=True,
            destructive=False,
            idempotent=True,
            open_world=False,
        )
        integration = DOMAIN
        parameters = vol.Schema(
            {
                vol.Optional("status"): vol.In(["new", "accepted", "declined", "dismissed"]),
                vol.Optional("limit", default=10): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=_MAX_LIST_LIMIT)
                ),
            }
        )

        async def async_call(
            self, hass: HomeAssistant, tool_input: ToolInput, llm_context: LLMContext
        ) -> ToolResult:
            args = self.parameters(tool_input.tool_args or {})
            items = await async_get_suggestion_store(hass).async_list()
            status_filter = args.get("status")
            if status_filter:
                items = [item for item in items if item.get("status") == status_filter]
            limited = [_serialize_suggestion(item) for item in items[: args["limit"]]]
            return ToolResult(
                data={
                    "total_matching": len(items),
                    "returned": len(limited),
                    "suggestions": limited,
                }
            )

    class GenerateSuggestionsTool(Tool):
        """LLM tool to trigger on-demand review-only automation suggestions."""

        name = f"{DOMAIN}__generate_suggestions"
        title = "Generate AI automation suggestions"
        description = (
            "Generate review-only Home Assistant automation suggestions using the "
            "configured AI Automation Suggester provider. Does not create or modify "
            "live Home Assistant automations."
        )
        annotations = ToolAnnotations(
            read_only=False,
            destructive=False,
            idempotent=False,
            open_world=True,
        )
        integration = DOMAIN
        parameters = vol.Schema(
            {
                vol.Optional(ATTR_PROVIDER_CONFIG): str,
                vol.Optional(ATTR_CUSTOM_PROMPT): str,
                vol.Optional("all_entities", default=True): bool,
                vol.Optional("domains", default=[]): [str],
                vol.Optional("entity_limit", default=50): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=500)
                ),
            }
        )

        async def async_call(
            self, hass: HomeAssistant, tool_input: ToolInput, llm_context: LLMContext
        ) -> ToolResult:
            args = self.parameters(tool_input.tool_args or {})
            coordinator = _resolve_coordinator(hass, args.get(ATTR_PROVIDER_CONFIG))
            if coordinator is None:
                return ToolResult(
                    data={"error": "No AI Automation Suggester provider is configured."},
                    error=True,
                )
            try:
                await coordinator.async_generate_suggestions(
                    custom_prompt=args.get(ATTR_CUSTOM_PROMPT),
                    all_entities=args["all_entities"],
                    domains=args["domains"],
                    entity_limit=args["entity_limit"],
                    automation_read_yaml=False,
                    script_read_yaml=False,
                )
            except Exception as err:  # noqa: BLE001
                return ToolResult(
                    data={"error": sanitize_provider_error(err)},
                    error=True,
                )

            data = coordinator.data or {}
            run_items = data.get("last_run_suggestions")
            if run_items is None:
                latest = data.get("suggestion")
                run_items = [latest] if isinstance(latest, dict) else []
            processed = data.get("last_run_entities_processed")
            if processed is None:
                processed = data.get("entities_processed") or []
            return ToolResult(
                data={
                    "provider": data.get("provider"),
                    "model": data.get("model"),
                    "entities_processed_count": len(processed),
                    "suggestions": [
                        _serialize_suggestion(item) for item in run_items if isinstance(item, dict)
                    ],
                    "warnings": data.get("warnings") or [],
                }
            )

    class UpdateSuggestionStatusTool(Tool):
        """LLM tool to update the review status of a stored suggestion."""

        name = f"{DOMAIN}__update_suggestion_status"
        title = "Update AI automation suggestion status"
        description = (
            "Mark a stored AI Automation Suggester item as new, accepted, declined, or dismissed."
        )
        annotations = ToolAnnotations(
            read_only=False,
            destructive=False,
            idempotent=True,
            open_world=False,
        )
        integration = DOMAIN
        parameters = vol.Schema(
            {
                vol.Required("suggestion_id"): str,
                vol.Required("status"): vol.In(["new", "accepted", "declined", "dismissed"]),
            }
        )

        async def async_call(
            self, hass: HomeAssistant, tool_input: ToolInput, llm_context: LLMContext
        ) -> ToolResult:
            args = self.parameters(tool_input.tool_args or {})
            updated = await async_get_suggestion_store(hass).async_update_status(
                args["suggestion_id"], args["status"]
            )
            if updated is None:
                return ToolResult(
                    data={"error": f"Suggestion '{args['suggestion_id']}' not found."},
                    error=True,
                )
            return ToolResult(data={"suggestion": _serialize_suggestion(updated)})


@callback
def async_get_tools(
    hass: HomeAssistant, llm_context: LLMContext, api_id: str
) -> LLMTools | None:
    """Return AI Automation Suggester LLM tools for Home Assistant's admin LLM API."""
    if not _HAS_HA_LLM_PLATFORM or api_id != LLM_API_HOME_ASSISTANT:
        return None
    if _resolve_coordinator(hass) is None:
        return None
    return LLMTools(
        tools=[
            ListSuggestionsTool(),
            GenerateSuggestionsTool(),
            UpdateSuggestionStatusTool(),
        ],
        prompt=LLM_PROMPT,
    )
