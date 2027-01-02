# custom_components/ai_automation_suggester/config_flow.py
"""Config flow for AI Automation Suggester."""
from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig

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
    CONF_GENERIC_OPENAI_ENABLE_VALIDATION,
    CONF_GENERIC_OPENAI_ENDPOINT,
    CONF_GENERIC_OPENAI_MODEL,
    CONF_GENERIC_OPENAI_TEMPERATURE,
    CONF_GENERIC_OPENAI_VALIDATION_ENDPOINT,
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
    CONFIG_VERSION,
    DEFAULT_HISTORY_RETENTION,
    DEFAULT_MAX_INPUT_TOKENS,
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_MODELS,
    DEFAULT_OPENAI_REASONING_EFFORT,
    DEFAULT_RAPIDMLX_BASE_URL,
    DEFAULT_REQUEST_TIMEOUT,
    DEFAULT_TEMPERATURE,
    DOMAIN,
    ENDPOINT_PERPLEXITY,
    MINIMAX_BASE_URLS,
    VERSION_ANTHROPIC,
)
from .endpoint_utils import (
    bearer_auth_headers,
    ensure_http_url,
    ollama_api_candidates,
    ollama_base_url,
    openai_model_endpoint_candidates,
)
from .error_utils import sanitize_provider_error

_LOGGER = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# Lightweight provider validators (unchanged)
# ─────────────────────────────────────────────────────────────
class ProviderValidator:
    """Ping each provider with a dummy request to validate credentials."""

    def __init__(self, hass, request_timeout: int | None = None):
        self.session = async_get_clientsession(hass)
        self.timeout = aiohttp.ClientTimeout(total=max(10, int(request_timeout or DEFAULT_REQUEST_TIMEOUT)))

    @staticmethod
    async def _response_error(response: aiohttp.ClientResponse, label: str | None = None) -> str | None:
        """Return a safe validation error for a non-success response."""

        if 200 <= response.status < 300:
            return None
        detail = sanitize_provider_error(await response.text(), 750)
        prefix = f"{label}: " if label else ""
        return f"{prefix}{response.status} {detail}".strip()

    async def validate_hopscotch(self, api_key: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                "https://api.hopscotchlabs.ai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_saettaai(self, api_key: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                "https://saettaai.com/api/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_rapidmlx(self, base_url: str) -> str | None:
        candidates = openai_model_endpoint_candidates(base_url)
        if not candidates:
            return "Rapid-MLX base URL is required"
        try:
            async with self.session.get(candidates[0], timeout=self.timeout) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_trustedrouter(self, api_key: str) -> str | None:
        hdr = {"content-type": "application/json", "X-Title": "AI Automation Suggester"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            # /v1/models is public and accepts any key; /v1/key returns 401 for an invalid one.
            async with self.session.get(
                "https://api.trustedrouter.com/v1/key", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_martllm(self, api_key: str, model: str) -> str | None:
        # /v1/models is public, so the key is checked against /v1/balance (401 for a bad key).
        hdr = {"Authorization": f"Bearer {api_key}", "content-type": "application/json"}
        try:
            async with self.session.get(
                "https://api.martllm.com/v1/balance", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_openai(self, api_key: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                "https://api.openai.com/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:  # noqa: BLE001
            return sanitize_provider_error(err)

    async def validate_anthropic(self, api_key: str, model: str) -> str | None:
        hdr = {
            "x-api-key": api_key,
            "anthropic-version": VERSION_ANTHROPIC,
            "content-type": "application/json",
        }
        try:
            async with self.session.get(
                "https://api.anthropic.com/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_google(self, api_key: str, model: str) -> str | None:
        try:
            async with self.session.get(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}?key={api_key}",
                timeout=self.timeout,
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_groq(self, api_key: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                "https://api.groq.com/openai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_localai(self, ip: str, port: int, https: bool) -> str | None:
        proto = "https" if https else "http"
        try:
            async with self.session.get(
                f"{proto}://{ip}:{port}/v1/models", timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_ollama(
        self,
        ip: str | None,
        port: int | None,
        https: bool,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> str | None:
        base = ollama_base_url(base_url=base_url, ip_address=ip, port=port, https=https)
        if not base:
            return "Ollama host/port or base URL is required"
        last_error = None
        headers = bearer_auth_headers(api_key)
        try:
            for endpoint in ollama_api_candidates(base, "api/tags"):
                async with self.session.get(endpoint, headers=headers, timeout=self.timeout) as response:
                    if (error := await self._response_error(response, endpoint)) is None:
                        return None
                    last_error = error
            return last_error
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_custom_openai(self, endpoint: str, api_key: str | None) -> str | None:
        hdr = {"Content-Type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        last_error = None
        try:
            for model_endpoint in openai_model_endpoint_candidates(endpoint):
                async with self.session.get(model_endpoint, headers=hdr, timeout=self.timeout) as response:
                    if (error := await self._response_error(response, model_endpoint)) is None:
                        return None
                    last_error = error
            return last_error or "No valid model endpoint could be built"
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_perplexity(self, api_key: str, model: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        # Perplexity 'sonar' models require max_tokens >= 16; a smaller value is
        # rejected with a 400 during validation (issue #171).
        payload = {"model": model, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 16}
        try:
            async with self.session.post(
                ENDPOINT_PERPLEXITY, headers=hdr, json=payload, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_openrouter(self, api_key: str, model: str) -> str | None:
        hdr = {"content-type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                "https://openrouter.ai/api/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_requesty(self, api_key: str, model: str) -> str | None:
        hdr = {"content-type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                "https://router.requesty.ai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_cheaperinference(self, api_key: str, model: str) -> str | None:
        hdr = {"content-type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                "https://api.cheaperinference.com/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_opper(self, api_key: str, model: str) -> str | None:
        hdr = {"content-type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                "https://api.opper.ai/v3/compat/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_runcrate(self, api_key: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                "https://api.runcrate.ai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_atlara(self, api_key: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                "https://api.atlara.ai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_atlascloud(self, api_key: str, model: str) -> str | None:
        hdr = {"content-type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                "https://api.atlascloud.ai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_worldrouter(self, api_key: str, model: str) -> str | None:
        hdr = {"content-type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                "https://inference-api.worldrouter.ai/v1/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_minimax(self, api_key: str, base_url: str) -> str | None:
        hdr = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with self.session.get(
                f"{base_url.rstrip('/')}/models", headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)

    async def validate_generic_openai(self, endpoint: str, api_key: str) -> str | None:
        hdr = {"Content-Type": "application/json"}
        if api_key:
            hdr["Authorization"] = f"Bearer {api_key}"
        try:
            async with self.session.get(
                ensure_http_url(endpoint), headers=hdr, timeout=self.timeout
            ) as response:
                return await self._response_error(response)
        except Exception as err:
            return sanitize_provider_error(err)


# ─────────────────────────────────────────────────────────────
# Config‑flow main class
# ─────────────────────────────────────────────────────────────
class AIAutomationConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle integration setup via the UI."""

    VERSION = CONFIG_VERSION

    def __init__(self) -> None:
        self.provider: str | None = None
        self.data: dict[str, Any] = {}
        self.validator: ProviderValidator | None = None

    # ───────── Initial provider choice ─────────
    async def async_step_atlara(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_atlara(ui[CONF_ATLARA_API_KEY])

        schema = {
            vol.Required(CONF_ATLARA_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_ATLARA_MODEL, default=DEFAULT_MODELS["Atlara"]
            ): str,
            vol.Optional(
                CONF_ATLARA_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "atlara",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Atlara)",
            {},
            {},
            user_input,
        )

    async def async_step_hopscotch(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_hopscotch(ui[CONF_HOPSCOTCH_API_KEY])

        schema = {
            vol.Required(CONF_HOPSCOTCH_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_HOPSCOTCH_MODEL, default=DEFAULT_MODELS["Hopscotch"]): str,
            vol.Optional(CONF_HOPSCOTCH_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "hopscotch",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Hopscotch)",
            {},
            {},
            user_input,
        )

    async def async_step_saettaai(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_saettaai(ui[CONF_SAETTAAI_API_KEY])

        schema = {
            vol.Required(CONF_SAETTAAI_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_SAETTAAI_MODEL, default=DEFAULT_MODELS["Saetta AI"]): str,
            vol.Optional(CONF_SAETTAAI_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "saettaai",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Saetta AI)",
            {},
            {},
            user_input,
        )

    async def async_step_rapidmlx(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_rapidmlx(
                ui.get(CONF_RAPIDMLX_BASE_URL, DEFAULT_RAPIDMLX_BASE_URL)
            )

        schema = {
            vol.Required(CONF_RAPIDMLX_BASE_URL, default=DEFAULT_RAPIDMLX_BASE_URL): str,
            vol.Optional(CONF_RAPIDMLX_MODEL, default=DEFAULT_MODELS["Rapid-MLX"]): str,
            vol.Optional(CONF_RAPIDMLX_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "rapidmlx",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Rapid-MLX)",
            {},
            {},
            user_input,
        )

    async def async_step_trustedrouter(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_trustedrouter(ui[CONF_TRUSTEDROUTER_API_KEY])

        schema = {
            vol.Required(CONF_TRUSTEDROUTER_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_TRUSTEDROUTER_MODEL, default=DEFAULT_MODELS["TrustedRouter"]
            ): str,
            vol.Optional(
                CONF_TRUSTEDROUTER_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "trustedrouter",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (TrustedRouter)",
            {},
            {},
            user_input,
        )

    async def async_step_martllm(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_martllm(
                ui[CONF_MARTLLM_API_KEY],
                ui.get(CONF_MARTLLM_MODEL, DEFAULT_MODELS["MartLLM"]),
            )

        schema = {
            vol.Required(CONF_MARTLLM_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_MARTLLM_MODEL, default=DEFAULT_MODELS["MartLLM"]
            ): str,
            vol.Optional(
                CONF_MARTLLM_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "martllm",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (MartLLM)",
            {},
            {},
            user_input,
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input:
            self.provider = user_input[CONF_PROVIDER]
            self.data.update(user_input)
            return await {
                "OpenAI": self.async_step_openai,
                "Anthropic": self.async_step_anthropic,
                "Google": self.async_step_google,
                "Groq": self.async_step_groq,
                "LocalAI": self.async_step_localai,
                "Ollama": self.async_step_ollama,
                "Custom OpenAI": self.async_step_custom_openai,
                "Mistral AI": self.async_step_mistral,
                "Perplexity AI": self.async_step_perplexity,
                "OpenRouter": self.async_step_openrouter,
                "Requesty": self.async_step_requesty,
                "MiniMax": self.async_step_minimax,
                "Cheaper Inference": self.async_step_cheaperinference,
                "Opper": self.async_step_opper,
                "Runcrate": self.async_step_runcrate,
                "Atlas Cloud": self.async_step_atlascloud,
                "WorldRouter": self.async_step_worldrouter,
                "Atlara": self.async_step_atlara,
                "Hopscotch": self.async_step_hopscotch,
                "Saetta AI": self.async_step_saettaai,
                "Rapid-MLX": self.async_step_rapidmlx,
                "TrustedRouter": self.async_step_trustedrouter,
                "MartLLM": self.async_step_martllm,
                "OpenAI Azure": self.async_step_openai_azure,
                "Generic OpenAI": self.async_step_generic_openai,
                "LiteLLM": self.async_step_litellm,
            }[self.provider]()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PROVIDER): vol.In(
                        [
                            "Anthropic",
                            "Custom OpenAI",
                            "Generic OpenAI",
                            "Google",
                            "Groq",
                            "LiteLLM",
                            "LocalAI",
                            "Mistral AI",
                            "Ollama",
                            "OpenAI Azure",
                            "OpenAI",
                            "OpenRouter",
                            "Perplexity AI",
                            "Requesty",
                            "MiniMax",
                            "Cheaper Inference",
                            "Opper",
                            "Runcrate",
                            "Atlas Cloud",
                            "WorldRouter",
                            "Atlara",
                            "Hopscotch",
                            "Saetta AI",
                            "Rapid-MLX",
                            "TrustedRouter",
                            "MartLLM",
                        ]
                    )
                }
            ),
            errors=errors,
        )

    # ───────── helper to reduce repetition ─────────
    async def _provider_form(
        self,
        step_id: str,
        schema: vol.Schema,
        validate_fn,
        title: str,
        errors: dict[str, str],
        placeholders: dict[str, str],
        user_input: dict[str, Any] | None,
    ):
        if user_input:
            self.validator = ProviderValidator(self.hass, user_input.get(CONF_REQUEST_TIMEOUT))
            err = await validate_fn(user_input)
            if err is None:
                self.data.update({
                **user_input,
                CONF_MAX_INPUT_TOKENS: user_input.get(CONF_MAX_INPUT_TOKENS, DEFAULT_MAX_INPUT_TOKENS),
                CONF_MAX_OUTPUT_TOKENS: user_input.get(CONF_MAX_OUTPUT_TOKENS, DEFAULT_MAX_OUTPUT_TOKENS),
            })
                return self.async_create_entry(title=title, data=self.data)
            errors["base"] = "api_error"
            placeholders["error_message"] = err

        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors, description_placeholders=placeholders)

    # ───────── provider‑specific steps (OpenAI shown; others similar) ─────────
    def _add_token_fields(self, base: dict[Any, Any]) -> dict[Any, Any]:
        """Append common tuning fields to the schema."""
        base[vol.Optional(CONF_MAX_INPUT_TOKENS, default=DEFAULT_MAX_INPUT_TOKENS)] = vol.All(
            vol.Coerce(int), vol.Range(min=100)
        )
        base[vol.Optional(CONF_MAX_OUTPUT_TOKENS, default=DEFAULT_MAX_OUTPUT_TOKENS)] = vol.All(
            vol.Coerce(int), vol.Range(min=100)
        )
        base[vol.Optional(CONF_CUSTOM_SYSTEM_PROMPT, default="")] = str
        base[vol.Optional(CONF_EXCLUDED_DOMAINS, default="")] = str
        base[vol.Optional(CONF_EXCLUDED_ENTITIES, default="")] = str
        base[vol.Optional(CONF_EXCLUDED_AREAS, default="")] = str
        base[vol.Optional(CONF_HISTORY_RETENTION, default=DEFAULT_HISTORY_RETENTION)] = vol.All(
            vol.Coerce(int), vol.Range(min=1, max=250)
        )
        base[vol.Optional(CONF_REQUEST_TIMEOUT, default=DEFAULT_REQUEST_TIMEOUT)] = vol.All(
            vol.Coerce(int), vol.Range(min=10)
        )
        return base

    async def async_step_openai(self, user_input=None):
        schema = {
            vol.Required(CONF_OPENAI_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_OPENAI_MODEL, default=DEFAULT_MODELS["OpenAI"]): str,
            vol.Optional(CONF_OPENAI_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
            vol.Optional(CONF_OPENAI_REASONING_EFFORT, default=DEFAULT_OPENAI_REASONING_EFFORT): vol.In(["minimal", "low", "medium", "high"]),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "openai",
            vol.Schema(schema),
            lambda ui: self.validator.validate_openai(ui[CONF_OPENAI_API_KEY]),
            "AI Automation Suggester (OpenAI)",
            {},
            {},
            user_input,
        )

    async def async_step_anthropic(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_anthropic(
                ui[CONF_ANTHROPIC_API_KEY], ui.get(CONF_ANTHROPIC_MODEL, DEFAULT_MODELS["Anthropic"])
            )

        schema = {
            vol.Required(CONF_ANTHROPIC_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_ANTHROPIC_MODEL, default=DEFAULT_MODELS["Anthropic"]): str,
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "anthropic",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Anthropic)",
            {},
            {},
            user_input,
        )

    async def async_step_google(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_google(
                ui[CONF_GOOGLE_API_KEY], ui.get(CONF_GOOGLE_MODEL, DEFAULT_MODELS["Google"])
            )

        schema = {
            vol.Required(CONF_GOOGLE_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_GOOGLE_MODEL, default=DEFAULT_MODELS["Google"]): str,
            vol.Optional(CONF_GOOGLE_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "google",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Google)",
            {},
            {},
            user_input,
        )

    async def async_step_groq(self, user_input=None):
        schema = {
            vol.Required(CONF_GROQ_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_GROQ_MODEL, default=DEFAULT_MODELS["Groq"]): str,
            vol.Optional(CONF_GROQ_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "groq",
            vol.Schema(schema),
            lambda ui: self.validator.validate_groq(ui[CONF_GROQ_API_KEY]),
            "AI Automation Suggester (Groq)",
            {},
            {},
            user_input,
        )

    async def async_step_localai(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_localai(ui[CONF_LOCALAI_IP_ADDRESS], ui[CONF_LOCALAI_PORT], ui[CONF_LOCALAI_HTTPS])

        schema = {
            vol.Required(CONF_LOCALAI_IP_ADDRESS): str,
            vol.Required(CONF_LOCALAI_PORT, default=8080): int,
            vol.Required(CONF_LOCALAI_HTTPS, default=False): bool,
            vol.Optional(CONF_LOCALAI_MODEL, default=DEFAULT_MODELS["LocalAI"]): str,
            vol.Optional(CONF_LOCALAI_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "localai", 
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (LocalAI)",
            {},
            {},
            user_input,
        )

    async def async_step_ollama(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_ollama(
                ui.get(CONF_OLLAMA_IP_ADDRESS),
                ui.get(CONF_OLLAMA_PORT),
                ui.get(CONF_OLLAMA_HTTPS, False),
                ui.get(CONF_OLLAMA_BASE_URL),
                ui.get(CONF_OLLAMA_API_KEY),
            )

        schema = {
            vol.Optional(CONF_OLLAMA_BASE_URL, default=""): str,
            vol.Optional(CONF_OLLAMA_API_KEY, default=""): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_OLLAMA_IP_ADDRESS, default="localhost"): str,
            vol.Optional(CONF_OLLAMA_PORT, default=11434): int,
            vol.Optional(CONF_OLLAMA_HTTPS, default=False): bool,
            vol.Optional(CONF_OLLAMA_MODEL, default=DEFAULT_MODELS["Ollama"]): str,
            vol.Optional(CONF_OLLAMA_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
            vol.Optional(CONF_OLLAMA_DISABLE_THINK, default=False): bool,
   
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "ollama",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Ollama)",
            {},
            {},
            user_input,
        )

    async def async_step_custom_openai(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_custom_openai(ui[CONF_CUSTOM_OPENAI_ENDPOINT], ui.get(CONF_CUSTOM_OPENAI_API_KEY))

        schema = {
            vol.Required(CONF_CUSTOM_OPENAI_ENDPOINT): str,
            vol.Optional(CONF_CUSTOM_OPENAI_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_CUSTOM_OPENAI_MODEL, default=DEFAULT_MODELS["Custom OpenAI"]): str,
            vol.Optional(CONF_CUSTOM_OPENAI_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "custom_openai",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Custom OpenAI)",
            {},
            {},
            user_input,
        )

    # Mistral: no live validation needed
    async def async_step_mistral(self, user_input=None):
        if user_input:
            self.data.update(user_input)
            return self.async_create_entry(title="AI Automation Suggester (Mistral AI)", data=self.data)

        schema = {
            vol.Required(CONF_MISTRAL_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_MISTRAL_MODEL, default=DEFAULT_MODELS["Mistral AI"]): str,
            vol.Optional(CONF_MISTRAL_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return self.async_show_form(step_id="mistral", data_schema=vol.Schema(schema))

    async def async_step_perplexity(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_perplexity(
                ui[CONF_PERPLEXITY_API_KEY], ui.get(CONF_PERPLEXITY_MODEL, DEFAULT_MODELS["Perplexity AI"])
            )

        schema = {
            vol.Required(CONF_PERPLEXITY_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_PERPLEXITY_MODEL, default=DEFAULT_MODELS["Perplexity AI"]): str,
            vol.Optional(CONF_PERPLEXITY_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "perplexity",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Perplexity)",
            {},
            {},
            user_input,
        )

    async def async_step_openrouter(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_openrouter(
                ui[CONF_OPENROUTER_API_KEY],
                ui.get(CONF_OPENROUTER_MODEL, DEFAULT_MODELS["OpenRouter"]),
            )

        schema = {
            vol.Required(CONF_OPENROUTER_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_OPENROUTER_MODEL, default=DEFAULT_MODELS["OpenRouter"]
            ): str,
            vol.Optional(CONF_OPENROUTER_REASONING_MAX_TOKENS, default=0): vol.All(
                vol.Coerce(int), vol.Range(min=0)
            ),
            vol.Optional(
                CONF_OPENROUTER_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "openrouter",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (OpenRouter)",
            {},
            {},
            user_input,
        )

    async def async_step_requesty(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_requesty(
                ui[CONF_REQUESTY_API_KEY],
                ui.get(CONF_REQUESTY_MODEL, DEFAULT_MODELS["Requesty"]),
            )

        schema = {
            vol.Required(CONF_REQUESTY_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_REQUESTY_MODEL, default=DEFAULT_MODELS["Requesty"]
            ): str,
            vol.Optional(CONF_REQUESTY_REASONING_MAX_TOKENS, default=0): vol.All(
                vol.Coerce(int), vol.Range(min=0)
            ),
            vol.Optional(
                CONF_REQUESTY_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "requesty",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Requesty)",
            {},
            {},
            user_input,
        )

    async def async_step_minimax(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_minimax(
                ui[CONF_MINIMAX_API_KEY],
                ui.get(CONF_MINIMAX_BASE_URL, MINIMAX_BASE_URLS[0]),
            )

        schema = {
            vol.Required(CONF_MINIMAX_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_MINIMAX_MODEL, default=DEFAULT_MODELS["MiniMax"]): str,
            vol.Optional(CONF_MINIMAX_BASE_URL, default=MINIMAX_BASE_URLS[0]): vol.In(MINIMAX_BASE_URLS),
            vol.Optional(CONF_MINIMAX_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "minimax",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (MiniMax)",
            {},
            {},
            user_input,
        )

    async def async_step_cheaperinference(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_cheaperinference(
                ui[CONF_CHEAPERINFERENCE_API_KEY],
                ui.get(CONF_CHEAPERINFERENCE_MODEL, DEFAULT_MODELS["Cheaper Inference"]),
            )

        schema = {
            vol.Required(CONF_CHEAPERINFERENCE_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_CHEAPERINFERENCE_MODEL, default=DEFAULT_MODELS["Cheaper Inference"]
            ): str,
            vol.Optional(CONF_CHEAPERINFERENCE_REASONING_MAX_TOKENS, default=0): vol.All(
                vol.Coerce(int), vol.Range(min=0)
            ),
            vol.Optional(
                CONF_CHEAPERINFERENCE_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "cheaperinference",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Cheaper Inference)",
            {},
            {},
            user_input,
        )

    async def async_step_opper(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_opper(
                ui[CONF_OPPER_API_KEY],
                ui.get(CONF_OPPER_MODEL, DEFAULT_MODELS["Opper"]),
            )

        schema = {
            vol.Required(CONF_OPPER_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_OPPER_MODEL, default=DEFAULT_MODELS["Opper"]
            ): str,
            vol.Optional(
                CONF_OPPER_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "opper",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Opper)",
            {},
            {},
            user_input,
        )

    async def async_step_runcrate(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_runcrate(ui[CONF_RUNCRATE_API_KEY])

        schema = {
            vol.Required(CONF_RUNCRATE_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_RUNCRATE_MODEL, default=DEFAULT_MODELS["Runcrate"]): str,
            vol.Optional(CONF_RUNCRATE_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(
                vol.Coerce(float), vol.Range(min=0.0, max=2.0)
            ),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "runcrate",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Runcrate)",
            {},
            {},
            user_input,
        )

    async def async_step_atlascloud(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_atlascloud(
                ui[CONF_ATLASCLOUD_API_KEY],
                ui.get(CONF_ATLASCLOUD_MODEL, DEFAULT_MODELS["Atlas Cloud"]),
            )

        schema = {
            vol.Required(CONF_ATLASCLOUD_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_ATLASCLOUD_MODEL, default=DEFAULT_MODELS["Atlas Cloud"]
            ): str,
            vol.Optional(
                CONF_ATLASCLOUD_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "atlascloud",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Atlas Cloud)",
            {},
            {},
            user_input,
        )

    async def async_step_worldrouter(self, user_input=None):
        async def _v(ui):
            return await self.validator.validate_worldrouter(
                ui[CONF_WORLDROUTER_API_KEY],
                ui.get(CONF_WORLDROUTER_MODEL, DEFAULT_MODELS["WorldRouter"]),
            )

        schema = {
            vol.Required(CONF_WORLDROUTER_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(
                CONF_WORLDROUTER_MODEL, default=DEFAULT_MODELS["WorldRouter"]
            ): str,
            vol.Optional(
                CONF_WORLDROUTER_TEMPERATURE, default=DEFAULT_TEMPERATURE
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "worldrouter",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (WorldRouter)",
            {},
            {},
            user_input,
        )

    async def async_step_openai_azure(self, user_input=None):
        async def _v(ui):
            if not ui.get(CONF_OPENAI_AZURE_API_KEY) or not ui.get(CONF_OPENAI_AZURE_DEPLOYMENT_ID) or not ui.get(CONF_OPENAI_AZURE_API_VERSION):
                return "All fields are required"
            return None

        schema = {
            vol.Required(CONF_OPENAI_AZURE_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Required(CONF_OPENAI_AZURE_DEPLOYMENT_ID, default=DEFAULT_MODELS["OpenAI Azure"]): str,
            vol.Required(CONF_OPENAI_AZURE_ENDPOINT, default="{your-resource-name}.openai.azure.com"): str,
            vol.Required(CONF_OPENAI_AZURE_API_VERSION, default="2025-01-01-preview"): str,
            vol.Optional(CONF_OPENAI_AZURE_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "openai_azure",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (OpenAI Azure)",
            {},
            {},
            user_input,
        )

    async def async_step_generic_openai(self, user_input=None):
        """Handle the Generic OpenAI API configuration."""
        async def _v(ui):
            if not ui.get(CONF_GENERIC_OPENAI_ENDPOINT):
                return "API URL is required"
            if ui.get(CONF_GENERIC_OPENAI_ENABLE_VALIDATION, False):
                if not ui.get(CONF_GENERIC_OPENAI_VALIDATION_ENDPOINT):
                    return "Validation endpoint is required when validation is enabled"
                return await self.validator.validate_generic_openai(ui[CONF_GENERIC_OPENAI_VALIDATION_ENDPOINT], ui.get(CONF_GENERIC_OPENAI_API_KEY))

        schema = {
            vol.Required(CONF_GENERIC_OPENAI_ENDPOINT): str,
            vol.Required(CONF_GENERIC_OPENAI_API_KEY): TextSelector(TextSelectorConfig(type="password")),
            vol.Required(CONF_GENERIC_OPENAI_MODEL, default=DEFAULT_MODELS["Generic OpenAI"]): str,
            vol.Optional(CONF_GENERIC_OPENAI_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
            vol.Optional(CONF_GENERIC_OPENAI_VALIDATION_ENDPOINT, default=""): str,
            vol.Optional(CONF_GENERIC_OPENAI_ENABLE_VALIDATION, default=False): bool,
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "generic_openai",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (Generic OpenAI)",
            {},
            {},
            user_input,
        )

    async def async_step_litellm(self, user_input=None):
        """Handle the LiteLLM configuration."""
        async def _v(ui):
            if not ui.get(CONF_LITELLM_MODEL):
                return "Model is required (e.g. openai/gpt-4o, anthropic/claude-sonnet-4-6)"

        schema = {
            vol.Required(CONF_LITELLM_MODEL, default=DEFAULT_MODELS["LiteLLM"]): str,
            vol.Optional(CONF_LITELLM_API_KEY, default=""): TextSelector(TextSelectorConfig(type="password")),
            vol.Optional(CONF_LITELLM_API_BASE, default=""): str,
            vol.Optional(CONF_LITELLM_TEMPERATURE, default=DEFAULT_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0)),
        }
        self._add_token_fields(schema)
        return await self._provider_form(
            "litellm",
            vol.Schema(schema),
            _v,
            "AI Automation Suggester (LiteLLM)",
            {},
            {},
            user_input,
        )

    # ───────── Options flow (edit after setup) ─────────
    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return AIAutomationOptionsFlowHandler(config_entry)


class AIAutomationOptionsFlowHandler(config_entries.OptionsFlow):
    """Allow post‑setup tweaking of models, keys, token budgets."""

    def __init__(self, config_entry):
        super().__init__()
        self._config_entry = config_entry

    def _get_option(self, key, default=None):
        """Get value from options, then data, then default."""
        if key in self._config_entry.options:
            return self._config_entry.options.get(key)
        if key in self._config_entry.data:
            return self._config_entry.data.get(key)
        return default

    async def async_step_init(self, user_input=None):
        if user_input:
            new_data = {
                **self._config_entry.options,
                **user_input,
                CONF_MAX_INPUT_TOKENS: user_input.get(
                    CONF_MAX_INPUT_TOKENS,
                    self._get_option(CONF_MAX_INPUT_TOKENS, DEFAULT_MAX_INPUT_TOKENS)
                ),
                CONF_MAX_OUTPUT_TOKENS: user_input.get(
                    CONF_MAX_OUTPUT_TOKENS,
                    self._get_option(CONF_MAX_OUTPUT_TOKENS, DEFAULT_MAX_OUTPUT_TOKENS)
                ),
            }
            return self.async_create_entry(title="", data=new_data)

        provider = self._config_entry.data.get(CONF_PROVIDER)
        schema: dict[Any, Any] = {
            vol.Optional(CONF_MAX_INPUT_TOKENS, default=self._get_option(CONF_MAX_INPUT_TOKENS, DEFAULT_MAX_INPUT_TOKENS)
            ): vol.All(vol.Coerce(int), vol.Range(min=100)),
            vol.Optional(CONF_MAX_OUTPUT_TOKENS, default=self._get_option(CONF_MAX_OUTPUT_TOKENS, DEFAULT_MAX_OUTPUT_TOKENS)
            ): vol.All(vol.Coerce(int), vol.Range(min=100)),
            vol.Optional(CONF_CUSTOM_SYSTEM_PROMPT, default=self._get_option(CONF_CUSTOM_SYSTEM_PROMPT, "")): str,
            vol.Optional(CONF_EXCLUDED_DOMAINS, default=self._get_option(CONF_EXCLUDED_DOMAINS, "")): str,
            vol.Optional(CONF_EXCLUDED_ENTITIES, default=self._get_option(CONF_EXCLUDED_ENTITIES, "")): str,
            vol.Optional(CONF_EXCLUDED_AREAS, default=self._get_option(CONF_EXCLUDED_AREAS, "")): str,
            vol.Optional(CONF_HISTORY_RETENTION, default=self._get_option(CONF_HISTORY_RETENTION, DEFAULT_HISTORY_RETENTION)): vol.All(vol.Coerce(int), vol.Range(min=1, max=250)),
            vol.Optional(CONF_REQUEST_TIMEOUT, default=self._get_option(CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT)): vol.All(vol.Coerce(int), vol.Range(min=10)),
        }

        # provider‑specific editable fields
        if provider == "OpenAI":
            schema[vol.Optional(CONF_OPENAI_API_KEY, default=self._get_option(CONF_OPENAI_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_OPENAI_MODEL, default=self._get_option(CONF_OPENAI_MODEL, DEFAULT_MODELS["OpenAI"]))] = str
            schema[vol.Optional(CONF_OPENAI_TEMPERATURE, default=self._get_option(CONF_OPENAI_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
            schema[vol.Optional(CONF_OPENAI_REASONING_EFFORT, default=self._get_option(CONF_OPENAI_REASONING_EFFORT, DEFAULT_OPENAI_REASONING_EFFORT))] = vol.In(["minimal", "low", "medium", "high"])
        elif provider == "Anthropic":
            schema[vol.Optional(CONF_ANTHROPIC_API_KEY, default=self._get_option(CONF_ANTHROPIC_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_ANTHROPIC_MODEL, default=self._get_option(CONF_ANTHROPIC_MODEL, DEFAULT_MODELS["Anthropic"]))] = str
        elif provider == "Google":
            schema[vol.Optional(CONF_GOOGLE_API_KEY, default=self._get_option(CONF_GOOGLE_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_GOOGLE_MODEL, default=self._get_option(CONF_GOOGLE_MODEL, DEFAULT_MODELS["Google"]))] = str
            schema[vol.Optional(CONF_GOOGLE_TEMPERATURE, default=self._get_option(CONF_GOOGLE_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Groq":
            schema[vol.Optional(CONF_GROQ_API_KEY, default=self._get_option(CONF_GROQ_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_GROQ_MODEL, default=self._get_option(CONF_GROQ_MODEL, DEFAULT_MODELS["Groq"]))] = str
            schema[vol.Optional(CONF_GROQ_TEMPERATURE, default=self._get_option(CONF_GROQ_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "LocalAI":
            schema[vol.Optional(CONF_LOCALAI_HTTPS, default=self._get_option(CONF_LOCALAI_HTTPS, False))] = bool
            schema[vol.Optional(CONF_LOCALAI_MODEL, default=self._get_option(CONF_LOCALAI_MODEL, DEFAULT_MODELS["LocalAI"]))] = str
            schema[vol.Optional(CONF_LOCALAI_TEMPERATURE, default=self._get_option(CONF_LOCALAI_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
            schema[vol.Optional(CONF_LOCALAI_IP_ADDRESS, default=self._get_option(CONF_LOCALAI_IP_ADDRESS, "localhost"))] = str
            schema[vol.Optional(CONF_LOCALAI_PORT, default=self._get_option(CONF_LOCALAI_PORT, 8080))] = int
        elif provider == "Ollama":
            schema[vol.Optional(CONF_OLLAMA_BASE_URL, default=self._get_option(CONF_OLLAMA_BASE_URL, ""))] = str
            schema[vol.Optional(CONF_OLLAMA_API_KEY, default=self._get_option(CONF_OLLAMA_API_KEY, ""))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_OLLAMA_IP_ADDRESS, default=self._get_option(CONF_OLLAMA_IP_ADDRESS, "localhost"))] = str
            schema[vol.Optional(CONF_OLLAMA_PORT, default=self._get_option(CONF_OLLAMA_PORT, 11434))] = int
            schema[vol.Optional(CONF_OLLAMA_HTTPS, default=self._get_option(CONF_OLLAMA_HTTPS, False))] = bool
            schema[vol.Optional(CONF_OLLAMA_MODEL, default=self._get_option(CONF_OLLAMA_MODEL, DEFAULT_MODELS["Ollama"]))] = str
            schema[vol.Optional(CONF_OLLAMA_TEMPERATURE, default=self._get_option(CONF_OLLAMA_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
            schema[vol.Optional(CONF_OLLAMA_DISABLE_THINK, default=self._get_option(CONF_OLLAMA_DISABLE_THINK, False))] = bool    
        elif provider == "Custom OpenAI":
            schema[vol.Optional(CONF_CUSTOM_OPENAI_ENDPOINT, default=self._get_option(CONF_CUSTOM_OPENAI_ENDPOINT))] = str
            schema[vol.Optional(CONF_CUSTOM_OPENAI_API_KEY, default=self._get_option(CONF_CUSTOM_OPENAI_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_CUSTOM_OPENAI_MODEL, default=self._get_option(CONF_CUSTOM_OPENAI_MODEL, DEFAULT_MODELS["Custom OpenAI"]))] = str
            schema[vol.Optional(CONF_CUSTOM_OPENAI_TEMPERATURE, default=self._get_option(CONF_CUSTOM_OPENAI_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Mistral AI":
            schema[vol.Optional(CONF_MISTRAL_API_KEY, default=self._get_option(CONF_MISTRAL_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_MISTRAL_MODEL, default=self._get_option(CONF_MISTRAL_MODEL, DEFAULT_MODELS["Mistral AI"]))] = str
            schema[vol.Optional(CONF_MISTRAL_TEMPERATURE, default=self._get_option(CONF_MISTRAL_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Perplexity AI":
            schema[vol.Optional(CONF_PERPLEXITY_API_KEY, default=self._get_option(CONF_PERPLEXITY_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_PERPLEXITY_MODEL, default=self._get_option(CONF_PERPLEXITY_MODEL, DEFAULT_MODELS["Perplexity AI"]))] = str
            schema[vol.Optional(CONF_PERPLEXITY_TEMPERATURE, default=self._get_option(CONF_PERPLEXITY_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "OpenRouter":
            schema[vol.Optional(CONF_OPENROUTER_API_KEY, default=self._get_option(CONF_OPENROUTER_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_OPENROUTER_MODEL, default=self._get_option(CONF_OPENROUTER_MODEL, DEFAULT_MODELS["OpenRouter"]))] = str
            schema[vol.Optional(CONF_OPENROUTER_REASONING_MAX_TOKENS, default=self._get_option(CONF_OPENROUTER_REASONING_MAX_TOKENS, 0))] = vol.All(vol.Coerce(int), vol.Range(min=0))
            schema[vol.Optional(CONF_OPENROUTER_TEMPERATURE, default=self._get_option(CONF_OPENROUTER_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Requesty":
            schema[vol.Optional(CONF_REQUESTY_API_KEY, default=self._get_option(CONF_REQUESTY_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_REQUESTY_MODEL, default=self._get_option(CONF_REQUESTY_MODEL, DEFAULT_MODELS["Requesty"]))] = str
            schema[vol.Optional(CONF_REQUESTY_REASONING_MAX_TOKENS, default=self._get_option(CONF_REQUESTY_REASONING_MAX_TOKENS, 0))] = vol.All(vol.Coerce(int), vol.Range(min=0))
            schema[vol.Optional(CONF_REQUESTY_TEMPERATURE, default=self._get_option(CONF_REQUESTY_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "MiniMax":
            schema[vol.Optional(CONF_MINIMAX_API_KEY, default=self._get_option(CONF_MINIMAX_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_MINIMAX_MODEL, default=self._get_option(CONF_MINIMAX_MODEL, DEFAULT_MODELS["MiniMax"]))] = str
            schema[vol.Optional(CONF_MINIMAX_BASE_URL, default=self._get_option(CONF_MINIMAX_BASE_URL, MINIMAX_BASE_URLS[0]))] = vol.In(MINIMAX_BASE_URLS)
            schema[vol.Optional(CONF_MINIMAX_TEMPERATURE, default=self._get_option(CONF_MINIMAX_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Cheaper Inference":
            schema[vol.Optional(CONF_CHEAPERINFERENCE_API_KEY, default=self._get_option(CONF_CHEAPERINFERENCE_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_CHEAPERINFERENCE_MODEL, default=self._get_option(CONF_CHEAPERINFERENCE_MODEL, DEFAULT_MODELS["Cheaper Inference"]))] = str
            schema[vol.Optional(CONF_CHEAPERINFERENCE_REASONING_MAX_TOKENS, default=self._get_option(CONF_CHEAPERINFERENCE_REASONING_MAX_TOKENS, 0))] = vol.All(vol.Coerce(int), vol.Range(min=0))
            schema[vol.Optional(CONF_CHEAPERINFERENCE_TEMPERATURE, default=self._get_option(CONF_CHEAPERINFERENCE_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Opper":
            schema[vol.Optional(CONF_OPPER_API_KEY, default=self._get_option(CONF_OPPER_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_OPPER_MODEL, default=self._get_option(CONF_OPPER_MODEL, DEFAULT_MODELS["Opper"]))] = str
            schema[vol.Optional(CONF_OPPER_TEMPERATURE, default=self._get_option(CONF_OPPER_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Runcrate":
            schema[vol.Optional(CONF_RUNCRATE_API_KEY, default=self._get_option(CONF_RUNCRATE_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_RUNCRATE_MODEL, default=self._get_option(CONF_RUNCRATE_MODEL, DEFAULT_MODELS["Runcrate"]))] = str
            schema[vol.Optional(CONF_RUNCRATE_TEMPERATURE, default=self._get_option(CONF_RUNCRATE_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Atlas Cloud":
            schema[vol.Optional(CONF_ATLASCLOUD_API_KEY, default=self._get_option(CONF_ATLASCLOUD_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_ATLASCLOUD_MODEL, default=self._get_option(CONF_ATLASCLOUD_MODEL, DEFAULT_MODELS["Atlas Cloud"]))] = str
            schema[vol.Optional(CONF_ATLASCLOUD_TEMPERATURE, default=self._get_option(CONF_ATLASCLOUD_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "WorldRouter":
            schema[vol.Optional(CONF_WORLDROUTER_API_KEY, default=self._get_option(CONF_WORLDROUTER_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_WORLDROUTER_MODEL, default=self._get_option(CONF_WORLDROUTER_MODEL, DEFAULT_MODELS["WorldRouter"]))] = str
            schema[vol.Optional(CONF_WORLDROUTER_TEMPERATURE, default=self._get_option(CONF_WORLDROUTER_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Atlara":
            schema[vol.Optional(CONF_ATLARA_API_KEY, default=self._get_option(CONF_ATLARA_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_ATLARA_MODEL, default=self._get_option(CONF_ATLARA_MODEL, DEFAULT_MODELS["Atlara"]))] = str
            schema[vol.Optional(CONF_ATLARA_TEMPERATURE, default=self._get_option(CONF_ATLARA_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Hopscotch":
            schema[vol.Optional(CONF_HOPSCOTCH_API_KEY, default=self._get_option(CONF_HOPSCOTCH_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_HOPSCOTCH_MODEL, default=self._get_option(CONF_HOPSCOTCH_MODEL, DEFAULT_MODELS["Hopscotch"]))] = str
            schema[vol.Optional(CONF_HOPSCOTCH_TEMPERATURE, default=self._get_option(CONF_HOPSCOTCH_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Saetta AI":
            schema[vol.Optional(CONF_SAETTAAI_API_KEY, default=self._get_option(CONF_SAETTAAI_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_SAETTAAI_MODEL, default=self._get_option(CONF_SAETTAAI_MODEL, DEFAULT_MODELS["Saetta AI"]))] = str
            schema[vol.Optional(CONF_SAETTAAI_TEMPERATURE, default=self._get_option(CONF_SAETTAAI_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Rapid-MLX":
            schema[vol.Optional(CONF_RAPIDMLX_BASE_URL, default=self._get_option(CONF_RAPIDMLX_BASE_URL, DEFAULT_RAPIDMLX_BASE_URL))] = str
            schema[vol.Optional(CONF_RAPIDMLX_MODEL, default=self._get_option(CONF_RAPIDMLX_MODEL, DEFAULT_MODELS["Rapid-MLX"]))] = str
            schema[vol.Optional(CONF_RAPIDMLX_TEMPERATURE, default=self._get_option(CONF_RAPIDMLX_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "TrustedRouter":
            schema[vol.Optional(CONF_TRUSTEDROUTER_API_KEY, default=self._get_option(CONF_TRUSTEDROUTER_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_TRUSTEDROUTER_MODEL, default=self._get_option(CONF_TRUSTEDROUTER_MODEL, DEFAULT_MODELS["TrustedRouter"]))] = str
            schema[vol.Optional(CONF_TRUSTEDROUTER_TEMPERATURE, default=self._get_option(CONF_TRUSTEDROUTER_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "MartLLM":
            schema[vol.Optional(CONF_MARTLLM_API_KEY, default=self._get_option(CONF_MARTLLM_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_MARTLLM_MODEL, default=self._get_option(CONF_MARTLLM_MODEL, DEFAULT_MODELS["MartLLM"]))] = str
            schema[vol.Optional(CONF_MARTLLM_TEMPERATURE, default=self._get_option(CONF_MARTLLM_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "OpenAI Azure":
            schema[vol.Optional(CONF_OPENAI_AZURE_API_KEY, default=self._get_option(CONF_OPENAI_AZURE_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_OPENAI_AZURE_ENDPOINT, default=self._get_option(CONF_OPENAI_AZURE_ENDPOINT))] = str
            schema[vol.Optional(CONF_OPENAI_AZURE_DEPLOYMENT_ID, default=self._get_option(CONF_OPENAI_AZURE_DEPLOYMENT_ID, DEFAULT_MODELS["OpenAI Azure"]))] = str
            schema[vol.Optional(CONF_OPENAI_AZURE_API_VERSION, default=self._get_option(CONF_OPENAI_AZURE_API_VERSION, "2025-01-01-preview"))] = str
            schema[vol.Optional(CONF_OPENAI_AZURE_TEMPERATURE, default=self._get_option(CONF_OPENAI_AZURE_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
        elif provider == "Generic OpenAI":
            schema[vol.Optional(CONF_GENERIC_OPENAI_API_KEY, default=self._get_option(CONF_GENERIC_OPENAI_API_KEY))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_GENERIC_OPENAI_ENDPOINT, default=self._get_option(CONF_GENERIC_OPENAI_ENDPOINT))] = str
            schema[vol.Optional(CONF_GENERIC_OPENAI_MODEL, default=self._get_option(CONF_GENERIC_OPENAI_MODEL, DEFAULT_MODELS["Generic OpenAI"]))] = str
            schema[vol.Optional(CONF_GENERIC_OPENAI_TEMPERATURE, default=self._get_option(CONF_GENERIC_OPENAI_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))
            schema[vol.Optional(CONF_GENERIC_OPENAI_VALIDATION_ENDPOINT, default=self._get_option(CONF_GENERIC_OPENAI_VALIDATION_ENDPOINT, ""))] = str
            schema[vol.Optional(CONF_GENERIC_OPENAI_ENABLE_VALIDATION, default=self._get_option(CONF_GENERIC_OPENAI_ENABLE_VALIDATION, False))] = bool
        elif provider == "LiteLLM":
            schema[vol.Optional(CONF_LITELLM_API_KEY, default=self._get_option(CONF_LITELLM_API_KEY, ""))] = TextSelector(TextSelectorConfig(type="password"))
            schema[vol.Optional(CONF_LITELLM_MODEL, default=self._get_option(CONF_LITELLM_MODEL, DEFAULT_MODELS["LiteLLM"]))] = str
            schema[vol.Optional(CONF_LITELLM_API_BASE, default=self._get_option(CONF_LITELLM_API_BASE, ""))] = str
            schema[vol.Optional(CONF_LITELLM_TEMPERATURE, default=self._get_option(CONF_LITELLM_TEMPERATURE, DEFAULT_TEMPERATURE))] = vol.All(vol.Coerce(float), vol.Range(min=0.0, max=2.0))

        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))
