"""Coordinator for AI Automation Suggester."""

from __future__ import annotations

import asyncio
import inspect
import logging
import random
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp
import anyio
import yaml
from homeassistant import const as ha_const
from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
)
from homeassistant.helpers import (
    device_registry as dr,
)
from homeassistant.helpers import (
    entity_registry as er,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

try:
    from homeassistant.helpers import floor_registry as fr
except ImportError:  # pragma: no cover - older HA / lightweight stubs
    fr = None  # type: ignore[assignment]

try:
    from homeassistant.helpers import label_registry as lr
except ImportError:  # pragma: no cover - older HA / lightweight stubs
    lr = None  # type: ignore[assignment]

from .const import (
    CONF_ANTHROPIC_API_KEY,
    CONF_ANTHROPIC_MODEL,
    CONF_ATLARA_API_KEY,
    CONF_ATLARA_MODEL,
    CONF_ATLARA_TEMPERATURE,
    CONF_ATLASCLOUD_API_KEY,
    CONF_ATLASCLOUD_MODEL,
    CONF_ATLASCLOUD_TEMPERATURE,
    CONF_CHEAPERINFERENCE_API_KEY,
    CONF_CHEAPERINFERENCE_MODEL,
    CONF_CHEAPERINFERENCE_REASONING_MAX_TOKENS,
    CONF_CHEAPERINFERENCE_TEMPERATURE,
    CONF_CUSTOM_OPENAI_API_KEY,
    CONF_CUSTOM_OPENAI_ENDPOINT,
    CONF_CUSTOM_OPENAI_MODEL,
    CONF_CUSTOM_OPENAI_TEMPERATURE,
    CONF_CUSTOM_SYSTEM_PROMPT,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_DOMAINS,
    CONF_EXCLUDED_ENTITIES,
    CONF_GENERIC_OPENAI_API_KEY,
    CONF_GENERIC_OPENAI_ENDPOINT,
    CONF_GENERIC_OPENAI_MODEL,
    CONF_GENERIC_OPENAI_TEMPERATURE,
    CONF_GOOGLE_API_KEY,
    CONF_GOOGLE_MODEL,
    CONF_GOOGLE_TEMPERATURE,
    CONF_GROQ_API_KEY,
    CONF_GROQ_MODEL,
    CONF_GROQ_TEMPERATURE,
    CONF_HISTORY_RETENTION,
    CONF_HOPSCOTCH_API_KEY,
    CONF_HOPSCOTCH_MODEL,
    CONF_HOPSCOTCH_TEMPERATURE,
    CONF_LITELLM_API_BASE,
    CONF_LITELLM_API_KEY,
    CONF_LITELLM_MODEL,
    CONF_LITELLM_TEMPERATURE,
    CONF_LOCALAI_HTTPS,
    CONF_LOCALAI_IP_ADDRESS,
    CONF_LOCALAI_MODEL,
    CONF_LOCALAI_PORT,
    CONF_LOCALAI_TEMPERATURE,
    CONF_MARTLLM_API_KEY,
    CONF_MARTLLM_MODEL,
    CONF_MARTLLM_TEMPERATURE,
    CONF_MAX_INPUT_TOKENS,
    CONF_MAX_OUTPUT_TOKENS,
    CONF_MAX_TOKENS,
    CONF_MINIMAX_API_KEY,
    CONF_MINIMAX_BASE_URL,
    CONF_MINIMAX_MODEL,
    CONF_MINIMAX_TEMPERATURE,
    CONF_MISTRAL_API_KEY,
    CONF_MISTRAL_MODEL,
    CONF_MISTRAL_TEMPERATURE,
    CONF_OLLAMA_API_KEY,
    CONF_OLLAMA_BASE_URL,
    CONF_OLLAMA_DISABLE_THINK,
    CONF_OLLAMA_HTTPS,
    CONF_OLLAMA_IP_ADDRESS,
    CONF_OLLAMA_MODEL,
    CONF_OLLAMA_PORT,
    CONF_OLLAMA_TEMPERATURE,
    CONF_OPENAI_API_KEY,
    CONF_OPENAI_AZURE_API_KEY,
    CONF_OPENAI_AZURE_API_VERSION,
    CONF_OPENAI_AZURE_DEPLOYMENT_ID,
    CONF_OPENAI_AZURE_ENDPOINT,
    CONF_OPENAI_AZURE_TEMPERATURE,
    CONF_OPENAI_MODEL,
    CONF_OPENAI_REASONING_EFFORT,
    CONF_OPENAI_TEMPERATURE,
    CONF_OPENROUTER_API_KEY,
    CONF_OPENROUTER_MODEL,
    CONF_OPENROUTER_REASONING_MAX_TOKENS,
    CONF_OPENROUTER_TEMPERATURE,
    CONF_OPPER_API_KEY,
    CONF_OPPER_MODEL,
    CONF_OPPER_TEMPERATURE,
    CONF_PERPLEXITY_API_KEY,
    CONF_PERPLEXITY_MODEL,
    CONF_PERPLEXITY_TEMPERATURE,
    CONF_PROVIDER,
    CONF_RAPIDMLX_BASE_URL,
    CONF_RAPIDMLX_MODEL,
    CONF_RAPIDMLX_TEMPERATURE,
    CONF_REQUEST_TIMEOUT,
    CONF_REQUESTY_API_KEY,
    CONF_REQUESTY_MODEL,
    CONF_REQUESTY_REASONING_MAX_TOKENS,
    CONF_REQUESTY_TEMPERATURE,
    CONF_RUNCRATE_API_KEY,
    CONF_RUNCRATE_MODEL,
    CONF_RUNCRATE_TEMPERATURE,
    CONF_SAETTAAI_API_KEY,
    CONF_SAETTAAI_MODEL,
    CONF_SAETTAAI_TEMPERATURE,
    CONF_TRUSTEDROUTER_API_KEY,
    CONF_TRUSTEDROUTER_MODEL,
    CONF_TRUSTEDROUTER_TEMPERATURE,
    CONF_WORLDROUTER_API_KEY,
    CONF_WORLDROUTER_MODEL,
    CONF_WORLDROUTER_TEMPERATURE,
    DEFAULT_HISTORY_RETENTION,
    DEFAULT_MAX_TOKENS,
    DEFAULT_MODELS,
    DEFAULT_OPENAI_REASONING_EFFORT,
    DEFAULT_RAPIDMLX_BASE_URL,
    DEFAULT_REQUEST_TIMEOUT,
    DEFAULT_TEMPERATURE,
    DOMAIN,
    ENDPOINT_ANTHROPIC,
    ENDPOINT_ATLARA,
    ENDPOINT_ATLASCLOUD,
    ENDPOINT_CHEAPERINFERENCE,
    ENDPOINT_GROQ,
    ENDPOINT_HOPSCOTCH,
    ENDPOINT_LOCALAI,
    ENDPOINT_MARTLLM,
    ENDPOINT_MISTRAL,
    ENDPOINT_OPENAI,
    ENDPOINT_OPENROUTER,
    ENDPOINT_OPPER,
    ENDPOINT_PERPLEXITY,
    ENDPOINT_REQUESTY,
    ENDPOINT_RUNCRATE,
    ENDPOINT_SAETTAAI,
    ENDPOINT_TRUSTEDROUTER,
    ENDPOINT_WORLDROUTER,
    MINIMAX_BASE_URLS,
    VERSION_ANTHROPIC,
)
from .endpoint_utils import bearer_auth_headers, ollama_api_candidates, ollama_base_url, openai_chat_endpoint
from .error_utils import redact_credentials, sanitize_provider_error
from .language_utils import suggestion_language_instruction
from .model_catalog import (
    chat_token_parameter,
    compatibility_warnings,
    google_json_schema_response_format,
    json_schema_response_format,
    model_uses_responses_api,
    should_send_temperature,
    supports_json_schema,
)
from .store import async_get_suggestion_store
from .suggestions import (
    STRUCTURED_OUTPUT_INSTRUCTIONS,
    format_suggestion_notification,
    parse_suggestion_response,
    response_was_truncated,
)

_LOGGER = logging.getLogger(__name__)

RAW_RESPONSE_LOG_LIMIT = 50_000
_SENSITIVE_ATTR_KEYS = frozenset(
    {"access_token", "api_key", "authorization", "client_secret", "password", "secret", "token", "webhook_id"}
)

SYSTEM_PROMPT = """You are an AI assistant that generates Home Assistant automations
based on entities, areas, floors, labels, and devices, and suggests improvements to existing automations.

For each entity:
1. Understand its function, state, attributes, and placement.
2. Suggest context-aware automations or tweaks referencing real entity_ids.

Integrate any requested theme, review existing automations, and match the household language when evident.
"""


def _parse_ha_version(raw_version: Any) -> tuple[int, int] | None:
    if not isinstance(raw_version, str):
        return None
    parts = raw_version.strip().split(".")
    if len(parts) < 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def _yaml_syntax_instruction(raw_version: Any) -> str:
    parsed = _parse_ha_version(raw_version)
    if parsed is not None and parsed < (2024, 10):
        return (
            "Use Home Assistant 2024 YAML compatible with this instance: "
            "trigger/condition/action keys with platform and service."
        )
    if parsed is not None and parsed < (2026, 11):
        return (
            "Use modern Home Assistant YAML: plural triggers/conditions/actions keys "
            "and trigger/action keys (not platform/service)."
        )
    return (
        "Use modern Home Assistant 2026.12 YAML: plural triggers/conditions/actions keys, "
        "trigger/action keys (not platform/service), target selectors (with optional exclude "
        "blocks), and purpose-specific triggers such as button.pressed/button.held where supported."
    )


def _resolve_ha_version(hass: HomeAssistant) -> Any:
    config = getattr(hass, "config", None)
    return getattr(config, "version", None) or getattr(ha_const, "__version__", None)


def _default_system_prompt(hass: HomeAssistant) -> str:
    return f"{SYSTEM_PROMPT.rstrip()}\n\n{_yaml_syntax_instruction(_resolve_ha_version(hass))}\n"


@dataclass(frozen=True)
class PromptBuildResult:
    """Prompt text plus an exact record of the context sent to the model."""

    prompt: str
    entity_ids: tuple[str, ...]
    warnings: tuple[str, ...]


class AIAutomationCoordinator(DataUpdateCoordinator):
    """Build prompts, call the configured provider, and publish suggestions."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.hass = hass
        self.entry = entry
        self.previous_entities: dict[str, dict] = {}
        self.last_update: datetime | None = None
        self.session = async_get_clientsession(hass)
        self._generation_lock = asyncio.Lock()
        self._last_error: str | None = None
        self._last_response_metadata: dict[str, Any] = {}

        self.SYSTEM_PROMPT = _default_system_prompt(hass)
        self.scan_all = False
        self.selected_domains: list[str] = []
        self.excluded_domains: list[str] = self._opt_list(CONF_EXCLUDED_DOMAINS)
        self.excluded_entities: list[str] = self._opt_list(CONF_EXCLUDED_ENTITIES)
        self.excluded_areas: list[str] = self._opt_list(CONF_EXCLUDED_AREAS)
        self.entity_limit = 200
        self.automation_read_file = False  # Default automation reading mode
        self.automation_limit = 100
        self.script_read_file = False  # Default script reading mode
        self.script_limit = 100    

        coordinator_options: dict[str, Any] = {
            "name": DOMAIN,
            "update_interval": None,
        }
        # Home Assistant added the explicit config_entry parameter after the
        # integration's 2024.1 minimum. Use it where available while retaining
        # compatibility with older supported installations, which populate the
        # coordinator entry from Home Assistant's setup context.
        if "config_entry" in inspect.signature(DataUpdateCoordinator.__init__).parameters:
            coordinator_options["config_entry"] = entry
        super().__init__(hass, _LOGGER, **coordinator_options)

        self.data: dict = {
            "suggestions": "No suggestions yet",
            "suggestion": None,
            "suggestion_history": [],
            "suggestion_count": 0,
            "description": None,
            "yaml_block": None,
            "last_update": None,
            "entities_processed": [],
            "provider": self._opt(CONF_PROVIDER, "unknown"),
            "model": self._current_model(),
            "warnings": [],
            "last_error": None,
            "response_metadata": {},
            "request_succeeded": None,
        }

        # A DataUpdateCoordinator is not an Entity, so entity lifecycle hooks
        # such as async_added_to_hass are never called on it. Registry helpers
        # are async-safe and must be initialized here for area exclusions and
        # prompt device/area context to work from the first request.
        self.device_registry: dr.DeviceRegistry = dr.async_get(hass)
        self.entity_registry: er.EntityRegistry = er.async_get(hass)
        self.area_registry: ar.AreaRegistry = ar.async_get(hass)
        self.floor_registry = fr.async_get(hass) if fr and hasattr(fr, "async_get") else None
        self.label_registry = lr.async_get(hass) if lr and hasattr(lr, "async_get") else None

    def _opt(self, key: str, default=None):
        """Return entry option, then setup data, then default."""

        return self.entry.options.get(key, self.entry.data.get(key, default))

    def _opt_list(self, key: str, default: list[str] | None = None) -> list[str]:
        """Return a normalized list option."""

        value = self._opt(key, default or [])
        return self._normalize_list(value)

    @staticmethod
    def _normalize_list(value: Any) -> list[str]:
        """Normalize strings, dicts, tuples, and lists into a string list."""

        if value is None:
            return []
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, dict):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item).strip()]
        return [str(value).strip()] if str(value).strip() else []

    def _budgets(self) -> tuple[int, int]:
        """Return input and output token budgets with legacy fallback."""

        out_budget = self._opt(
            CONF_MAX_OUTPUT_TOKENS, self._opt(CONF_MAX_TOKENS, DEFAULT_MAX_TOKENS)
        )
        in_budget = self._opt(
            CONF_MAX_INPUT_TOKENS, self._opt(CONF_MAX_TOKENS, DEFAULT_MAX_TOKENS)
        )
        return int(in_budget), int(out_budget)

    def _timeout(self) -> aiohttp.ClientTimeout:
        seconds = int(self._opt(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT))
        return aiohttp.ClientTimeout(total=max(10, seconds))

    def _current_model(self, provider: str | None = None) -> str:
        provider = provider or self._opt(CONF_PROVIDER, "OpenAI")
        model_key_map = {
            "OpenAI": CONF_OPENAI_MODEL,
            "Anthropic": CONF_ANTHROPIC_MODEL,
            "Google": CONF_GOOGLE_MODEL,
            "Groq": CONF_GROQ_MODEL,
            "LocalAI": CONF_LOCALAI_MODEL,
            "Ollama": CONF_OLLAMA_MODEL,
            "Custom OpenAI": CONF_CUSTOM_OPENAI_MODEL,
            "Mistral AI": CONF_MISTRAL_MODEL,
            "Perplexity AI": CONF_PERPLEXITY_MODEL,
            "OpenRouter": CONF_OPENROUTER_MODEL,
            "Requesty": CONF_REQUESTY_MODEL,
            "MiniMax": CONF_MINIMAX_MODEL,
            "Cheaper Inference": CONF_CHEAPERINFERENCE_MODEL,
            "Opper": CONF_OPPER_MODEL,
            "Runcrate": CONF_RUNCRATE_MODEL,
            "Atlas Cloud": CONF_ATLASCLOUD_MODEL,
            "WorldRouter": CONF_WORLDROUTER_MODEL,
            "Atlara": CONF_ATLARA_MODEL,
            "Hopscotch": CONF_HOPSCOTCH_MODEL,
            "Saetta AI": CONF_SAETTAAI_MODEL,
            "Rapid-MLX": CONF_RAPIDMLX_MODEL,
            "TrustedRouter": CONF_TRUSTEDROUTER_MODEL,
            "MartLLM": CONF_MARTLLM_MODEL,
            "OpenAI Azure": CONF_OPENAI_AZURE_DEPLOYMENT_ID,
            "Generic OpenAI": CONF_GENERIC_OPENAI_MODEL,
            "LiteLLM": CONF_LITELLM_MODEL,
        }
        model_key = model_key_map.get(provider)
        return self._opt(model_key, DEFAULT_MODELS.get(provider, "unknown")) if model_key else "unknown"

    async def async_generate_suggestions(
        self,
        *,
        custom_prompt: str | None = None,
        all_entities: bool = False,
        domains: Any = None,
        exclude_domains: Any = None,
        exclude_entities: Any = None,
        exclude_areas: Any = None,
        entity_limit: int = 200,
        automation_read_yaml: bool = False,
        automation_limit: int = 100,
        script_read_yaml: bool = False,
        script_limit: int = 100,
    ) -> None:
        """Run one suggestion generation with isolated request settings."""

        async with self._generation_lock:
            saved = {
                "SYSTEM_PROMPT": self.SYSTEM_PROMPT,
                "scan_all": self.scan_all,
                "selected_domains": self.selected_domains,
                "excluded_domains": self.excluded_domains,
                "excluded_entities": self.excluded_entities,
                "excluded_areas": self.excluded_areas,
                "entity_limit": self.entity_limit,
                "automation_read_file": self.automation_read_file,
                "automation_limit": self.automation_limit,
                "script_read_file": self.script_read_file,
                "script_limit": self.script_limit,
            }
            try:
                persistent_prompt = str(self._opt(CONF_CUSTOM_SYSTEM_PROMPT, "") or "").strip()
                prompt_parts = [_default_system_prompt(self.hass)]
                if persistent_prompt:
                    prompt_parts.append(f"Persistent user instructions:\n{persistent_prompt}")
                if custom_prompt:
                    prompt_parts.append(f"Request-specific instructions:\n{custom_prompt}")
                self.SYSTEM_PROMPT = "\n\n".join(prompt_parts)
                self.scan_all = all_entities
                self.selected_domains = self._normalize_list(domains)
                self.excluded_domains = self._normalize_list(exclude_domains) or self._opt_list(CONF_EXCLUDED_DOMAINS)
                self.excluded_entities = self._normalize_list(exclude_entities) or self._opt_list(CONF_EXCLUDED_ENTITIES)
                self.excluded_areas = self._normalize_list(exclude_areas) or self._opt_list(CONF_EXCLUDED_AREAS)
                self.entity_limit = int(entity_limit)
                self.automation_read_file = bool(automation_read_yaml)
                self.automation_limit = int(automation_limit)
                self.script_read_file = bool(script_read_yaml)
                self.script_limit = int(script_limit)
                # Request settings are temporary and protected by the
                # generation lock, so run the refresh immediately. A debounced
                # request could execute after these settings are restored.
                await self.async_refresh()
                if self.data.get("request_succeeded") is False:
                    raise ValueError(self.data.get("last_error") or "Suggestion generation failed")
            finally:
                self.SYSTEM_PROMPT = saved["SYSTEM_PROMPT"]
                self.scan_all = saved["scan_all"]
                self.selected_domains = saved["selected_domains"]
                self.excluded_domains = saved["excluded_domains"]
                self.excluded_entities = saved["excluded_entities"]
                self.excluded_areas = saved["excluded_areas"]
                self.entity_limit = saved["entity_limit"]
                self.automation_read_file = saved["automation_read_file"]
                self.automation_limit = saved["automation_limit"]
                self.script_read_file = saved["script_read_file"]
                self.script_limit = saved["script_limit"]

    async def _async_update_data(self) -> dict:
        try:
            now = datetime.now()
            provider = self._opt(CONF_PROVIDER, "OpenAI")
            model = self._current_model(provider)
            warnings = compatibility_warnings(provider, model)
            self.last_update = now
            self._last_error = None
            self._last_response_metadata = {}

            current = self._collect_entities()
            picked = current if self.scan_all else {k: v for k, v in current.items() if k not in self.previous_entities}
            if not picked:
                self._prune_processed_entities(current)
                history = await async_get_suggestion_store(self.hass).async_list()
                self.data.update(
                    {
                        "suggestion_history": history,
                        "suggestion_count": len(history),
                        "last_run_suggestions": [],
                        "last_run_entities_processed": [],
                        "provider": provider,
                        "model": model,
                        "warnings": warnings,
                        "last_update": now,
                        "last_error": None,
                        "response_metadata": {},
                    }
                )
                return self.data

            prompt_result = await self._build_prompt(picked)
            warnings.extend(prompt_result.warnings)
            _LOGGER.debug(
                "Sending a %s-character prompt (about %s tokens) with %s entities to %s (%s)",
                len(prompt_result.prompt),
                len(prompt_result.prompt) // 4,
                len(prompt_result.entity_ids),
                provider,
                model,
            )
            response = await self._dispatch(prompt_result.prompt)
            self._log_provider_response(provider, model, response)
            store = async_get_suggestion_store(self.hass)

            if response:
                parsed = parse_suggestion_response(
                    response,
                    provider=provider,
                    model=model,
                    created_at=now,
                    entities_processed=list(prompt_result.entity_ids),
                    inherited_warnings=warnings,
                    response_metadata=self._last_response_metadata,
                )
                self._validate_generated_suggestions(parsed)
                retention = int(self._opt(CONF_HISTORY_RETENTION, DEFAULT_HISTORY_RETENTION))
                history = await store.async_add_suggestions(parsed, retention=retention)
                latest = history[0] if history else parsed[0]

                persistent_notification.async_create(
                    self.hass,
                    message=format_suggestion_notification(latest),
                    title=f"AI Automation Suggestions ({provider})",
                    notification_id=f"ai_automation_suggestions_{now.timestamp()}",
                )

                self.data = {
                    "suggestions": response,
                    "suggestion": latest,
                    "suggestion_history": history,
                    "suggestion_count": len(history),
                    "last_run_suggestions": parsed,
                    "last_run_entities_processed": list(prompt_result.entity_ids),
                    "description": latest.get("description"),
                    "yaml_block": latest.get("yamlCode"),
                    "last_update": now,
                    "entities_processed": list(prompt_result.entity_ids),
                    "provider": provider,
                    "model": model,
                    "warnings": latest.get("warnings", warnings),
                    "last_error": None,
                    "response_metadata": self._last_response_metadata,
                    "request_succeeded": True,
                }
                self._mark_entities_processed(current, prompt_result.entity_ids)
            else:
                if not self._last_error:
                    self._last_error = "The provider returned no usable suggestion content."
                history = await store.async_list()
                self.data.update(
                    {
                        "suggestions": "No suggestions available",
                        "suggestion": None,
                        "suggestion_history": history,
                        "suggestion_count": len(history),
                        "description": None,
                        "yaml_block": None,
                        "last_update": now,
                        "entities_processed": [],
                        "provider": provider,
                        "model": model,
                        "warnings": warnings,
                        "last_error": self._last_error,
                        "response_metadata": self._last_response_metadata,
                        "request_succeeded": False,
                    }
                )

            return self.data

        except Exception as err:  # noqa: BLE001
            self._last_error = sanitize_provider_error(err)
            _LOGGER.error(
                "Coordinator error (%s): %s",
                type(err).__name__,
                self._last_error,
            )
            self.data.update(
                {
                    "last_error": self._last_error,
                    "last_update": self.last_update,
                    "request_succeeded": False,
                }
            )
            return self.data

    def _log_provider_response(self, provider: str, model: str, response: str | None) -> None:
        """Log the unparsed provider text when debug logging is enabled."""

        if not _LOGGER.isEnabledFor(logging.DEBUG):
            return
        text = redact_credentials(response or "")
        if len(text) > RAW_RESPONSE_LOG_LIMIT:
            text = f"{text[:RAW_RESPONSE_LOG_LIMIT]}\n... (truncated from {len(text)} characters)"
        _LOGGER.debug(
            "Raw %s response for model %s (metadata: %s):\n%s",
            provider,
            model,
            self._last_response_metadata,
            text or "<no text returned>",
        )

    def _raise_if_output_limit_reached(self, provider_label: str, detail: str = "") -> None:
        """Explain an empty answer caused by the output token limit."""

        if not response_was_truncated(self._last_response_metadata):
            return
        _, out_budget = self._budgets()
        raise ValueError(
            f"{provider_label} stopped at the Max Output Tokens limit ({out_budget}) before returning a final answer."
            f"{detail} Reasoning and thinking tokens count toward this limit on many models. "
            "Increase Max Output Tokens in the integration options and try again."
        )

    def _prune_processed_entities(self, current: dict[str, dict]) -> None:
        """Forget removed entities while retaining entities already processed."""

        self.previous_entities = {
            entity_id: current[entity_id]
            for entity_id in self.previous_entities
            if entity_id in current
        }

    def _mark_entities_processed(
        self,
        current: dict[str, dict],
        entity_ids: tuple[str, ...],
    ) -> None:
        """Mark only entity context actually sent in a successful request."""

        self._prune_processed_entities(current)
        self.previous_entities.update(
            {
                entity_id: current[entity_id]
                for entity_id in entity_ids
                if entity_id in current
            }
        )

    def _validate_generated_suggestions(self, suggestions: list[dict[str, Any]]) -> None:
        """Add warnings for references that Home Assistant cannot currently resolve."""

        for suggestion in suggestions:
            suggestion_warnings = list(suggestion.get("warnings") or [])
            for entity_id in suggestion.get("entities_used") or []:
                if self.hass.states.get(entity_id) is None:
                    suggestion_warnings.append(
                        f"Referenced entity '{entity_id}' does not currently exist in Home Assistant."
                    )
            for automation_id in suggestion.get("automation_ids_used") or []:
                if self.hass.states.get(automation_id) is None:
                    suggestion_warnings.append(
                        f"Referenced automation '{automation_id}' does not currently exist in Home Assistant."
                    )
            for script_id in suggestion.get("script_ids_used") or []:
                if self.hass.states.get(script_id) is None:
                    suggestion_warnings.append(
                        f"Referenced script '{script_id}' does not currently exist in Home Assistant."
                    )
            for service in suggestion.get("services_used") or []:
                domain, separator, service_name = service.partition(".")
                if not separator or not self.hass.services.has_service(domain, service_name):
                    suggestion_warnings.append(
                        f"Referenced service '{service}' is not currently registered in Home Assistant."
                    )
            suggestion["warnings"] = list(dict.fromkeys(suggestion_warnings))

    def _collect_entities(self) -> dict[str, dict]:
        current: dict[str, dict] = {}
        selected_domains = set(self.selected_domains)
        for entity_id in self.hass.states.async_entity_ids():
            domain = entity_id.split(".", 1)[0]
            if selected_domains and domain not in selected_domains:
                continue
            if self._is_entity_excluded(entity_id):
                continue
            state = self.hass.states.get(entity_id)
            if state:
                current[entity_id] = {
                    "state": state.state,
                    "attributes": state.attributes,
                    "last_changed": state.last_changed,
                    "last_updated": state.last_updated,
                    "friendly_name": state.attributes.get("friendly_name", entity_id),
                }
        return current

    def _is_entity_excluded(self, entity_id: str) -> bool:
        domain = entity_id.split(".", 1)[0]
        if domain in set(self.excluded_domains):
            return True
        if entity_id in set(self.excluded_entities):
            return True
        if not self.excluded_areas or not self.entity_registry:
            return False

        entity_entry = self.entity_registry.async_get(entity_id)
        device_entry = None
        if entity_entry and entity_entry.device_id and self.device_registry:
            device_entry = self.device_registry.async_get(entity_entry.device_id)
        area_id = entity_entry.area_id if entity_entry and entity_entry.area_id else None
        if not area_id and device_entry:
            area_id = device_entry.area_id
        area_names = {area_id.lower()} if area_id else set()
        if area_id and self.area_registry:
            area_entry = self.area_registry.async_get_area(area_id)
            if area_entry:
                area_names.add(area_entry.name.lower())
        excluded = {area.lower() for area in self.excluded_areas}
        return bool(area_names & excluded)

    async def _build_prompt(self, entities: dict[str, dict]) -> PromptBuildResult:
        """Build a prompt from complete context blocks within the configured budget."""

        max_attr = 500
        max_autom = self.automation_limit
        max_script = self.script_limit
        warnings: list[str] = []
        attribute_truncations = 0
        compact_entities = 0
        sample_size = min(len(entities), self.entity_limit)
        sampled_entities = random.sample(list(entities.items()), sample_size)
        entity_blocks: list[tuple[str, str, str]] = []

        if sample_size < len(entities):
            warnings.append(
                f"The entity limit selected {sample_size} of {len(entities)} eligible entities; "
                "the remaining new entities are deferred to a later run."
            )

        for entity_id, meta in sampled_entities:
            domain = entity_id.split(".", 1)[0]
            raw_attrs = meta["attributes"]
            if isinstance(raw_attrs, dict):
                safe_attrs = {
                    k: "[REDACTED]" if str(k).lower() in _SENSITIVE_ATTR_KEYS else v
                    for k, v in raw_attrs.items()
                }
            else:
                safe_attrs = raw_attrs
            attr_str = redact_credentials(str(safe_attrs))
            if len(attr_str) > max_attr:
                attr_str = f"{attr_str[:max_attr]}...(truncated)"
                attribute_truncations += 1

            entity_entry = self.entity_registry.async_get(entity_id) if self.entity_registry else None
            device_entry = (
                self.device_registry.async_get(entity_entry.device_id)
                if entity_entry and entity_entry.device_id and self.device_registry
                else None
            )
            area_id = entity_entry.area_id if entity_entry and entity_entry.area_id else None
            if not area_id and device_entry:
                area_id = device_entry.area_id
            area_name = "Unknown Area"
            floor_id: str | None = None
            floor_name: str | None = None
            if area_id and self.area_registry:
                area_entry = self.area_registry.async_get_area(area_id)
                if area_entry:
                    area_name = area_entry.name
                    floor_id = getattr(area_entry, "floor_id", None)
                    if floor_id and self.floor_registry and hasattr(
                        self.floor_registry, "async_get_floor"
                    ):
                        floor_entry = self.floor_registry.async_get_floor(floor_id)
                        floor_name = getattr(floor_entry, "name", None) or floor_id

            display_name = str(meta["friendly_name"])
            if display_name == entity_id:
                entity_label = (
                    (getattr(entity_entry, "name", None) or getattr(entity_entry, "original_name", None))
                    if entity_entry
                    else None
                )
                device_label = (
                    (getattr(device_entry, "name_by_user", None) or getattr(device_entry, "name", None))
                    if device_entry
                    else None
                )
                has_entity_name = getattr(entity_entry, "has_entity_name", None) if entity_entry else None
                if device_label and entity_label and has_entity_name is not False:
                    display_name = (
                        str(entity_label)
                        if str(entity_label).lower().startswith(str(device_label).lower())
                        else f"{device_label} {entity_label}"
                    )
                elif entity_label or device_label:
                    display_name = str(entity_label or device_label)

            raw_labels: set[str] = set()
            if entity_entry and getattr(entity_entry, "labels", None):
                raw_labels.update(str(item) for item in entity_entry.labels if item)
            if device_entry and getattr(device_entry, "labels", None):
                raw_labels.update(str(item) for item in device_entry.labels if item)
            label_entries: list[str] = []
            for label_id in sorted(raw_labels):
                if self.label_registry and hasattr(self.label_registry, "async_get_label"):
                    label_entry = self.label_registry.async_get_label(label_id)
                    resolved_label = str(getattr(label_entry, "name", None) or label_id)
                    label_entries.append(
                        f"{resolved_label} ({label_id})" if resolved_label != label_id else label_id
                    )
                else:
                    label_entries.append(label_id)

            area_line = (
                f"{area_name} (area_id: {area_id})"
                if area_id and area_name != "Unknown Area"
                else area_name
            )
            block = (
                f"Entity: {entity_id}\n"
                f"Friendly Name: {display_name}\n"
                f"Domain: {domain}\n"
                f"State: {meta['state']}\n"
                f"Attributes: {attr_str}\n"
                f"Area: {area_line}\n"
            )
            if floor_name:
                floor_line = (
                    f"{floor_name} (floor_id: {floor_id})"
                    if floor_id and floor_name != floor_id
                    else floor_name
                )
                block += f"Floor: {floor_line}\n"
            if label_entries:
                block += f"Labels: {', '.join(label_entries)}\n"
            if device_entry:
                block += (
                    "Device Info:\n"
                    f"  Manufacturer: {device_entry.manufacturer}\n"
                    f"  Model: {device_entry.model}\n"
                    f"  Device Name: {device_entry.name_by_user or device_entry.name}\n"
                    f"  Device ID: {device_entry.id}\n"
                )
            block += f"Last Changed: {meta['last_changed']}\nLast Updated: {meta['last_updated']}\n---\n"
            compact_block = (
                f"Entity: {entity_id}\n"
                f"Friendly Name: {display_name}\n"
                f"Domain: {domain}\n"
                f"State: {meta['state']}\n"
                f"Area: {area_line}\n"
                "---\n"
            )
            entity_blocks.append((entity_id, block, compact_block))

        language_instruction = suggestion_language_instruction(getattr(self.hass.config, "language", None))
        language_block = f"{language_instruction}\n\n" if language_instruction else ""
        prefix = (
            f"{self.SYSTEM_PROMPT}\n\n"
            f"{STRUCTURED_OUTPUT_INSTRUCTIONS}\n\n"
            f"{language_block}"
        )
        suffix = (
            "\n"
            "Analyze the entities and existing automations and scripts. Propose useful new automations/scripts or improvements "
            "that reference only the entity_ids shown above."
        )
        in_budget, _ = self._budgets()
        character_budget = max(1, in_budget) * 4
        remaining = character_budget - len(prefix) - len(suffix)
        if remaining <= 0:
            raise ValueError(
                "The max input token setting is too small for the required instructions. "
                "Increase max input tokens and try again."
            )

        prompt_parts = [prefix]
        entity_heading = "Entities in your Home Assistant (sampled):\n"
        if len(entity_heading) >= remaining:
            raise ValueError(
                "The max input token setting leaves no room for entity context. "
                "Increase max input tokens and try again."
            )
        prompt_parts.append(entity_heading)
        remaining -= len(entity_heading)
        included_entity_ids: list[str] = []
        for entity_id, full_block, compact_block in entity_blocks:
            if len(full_block) <= remaining:
                prompt_parts.append(full_block)
                remaining -= len(full_block)
                included_entity_ids.append(entity_id)
            elif len(compact_block) <= remaining:
                prompt_parts.append(compact_block)
                remaining -= len(compact_block)
                included_entity_ids.append(entity_id)
                compact_entities += 1
            else:
                # Preserve the randomized sample order. Skipping ahead would
                # bias low-budget prompts toward entities with shorter names.
                break

        if not included_entity_ids:
            raise ValueError(
                "The max input token setting leaves no room for even one entity. "
                "Increase max input tokens or shorten the custom prompt."
            )
        if len(included_entity_ids) < len(entity_blocks):
            warnings.append(
                f"The input budget included {len(included_entity_ids)} of {len(entity_blocks)} sampled entities; "
                "omitted entities remain pending for a later run."
            )
        if compact_entities:
            warnings.append(
                f"The input budget used compact context for {compact_entities} entities while retaining their names, "
                "states, and areas."
            )
        if attribute_truncations:
            warnings.append(
                f"Long attribute text was shortened for {attribute_truncations} entities to stay within the input budget."
            )

        def append_section(heading: str, blocks: list[str], empty_text: str) -> int:
            """Append as many complete section blocks as fit and return the count."""

            nonlocal remaining
            section_heading = f"\n{heading}:\n"
            if not blocks:
                empty_section = f"{section_heading}{empty_text}\n"
                if len(empty_section) <= remaining:
                    prompt_parts.append(empty_section)
                    remaining -= len(empty_section)
                return 0

            section_space = remaining - len(section_heading)
            if section_space <= 0:
                return 0
            included_blocks: list[str] = []
            for section_block in blocks:
                if len(section_block) <= section_space:
                    included_blocks.append(section_block)
                    section_space -= len(section_block)
            if included_blocks:
                prompt_parts.append(section_heading)
                prompt_parts.extend(included_blocks)
                used = len(section_heading) + sum(len(item) for item in included_blocks)
                remaining -= used
            return len(included_blocks)

        automation_sections = self._read_automations_default(max_autom, max_attr)
        included_automations = append_section(
            "Existing Automations Overview",
            automation_sections,
            "None found.",
        )
        if included_automations < len(automation_sections):
            warnings.append(
                f"The input budget included {included_automations} of {len(automation_sections)} automation summaries."
            )

        automation_codes = (
            await self._read_automations_file_method(max_autom)
            if self.automation_read_file
            else []
        )
        included_automation_codes = append_section(
            "Automations YAML Code (for analysis and improvement)",
            automation_codes,
            "No automations YAML code included.",
        )
        if included_automation_codes < len(automation_codes):
            warnings.append(
                f"The input budget included {included_automation_codes} of {len(automation_codes)} automation YAML blocks."
            )

        script_sections = self._read_scripts_default(max_script, max_attr)
        included_scripts = append_section("Scripts Overview", script_sections, "None found.")
        if included_scripts < len(script_sections):
            warnings.append(
                f"The input budget included {included_scripts} of {len(script_sections)} script summaries."
            )

        script_codes = (
            await self._read_scripts_file_method(max_script)
            if self.script_read_file
            else []
        )
        included_script_codes = append_section(
            "Scripts YAML Code (for analysis and improvement)",
            script_codes,
            "No scripts YAML code included.",
        )
        if included_script_codes < len(script_codes):
            warnings.append(
                f"The input budget included {included_script_codes} of {len(script_codes)} script YAML blocks."
            )

        prompt_parts.append(suffix)
        return PromptBuildResult(
            prompt="".join(prompt_parts),
            entity_ids=tuple(included_entity_ids),
            warnings=tuple(warnings),
        )

    def _read_automations_default(self, max_autom: int, max_attr: int) -> list[str]:
        autom_sections: list[str] = []
        for automation_id in self.hass.states.async_entity_ids("automation")[:max_autom]:
            state = self.hass.states.get(automation_id)
            if state:
                attr = str(state.attributes)
                if len(attr) > max_attr:
                    attr = f"{attr[:max_attr]}...(truncated)"
                autom_sections.append(
                    f"Entity: {automation_id}\n"
                    f"Friendly Name: {state.attributes.get('friendly_name', automation_id)}\n"
                    f"State: {state.state}\n"
                    f"Attributes: {attr}\n"
                    "---\n"
                )
        return autom_sections

    async def _read_automations_file_method(self, max_autom: int) -> list[str]:
        automations_file = Path(self.hass.config.path()) / "automations.yaml"
        autom_codes: list[str] = []
        try:
            async with await anyio.open_file(automations_file, "r", encoding="utf-8") as file:
                content = await file.read()
            automations = yaml.safe_load(content) or []
            if not isinstance(automations, list):
                _LOGGER.warning("automations.yaml did not parse as a list")
                return autom_codes
            for automation in automations[:max_autom]:
                if not isinstance(automation, dict):
                    continue
                autom_codes.append(
                    "Automation YAML:\n```yaml\n"
                    f"{yaml.safe_dump([automation], sort_keys=False, allow_unicode=True)}"
                    "```\n---\n"
                )
        except FileNotFoundError:
            _LOGGER.warning("automations.yaml file was not found")
        except yaml.YAMLError as err:
            _LOGGER.warning("Error parsing automations.yaml: %s", err)
        return autom_codes

    def _read_scripts_default(self, max_script: int, max_attr: int) -> list[str]:
        script_sections: list[str] = []
        for script_id in self.hass.states.async_entity_ids("script")[:max_script]:
            state = self.hass.states.get(script_id)
            if state:
                attr = str(state.attributes)
                if len(attr) > max_attr:
                    attr = f"{attr[:max_attr]}...(truncated)"
                script_sections.append(
                    f"Entity: {script_id}\n"
                    f"Friendly Name: {state.attributes.get('friendly_name', script_id)}\n"
                    f"State: {state.state}\n"
                    f"Attributes: {attr}\n"
                    "---\n"
                )
        return script_sections
        
    async def _read_scripts_file_method(self, max_script: int) -> list[str]:
        scripts_file = Path(self.hass.config.path()) / "scripts.yaml"
        script_codes: list[str] = []
        try:
            async with await anyio.open_file(scripts_file, "r", encoding="utf-8") as file:
                content = await file.read()
            scripts = yaml.safe_load(content) or {}
            if not isinstance(scripts, dict):
                _LOGGER.warning("scripts.yaml did not parse as a dict")
                return script_codes
            for script_id, script in list(scripts.items())[:max_script]:
                if not isinstance(script, dict):
                    continue
                script_codes.append(
                    "Script YAML:\n```yaml\n"
                    f"{yaml.safe_dump({script_id: script}, sort_keys=False, allow_unicode=True)}"
                    "```\n---\n"
                )
        except FileNotFoundError:
            _LOGGER.warning("scripts.yaml file was not found")
        except yaml.YAMLError as err:
            _LOGGER.warning("Error parsing scripts.yaml: %s", err)
        return script_codes

    async def _dispatch(self, prompt: str) -> str | None:
        provider = self._opt(CONF_PROVIDER, "OpenAI")
        dispatch = {
            "OpenAI": self._openai,
            "Anthropic": self._anthropic,
            "Google": self._google,
            "Groq": self._groq,
            "LocalAI": self._localai,
            "Ollama": self._ollama,
            "Custom OpenAI": self._custom_openai,
            "Mistral AI": self._mistral,
            "Perplexity AI": self._perplexity,
            "OpenRouter": self._openrouter,
            "Requesty": self._requesty,
            "MiniMax": self._minimax,
            "Cheaper Inference": self._cheaperinference,
            "Opper": self._opper,
            "Runcrate": self._runcrate,
            "Atlas Cloud": self._atlascloud,
            "WorldRouter": self._worldrouter,
            "Atlara": self._atlara,
            "Hopscotch": self._hopscotch,
            "Saetta AI": self._saettaai,
            "Rapid-MLX": self._rapidmlx,
            "TrustedRouter": self._trustedrouter,
            "MartLLM": self._martllm,
            "OpenAI Azure": self._openai_azure,
            "Generic OpenAI": self._generic_openai,
            "LiteLLM": self._litellm,
        }
        handler = dispatch.get(provider)
        if handler is None:
            self._last_error = f"Unknown provider '{provider}'"
            _LOGGER.error(self._last_error)
            return None
        try:
            return await handler(prompt)
        except Exception as err:  # noqa: BLE001
            self._last_error = sanitize_provider_error(err)
            _LOGGER.error(
                "Dispatch error for %s (%s): %s",
                provider,
                type(err).__name__,
                self._last_error,
            )
            return None

    def _trim_prompt(self, prompt: str) -> str:
        """Return a prompt assembled from complete blocks.

        Prompt budgeting happens in ``_build_prompt``. This compatibility
        helper intentionally never slices arbitrary text or YAML midway.
        """

        in_budget, _ = self._budgets()
        if len(prompt) // 4 > in_budget:
            _LOGGER.warning(
                "Prompt estimate exceeds the configured input budget (%s estimated tokens > %s); "
                "sending complete context blocks rather than corrupting the prompt",
                len(prompt) // 4,
                in_budget,
            )
        return prompt

    async def _post_json(
        self,
        endpoint: str,
        *,
        headers: dict[str, str] | None = None,
        body: dict[str, Any],
        provider_label: str,
    ) -> dict[str, Any] | None:
        async with self.session.post(
            endpoint,
            headers=headers,
            json=body,
            timeout=self._timeout(),
        ) as response:
            response_text = await response.text()
            if not 200 <= response.status < 300:
                safe_response = sanitize_provider_error(response_text)
                self._last_error = f"{provider_label} error {response.status}: {safe_response}"
                _LOGGER.error("%s", self._last_error)
                return None
            try:
                return await response.json(content_type=None)
            except Exception as err:  # noqa: BLE001
                safe_error = sanitize_provider_error(err, 300)
                safe_response = sanitize_provider_error(response_text, 500)
                self._last_error = (
                    f"{provider_label} returned a non-JSON response: {safe_error}: {safe_response}"
                )
                _LOGGER.error("%s", self._last_error)
                return None

    def _openai_compatible_body(
        self,
        *,
        provider: str,
        model: str,
        prompt: str,
        temperature: float,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        _, out_budget = self._budgets()
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            chat_token_parameter(provider, model): out_budget,
        }
        if should_send_temperature(provider, model):
            body["temperature"] = temperature
        if supports_json_schema(provider, model):
            body["response_format"] = json_schema_response_format()
        if extra:
            body.update(extra)
        return body

    def _extract_chat_content(self, response: dict[str, Any], provider_label: str) -> str | None:
        choices = response.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError(f"{provider_label} response is missing a choices array")
        choice = choices[0]
        self._last_response_metadata = {
            "finish_reason": choice.get("finish_reason"),
            "native_finish_reason": choice.get("native_finish_reason"),
            "usage": response.get("usage"),
        }
        message = choice.get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content:
            return content
        if isinstance(content, list):
            joined = "".join(part.get("text", "") for part in content if isinstance(part, dict))
            if joined:
                return joined
        # With no final answer at the output limit, any reasoning text is
        # unfinished thinking rather than a usable suggestion.
        self._raise_if_output_limit_reached(provider_label)
        # Reasoning models (Qwen3, DeepSeek R1, and similar OpenAI-compatible
        # deployments) emit their answer in ``reasoning_content`` when
        # ``content`` is empty. Fall back to it so those models aren't silently
        # dropped (issue #127).
        reasoning = message.get("reasoning_content") or message.get("reasoning")
        if isinstance(reasoning, str) and reasoning:
            _LOGGER.debug(
                "%s returned empty content; using reasoning_content fallback",
                provider_label,
            )
            return reasoning
        if content is None:
            raise ValueError(f"{provider_label} response message is missing content")
        raise ValueError(f"{provider_label} response message has empty content")

    async def _openai(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_OPENAI_API_KEY)
        if not api_key:
            raise ValueError("OpenAI API key not configured")
        model = self._current_model("OpenAI")
        prompt = self._trim_prompt(prompt)
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if model_uses_responses_api("OpenAI", model):
            return await self._openai_responses(prompt, model, headers)
        body = self._openai_compatible_body(
            provider="OpenAI",
            model=model,
            prompt=prompt,
            temperature=float(self._opt(CONF_OPENAI_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(ENDPOINT_OPENAI, headers=headers, body=body, provider_label="OpenAI")
        return self._extract_chat_content(response, "OpenAI") if response else None

    async def _openai_responses(self, prompt: str, model: str, headers: dict[str, str]) -> str | None:
        _, out_budget = self._budgets()
        body: dict[str, Any] = {
            "model": model,
            "input": [{"role": "user", "content": prompt}],
            "max_output_tokens": out_budget,
            "reasoning": {
                "effort": self._opt(CONF_OPENAI_REASONING_EFFORT, DEFAULT_OPENAI_REASONING_EFFORT)
            },
            "text": {"format": {"type": "json_schema", **json_schema_response_format()["json_schema"]}},
        }
        response = await self._post_json(
            "https://api.openai.com/v1/responses",
            headers=headers,
            body=body,
            provider_label="OpenAI Responses",
        )
        if not response:
            return None
        self._last_response_metadata = {
            "status": response.get("status"),
            "incomplete_details": response.get("incomplete_details"),
            "usage": response.get("usage"),
        }
        output_text = response.get("output_text")
        if isinstance(output_text, str) and output_text:
            return output_text
        output = response.get("output") or []
        text_parts: list[str] = []
        for item in output:
            for content in item.get("content", []) if isinstance(item, dict) else []:
                if isinstance(content, dict) and content.get("type") in {"output_text", "text"}:
                    text_parts.append(str(content.get("text", "")))
        if any(text_parts):
            return "".join(text_parts)
        self._raise_if_output_limit_reached("OpenAI Responses")
        return None

    async def _openai_azure(self, prompt: str) -> str | None:
        endpoint_base = self._opt(CONF_OPENAI_AZURE_ENDPOINT)
        api_key = self._opt(CONF_OPENAI_AZURE_API_KEY)
        deployment_id = self._opt(CONF_OPENAI_AZURE_DEPLOYMENT_ID)
        api_version = self._opt(CONF_OPENAI_AZURE_API_VERSION, "2025-01-01-preview")
        if not endpoint_base or not deployment_id or not api_key:
            raise ValueError("Azure OpenAI endpoint, deployment, or API key not configured")
        endpoint_base = str(endpoint_base).rstrip("/")
        if not re.match(r"^https?://", endpoint_base):
            endpoint_base = f"https://{endpoint_base}"
        endpoint = f"{endpoint_base}/openai/deployments/{deployment_id}/chat/completions?api-version={api_version}"
        _, out_budget = self._budgets()
        model = self._current_model("OpenAI Azure")
        body: dict[str, Any] = {
            "messages": [{"role": "user", "content": self._trim_prompt(prompt)}],
            chat_token_parameter("OpenAI Azure", model): out_budget,
        }
        if should_send_temperature("OpenAI Azure", model):
            body["temperature"] = float(self._opt(CONF_OPENAI_AZURE_TEMPERATURE, DEFAULT_TEMPERATURE))
        response = await self._post_json(
            endpoint,
            headers={"api-key": api_key, "Content-Type": "application/json"},
            body=body,
            provider_label="Azure OpenAI",
        )
        return self._extract_chat_content(response, "Azure OpenAI") if response else None

    async def _generic_openai(self, prompt: str) -> str | None:
        endpoint = str(self._opt(CONF_GENERIC_OPENAI_ENDPOINT) or "").rstrip("/")
        if not endpoint or not re.match(r"^https?://", endpoint):
            raise ValueError("Generic OpenAI endpoint must be a full http(s) URL")
        api_key = self._opt(CONF_GENERIC_OPENAI_API_KEY)
        model = self._current_model("Generic OpenAI")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        body = self._openai_compatible_body(
            provider="Generic OpenAI",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_GENERIC_OPENAI_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(endpoint, headers=headers, body=body, provider_label="Generic OpenAI")
        return self._extract_chat_content(response, "Generic OpenAI") if response else None

    async def _anthropic(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_ANTHROPIC_API_KEY)
        if not api_key:
            raise ValueError("Anthropic API key not configured")
        _, out_budget = self._budgets()
        model = self._current_model("Anthropic")
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": [{"type": "text", "text": self._trim_prompt(prompt)}]}],
            "max_tokens": out_budget,
        }
        response = await self._post_json(
            ENDPOINT_ANTHROPIC,
            headers={"x-api-key": api_key, "Content-Type": "application/json", "anthropic-version": VERSION_ANTHROPIC},
            body=body,
            provider_label="Anthropic",
        )
        if not response:
            return None
        self._last_response_metadata = {
            "stop_reason": response.get("stop_reason"),
            "usage": response.get("usage"),
        }
        content = response.get("content") or []
        text_parts = [part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text"]
        if any(text_parts):
            return "".join(text_parts)
        self._raise_if_output_limit_reached("Anthropic")
        raise ValueError("Anthropic response is missing text content")

    async def _google(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_GOOGLE_API_KEY)
        if not api_key:
            raise ValueError("Google API key not configured")
        _, out_budget = self._budgets()
        model = self._current_model("Google")
        generation_config: dict[str, Any] = {
            "temperature": float(self._opt(CONF_GOOGLE_TEMPERATURE, DEFAULT_TEMPERATURE)),
            "maxOutputTokens": out_budget,
        }
        if supports_json_schema("Google", model):
            generation_config["responseMimeType"] = "application/json"
            generation_config["responseSchema"] = google_json_schema_response_format()["json_schema"]["schema"]
        body = {"contents": [{"parts": [{"text": self._trim_prompt(prompt)}]}], "generationConfig": generation_config}
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        response = await self._post_json(endpoint, body=body, provider_label="Google")
        if not response:
            return None
        candidates = response.get("candidates") or []
        if not candidates:
            prompt_feedback = response.get("promptFeedback")
            block_reason = prompt_feedback.get("blockReason") if isinstance(prompt_feedback, dict) else None
            if block_reason:
                raise ValueError(f"Google blocked the request (blockReason: {block_reason})")
            raise ValueError("Google response is missing candidates")
        candidate = candidates[0] if isinstance(candidates[0], dict) else {}
        finish_reason = candidate.get("finishReason")
        usage = response.get("usageMetadata")
        self._last_response_metadata = {
            "finish_reason": finish_reason,
            "usage": usage,
        }
        content = candidate.get("content")
        parts = content.get("parts") if isinstance(content, dict) else None
        # Thought summaries are reasoning, not part of the requested answer.
        text = "".join(
            str(part.get("text", ""))
            for part in parts or []
            if isinstance(part, dict) and not part.get("thought")
        )
        if text:
            return text
        thoughts = usage.get("thoughtsTokenCount") if isinstance(usage, dict) else None
        self._raise_if_output_limit_reached(
            "Google",
            f" Gemini used {thoughts} thinking tokens." if thoughts else "",
        )
        if finish_reason and str(finish_reason).upper() != "STOP":
            raise ValueError(f"Google returned no text (finishReason: {finish_reason})")
        return None

    async def _groq(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_GROQ_API_KEY)
        if not api_key:
            raise ValueError("Groq API key not configured")
        model = self._current_model("Groq")
        body = self._openai_compatible_body(
            provider="Groq",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_GROQ_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_GROQ,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Groq",
        )
        return self._extract_chat_content(response, "Groq") if response else None

    async def _localai(self, prompt: str) -> str | None:
        ip = self._opt(CONF_LOCALAI_IP_ADDRESS)
        port = self._opt(CONF_LOCALAI_PORT)
        if not ip or not port:
            raise ValueError("LocalAI not fully configured")
        proto = "https" if self._opt(CONF_LOCALAI_HTTPS, False) else "http"
        endpoint = ENDPOINT_LOCALAI.format(protocol=proto, ip_address=ip, port=port)
        model = self._current_model("LocalAI")
        body = self._openai_compatible_body(
            provider="LocalAI",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_LOCALAI_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(endpoint, body=body, provider_label="LocalAI")
        return self._extract_chat_content(response, "LocalAI") if response else None

    async def _ollama(self, prompt: str) -> str | None:
        ip = self._opt(CONF_OLLAMA_IP_ADDRESS)
        port = self._opt(CONF_OLLAMA_PORT)
        base = ollama_base_url(
            base_url=self._opt(CONF_OLLAMA_BASE_URL),
            ip_address=ip,
            port=port,
            https=self._opt(CONF_OLLAMA_HTTPS, False),
        )
        if not base:
            raise ValueError("Ollama host/port or base URL is not configured")
        messages = []
        if self._opt(CONF_OLLAMA_DISABLE_THINK, False):
            messages.append({"role": "system", "content": "/no_think"})
        messages.append({"role": "user", "content": self._trim_prompt(prompt)})
        _, out_budget = self._budgets()
        body = {
            "model": self._current_model("Ollama"),
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": float(self._opt(CONF_OLLAMA_TEMPERATURE, DEFAULT_TEMPERATURE)),
                "num_predict": out_budget,
            },
        }
        if self._opt(CONF_OLLAMA_DISABLE_THINK, False):
            body["think"] = False
        response = None
        headers = bearer_auth_headers(self._opt(CONF_OLLAMA_API_KEY))
        for endpoint in ollama_api_candidates(base, "api/chat"):
            response = await self._post_json(endpoint, headers=headers, body=body, provider_label="Ollama")
            if response:
                break
        if not response:
            return None
        self._last_response_metadata = {"done_reason": response.get("done_reason"), "usage": response.get("eval_count")}
        message = response.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not content:
            self._raise_if_output_limit_reached("Ollama")
        return content

    async def _custom_openai(self, prompt: str) -> str | None:
        endpoint = str(self._opt(CONF_CUSTOM_OPENAI_ENDPOINT) or "").rstrip("/")
        if not endpoint:
            raise ValueError("Custom OpenAI endpoint not configured")
        completions_endpoint = openai_chat_endpoint(endpoint)
        headers = {"Content-Type": "application/json"}
        api_key = self._opt(CONF_CUSTOM_OPENAI_API_KEY)
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        model = self._current_model("Custom OpenAI")
        body = self._openai_compatible_body(
            provider="Custom OpenAI",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_CUSTOM_OPENAI_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(completions_endpoint, headers=headers, body=body, provider_label="Custom OpenAI")
        return self._extract_chat_content(response, "Custom OpenAI") if response else None

    async def _mistral(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_MISTRAL_API_KEY)
        if not api_key:
            raise ValueError("Mistral API key not configured")
        model = self._current_model("Mistral AI")
        body = self._openai_compatible_body(
            provider="Mistral AI",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_MISTRAL_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_MISTRAL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Mistral",
        )
        return self._extract_chat_content(response, "Mistral") if response else None

    async def _perplexity(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_PERPLEXITY_API_KEY)
        if not api_key:
            raise ValueError("Perplexity API key not configured")
        model = self._current_model("Perplexity AI")
        body = self._openai_compatible_body(
            provider="Perplexity AI",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_PERPLEXITY_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_PERPLEXITY,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"},
            body=body,
            provider_label="Perplexity",
        )
        return self._extract_chat_content(response, "Perplexity") if response else None

    async def _openrouter(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_OPENROUTER_API_KEY)
        if not api_key:
            raise ValueError("OpenRouter API key not configured")
        model = self._current_model("OpenRouter")
        extra: dict[str, Any] = {}
        reasoning_max_tokens = int(self._opt(CONF_OPENROUTER_REASONING_MAX_TOKENS, 0))
        if reasoning_max_tokens > 0:
            extra["reasoning"] = {"max_tokens": reasoning_max_tokens}
        body = self._openai_compatible_body(
            provider="OpenRouter",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_OPENROUTER_TEMPERATURE, DEFAULT_TEMPERATURE)),
            extra=extra,
        )
        response = await self._post_json(
            ENDPOINT_OPENROUTER,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="OpenRouter",
        )
        return self._extract_chat_content(response, "OpenRouter") if response else None

    async def _requesty(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_REQUESTY_API_KEY)
        if not api_key:
            raise ValueError("Requesty API key not configured")
        model = self._current_model("Requesty")
        extra: dict[str, Any] = {}
        reasoning_max_tokens = int(self._opt(CONF_REQUESTY_REASONING_MAX_TOKENS, 0))
        if reasoning_max_tokens > 0:
            extra["reasoning"] = {"max_tokens": reasoning_max_tokens}
        body = self._openai_compatible_body(
            provider="Requesty",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_REQUESTY_TEMPERATURE, DEFAULT_TEMPERATURE)),
            extra=extra,
        )
        response = await self._post_json(
            ENDPOINT_REQUESTY,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Requesty",
        )
        return self._extract_chat_content(response, "Requesty") if response else None

    async def _cheaperinference(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_CHEAPERINFERENCE_API_KEY)
        if not api_key:
            raise ValueError("Cheaper Inference API key not configured")
        model = self._current_model("Cheaper Inference")
        extra: dict[str, Any] = {}
        reasoning_max_tokens = int(self._opt(CONF_CHEAPERINFERENCE_REASONING_MAX_TOKENS, 0))
        if reasoning_max_tokens > 0:
            extra["reasoning"] = {"max_tokens": reasoning_max_tokens}
        body = self._openai_compatible_body(
            provider="Cheaper Inference",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_CHEAPERINFERENCE_TEMPERATURE, DEFAULT_TEMPERATURE)),
            extra=extra,
        )
        response = await self._post_json(
            ENDPOINT_CHEAPERINFERENCE,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Cheaper Inference",
        )
        return self._extract_chat_content(response, "Cheaper Inference") if response else None

    async def _opper(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_OPPER_API_KEY)
        if not api_key:
            raise ValueError("Opper API key not configured")
        model = self._current_model("Opper")
        body = self._openai_compatible_body(
            provider="Opper",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_OPPER_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_OPPER,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Opper",
        )
        return self._extract_chat_content(response, "Opper") if response else None

    async def _runcrate(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_RUNCRATE_API_KEY)
        if not api_key:
            raise ValueError("Runcrate API key not configured")
        model = self._current_model("Runcrate")
        body = self._openai_compatible_body(
            provider="Runcrate",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_RUNCRATE_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_RUNCRATE,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Runcrate",
        )
        return self._extract_chat_content(response, "Runcrate") if response else None

    async def _atlascloud(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_ATLASCLOUD_API_KEY)
        if not api_key:
            raise ValueError("Atlas Cloud API key not configured")
        model = self._current_model("Atlas Cloud")
        body = self._openai_compatible_body(
            provider="Atlas Cloud",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_ATLASCLOUD_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_ATLASCLOUD,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Atlas Cloud",
        )
        return self._extract_chat_content(response, "Atlas Cloud") if response else None

    async def _worldrouter(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_WORLDROUTER_API_KEY)
        if not api_key:
            raise ValueError("WorldRouter API key not configured")
        model = self._current_model("WorldRouter")
        body = self._openai_compatible_body(
            provider="WorldRouter",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_WORLDROUTER_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_WORLDROUTER,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="WorldRouter",
        )
        return self._extract_chat_content(response, "WorldRouter") if response else None

    async def _atlara(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_ATLARA_API_KEY)
        if not api_key:
            raise ValueError("Atlara API key not configured")
        model = self._current_model("Atlara")
        body = self._openai_compatible_body(
            provider="Atlara",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_ATLARA_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_ATLARA,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Atlara",
        )
        return self._extract_chat_content(response, "Atlara") if response else None

    async def _hopscotch(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_HOPSCOTCH_API_KEY)
        if not api_key:
            raise ValueError("Hopscotch API key not configured")
        model = self._current_model("Hopscotch")
        body = self._openai_compatible_body(
            provider="Hopscotch",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_HOPSCOTCH_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_HOPSCOTCH,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Hopscotch",
        )
        return self._extract_chat_content(response, "Hopscotch") if response else None

    async def _saettaai(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_SAETTAAI_API_KEY)
        if not api_key:
            raise ValueError("Saetta AI API key not configured")
        model = self._current_model("Saetta AI")
        body = self._openai_compatible_body(
            provider="Saetta AI",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_SAETTAAI_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_SAETTAAI,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="Saetta AI",
        )
        return self._extract_chat_content(response, "Saetta AI") if response else None

    async def _rapidmlx(self, prompt: str) -> str | None:
        endpoint = openai_chat_endpoint(self._opt(CONF_RAPIDMLX_BASE_URL, DEFAULT_RAPIDMLX_BASE_URL))
        if not endpoint:
            raise ValueError("Rapid-MLX base URL not configured")
        model = self._current_model("Rapid-MLX")
        body = self._openai_compatible_body(
            provider="Rapid-MLX",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_RAPIDMLX_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(endpoint, body=body, provider_label="Rapid-MLX")
        return self._extract_chat_content(response, "Rapid-MLX") if response else None

    async def _trustedrouter(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_TRUSTEDROUTER_API_KEY)
        if not api_key:
            raise ValueError("TrustedRouter API key not configured")
        model = self._current_model("TrustedRouter")
        body = self._openai_compatible_body(
            provider="TrustedRouter",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_TRUSTEDROUTER_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_TRUSTEDROUTER,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "X-Title": "AI Automation Suggester",
            },
            body=body,
            provider_label="TrustedRouter",
        )
        return self._extract_chat_content(response, "TrustedRouter") if response else None

    async def _martllm(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_MARTLLM_API_KEY)
        if not api_key:
            raise ValueError("MartLLM API key not configured")
        model = self._current_model("MartLLM")
        body = self._openai_compatible_body(
            provider="MartLLM",
            model=model,
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_MARTLLM_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        response = await self._post_json(
            ENDPOINT_MARTLLM,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body,
            provider_label="MartLLM",
        )
        return self._extract_chat_content(response, "MartLLM") if response else None

    async def _minimax(self, prompt: str) -> str | None:
        api_key = self._opt(CONF_MINIMAX_API_KEY)
        if not api_key:
            raise ValueError("MiniMax API key not configured")
        body = self._openai_compatible_body(
            provider="MiniMax", model=self._current_model("MiniMax"),
            prompt=self._trim_prompt(prompt),
            temperature=float(self._opt(CONF_MINIMAX_TEMPERATURE, DEFAULT_TEMPERATURE)),
        )
        base_url = self._opt(CONF_MINIMAX_BASE_URL, MINIMAX_BASE_URLS[0]).rstrip("/")
        response = await self._post_json(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            body=body, provider_label="MiniMax",
        )
        return self._extract_chat_content(response, "MiniMax") if response else None

    async def _litellm(self, prompt: str) -> str | None:
        import litellm

        model = self._current_model("LiteLLM")
        _, out_budget = self._budgets()
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": self._trim_prompt(prompt)}],
            "max_tokens": out_budget,
        }
        if should_send_temperature("LiteLLM", model):
            kwargs["temperature"] = float(self._opt(CONF_LITELLM_TEMPERATURE, DEFAULT_TEMPERATURE))
        api_key = self._opt(CONF_LITELLM_API_KEY)
        if api_key:
            kwargs["api_key"] = api_key
        api_base = self._opt(CONF_LITELLM_API_BASE)
        if api_base:
            kwargs["api_base"] = api_base

        timeout_seconds = int(self._opt(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT))
        kwargs["timeout"] = max(10, timeout_seconds)

        response = await litellm.acompletion(**kwargs)
        self._last_response_metadata = {
            "finish_reason": response.choices[0].finish_reason,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        }
        content = response.choices[0].message.content
        if not content:
            self._raise_if_output_limit_reached("LiteLLM")
        if content is None:
            raise ValueError("LiteLLM response missing content")
        return content
