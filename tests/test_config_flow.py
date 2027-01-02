"""Configuration schema regression tests."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import voluptuous as vol

from custom_components.ai_automation_suggester.config_flow import (
    AIAutomationConfigFlow,
    AIAutomationOptionsFlowHandler,
    ProviderValidator,
)
from custom_components.ai_automation_suggester.const import CONF_REQUEST_TIMEOUT, DEFAULT_REQUEST_TIMEOUT


@pytest.fixture(params=["setup", "options"])
def timeout_schema(request):
    if request.param == "setup":
        schema = AIAutomationConfigFlow()._add_token_fields({})
    else:
        entry = SimpleNamespace(data={"provider": "Ollama"}, options={})
        flow = AIAutomationOptionsFlowHandler(entry)
        form = asyncio.run(flow.async_step_init())
        schema = form["data_schema"].schema
    return vol.Schema({key: validator for key, validator in schema.items() if key.schema == CONF_REQUEST_TIMEOUT})


@pytest.mark.parametrize("seconds", [10, 1800, 1801, 7200, 86400])
def test_timeout_accepts_long_local_requests(timeout_schema, seconds):
    assert timeout_schema({CONF_REQUEST_TIMEOUT: seconds})[CONF_REQUEST_TIMEOUT] == seconds


def test_timeout_default_is_unchanged(timeout_schema):
    assert timeout_schema({})[CONF_REQUEST_TIMEOUT] == DEFAULT_REQUEST_TIMEOUT == 900


@pytest.mark.parametrize("seconds", [-1, 0, 9])
def test_timeout_still_rejects_values_below_minimum(timeout_schema, seconds):
    with pytest.raises(vol.Invalid):
        timeout_schema({CONF_REQUEST_TIMEOUT: seconds})


def test_minimax_setup_defaults_to_flash_and_accepts_custom_models():
    flow = AIAutomationConfigFlow()
    form = asyncio.run(flow.async_step_user({"provider": "MiniMax"}))
    schema = form["data_schema"]

    assert schema({"minimax_api_key": "test-key"})["minimax_model"] == "MiniMax-M3.1-Flash"
    for model in ("MiniMax-M3", "MiniMax-M2.7", "custom-deployment"):
        assert schema({"minimax_api_key": "test-key", "minimax_model": model})["minimax_model"] == model


@pytest.mark.parametrize("storage", ["data", "options"])
@pytest.mark.parametrize("model", [None, "MiniMax-M3.1-Flash", "MiniMax-M3", "MiniMax-M2.7", "custom-deployment"])
def test_minimax_options_preserve_saved_models(storage, model):
    entry = SimpleNamespace(data={"provider": "MiniMax", "minimax_api_key": "test-key"}, options={})
    if model is not None:
        if storage == "options":
            entry.data["minimax_model"] = "MiniMax-M3.1-Flash"
        getattr(entry, storage)["minimax_model"] = model
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    submitted = form["data_schema"]({})
    result = asyncio.run(flow.async_step_init(submitted))

    assert result["data"]["minimax_model"] == (model or "MiniMax-M3.1-Flash")


def test_anthropic_forms_no_longer_offer_ignored_temperature():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_anthropic())["data_schema"]
    assert setup({"anthropic_api_key": "test-key"})["anthropic_model"] == "claude-sonnet-5-5"
    entry = SimpleNamespace(
        data={"provider": "Anthropic", "anthropic_api_key": "test-key", "anthropic_model": "claude-sonnet-4-6"},
        options={"anthropic_temperature": 0.2},
    )
    options = asyncio.run(AIAutomationOptionsFlowHandler(entry).async_step_init())["data_schema"]
    assert options({})["anthropic_model"] == "claude-sonnet-4-6"
    for schema in (setup, options):
        assert "anthropic_temperature" not in {key.schema for key in schema.schema}


def test_cheaperinference_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Cheaper Inference"}))
    assert setup["data_schema"]({"cheaperinference_api_key": "test-key"})["cheaperinference_model"] == "gpt-5.4-mini"
    entry = SimpleNamespace(
        data={"provider": "Cheaper Inference", "cheaperinference_api_key": "test-key"},
        options={"cheaperinference_model": "custom-model", "cheaperinference_reasoning_max_tokens": 256},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["cheaperinference_model"] == "custom-model"
    assert result["data"]["cheaperinference_reasoning_max_tokens"] == 256


def test_opper_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Opper"}))
    assert setup["data_schema"]({"opper_api_key": "test-key"})["opper_model"] == "claude-sonnet-4-6"
    entry = SimpleNamespace(
        data={"provider": "Opper", "opper_api_key": "test-key"},
        options={"opper_model": "anthropic/claude-sonnet-4-6", "opper_temperature": 0.4},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["opper_model"] == "anthropic/claude-sonnet-4-6"
    assert result["data"]["opper_temperature"] == 0.4


def test_runcrate_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Runcrate"}))
    defaults = setup["data_schema"]({"runcrate_api_key": "test-key"})
    assert defaults["runcrate_model"] == "deepseek-ai/DeepSeek-V4.1-Flash"
    entry = SimpleNamespace(
        data={"provider": "Runcrate", "runcrate_api_key": "test-key"},
        options={"runcrate_model": "zai-org/GLM-5.3-Flash", "runcrate_temperature": 0.4},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["runcrate_model"] == "zai-org/GLM-5.3-Flash"
    assert result["data"]["runcrate_temperature"] == 0.4


def test_atlascloud_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Atlas Cloud"}))
    assert setup["data_schema"]({"atlascloud_api_key": "test-key"})["atlascloud_model"] == "deepseek-ai/deepseek-v4-flash"
    entry = SimpleNamespace(
        data={"provider": "Atlas Cloud", "atlascloud_api_key": "test-key"},
        options={"atlascloud_model": "zai-org/glm-5.2"},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["atlascloud_model"] == "zai-org/glm-5.2"


def test_worldrouter_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "WorldRouter"}))
    assert setup["data_schema"]({"worldrouter_api_key": "test-key"})["worldrouter_model"] == "deepseek-v4-flash"
    entry = SimpleNamespace(
        data={"provider": "WorldRouter", "worldrouter_api_key": "test-key"},
        options={"worldrouter_model": "deepseek-v4-pro"},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["worldrouter_model"] == "deepseek-v4-pro"


def test_atlara_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Atlara"}))
    assert setup["data_schema"]({"atlara_api_key": "test-key"})["atlara_model"] == "DeepSeek-V4.1-Flash"
    entry = SimpleNamespace(
        data={"provider": "Atlara", "atlara_api_key": "test-key"},
        options={"atlara_model": "GLM-5.3"},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["atlara_model"] == "GLM-5.3"


def test_hopscotch_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Hopscotch"}))
    defaults = setup["data_schema"]({"hopscotch_api_key": "test-key"})
    assert defaults["hopscotch_model"] == "z-ai/glm-5.3"
    entry = SimpleNamespace(
        data={"provider": "Hopscotch", "hopscotch_api_key": "test-key"},
        options={"hopscotch_model": "google-aistudio/gemini-4-neon", "hopscotch_temperature": 0.4},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["hopscotch_model"] == "google-aistudio/gemini-4-neon"
    assert result["data"]["hopscotch_temperature"] == 0.4


def test_saettaai_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Saetta AI"}))
    defaults = setup["data_schema"]({"saettaai_api_key": "test-key"})
    assert defaults["saettaai_model"] == "saetta-ai"
    entry = SimpleNamespace(
        data={"provider": "Saetta AI", "saettaai_api_key": "test-key"},
        options={"saettaai_model": "saetta-ai-next", "saettaai_temperature": 0.4},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["saettaai_model"] == "saetta-ai-next"
    assert result["data"]["saettaai_temperature"] == 0.4


def test_rapidmlx_setup_is_keyless_and_options_preserve_server():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "Rapid-MLX"}))
    defaults = setup["data_schema"]({})
    assert defaults["rapidmlx_base_url"] == "http://localhost:8000/v1"
    assert defaults["rapidmlx_model"] == "default"
    entry = SimpleNamespace(
        data={"provider": "Rapid-MLX", "rapidmlx_base_url": "http://mac-studio.local:8000/v1"},
        options={"rapidmlx_model": "qwen3.5-4b-4bit"},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["rapidmlx_base_url"] == "http://mac-studio.local:8000/v1"
    assert result["data"]["rapidmlx_model"] == "qwen3.5-4b-4bit"


def test_trustedrouter_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "TrustedRouter"}))
    assert setup["data_schema"]({"trustedrouter_api_key": "test-key"})["trustedrouter_model"] == "deepseek/deepseek-v4-flash"
    entry = SimpleNamespace(
        data={"provider": "TrustedRouter", "trustedrouter_api_key": "test-key"},
        options={"trustedrouter_model": "z-ai/glm-5.2"},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["trustedrouter_model"] == "z-ai/glm-5.2"


def test_trustedrouter_validation_checks_the_key_endpoint(monkeypatch):
    calls = []

    class Response:
        status = 401

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def text(self):
            return "Invalid API key"

    class Session:
        def get(self, url, *, headers, timeout):
            calls.append((url, headers["Authorization"], headers["X-Title"]))
            return Response()

    monkeypatch.setattr(sys.modules[ProviderValidator.__module__], "async_get_clientsession", lambda hass: Session())
    error = asyncio.run(ProviderValidator(None).validate_trustedrouter("bad-key"))
    assert error == "401 Invalid API key"
    assert calls == [("https://api.trustedrouter.com/v1/key", "Bearer bad-key", "AI Automation Suggester")]


def test_martllm_setup_and_options_preserve_custom_models():
    setup = asyncio.run(AIAutomationConfigFlow().async_step_user({"provider": "MartLLM"}))
    assert setup["data_schema"]({"martllm_api_key": "test-key"})["martllm_model"] == "deepseek/deepseek-v4-flash"
    entry = SimpleNamespace(
        data={"provider": "MartLLM", "martllm_api_key": "test-key"},
        options={"martllm_model": "z-ai/glm-5", "martllm_temperature": 0.4},
    )
    flow = AIAutomationOptionsFlowHandler(entry)
    form = asyncio.run(flow.async_step_init())
    result = asyncio.run(flow.async_step_init(form["data_schema"]({})))
    assert result["data"]["martllm_model"] == "z-ai/glm-5"
    assert result["data"]["martllm_temperature"] == 0.4


@pytest.mark.parametrize("status,expected", [(200, None), (401, "401 Invalid API key")])
def test_martllm_validation_checks_balance_not_public_model_list(monkeypatch, status, expected):
    calls = []

    class Response:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def text(self):
            return "Invalid API key"

    class Session:
        def get(self, url, *, headers, timeout):
            calls.append((url, headers["Authorization"]))
            response = Response()
            response.status = status
            return response

    monkeypatch.setattr(sys.modules[ProviderValidator.__module__], "async_get_clientsession", lambda hass: Session())
    assert asyncio.run(ProviderValidator(None).validate_martllm("test-key", "custom-model")) == expected
    assert calls == [("https://api.martllm.com/v1/balance", "Bearer test-key")]


def test_all_provider_forms_have_setup_and_options_translation_keys():
    integration = Path(__file__).resolve().parents[1] / "custom_components" / "ai_automation_suggester"
    for path in (integration / "strings.json", integration / "translations" / "en.json"):
        content = json.loads(path.read_text(encoding="utf-8"))
        for name in ("worldrouter", "atlara", "hopscotch", "saettaai", "rapidmlx", "trustedrouter", "martllm"):
            form = content["config"]["step"][name]["data"]
            assert f"{name}_model" in form
            assert f"{name}_temperature" in form
            assert "max_input_tokens" in form
            assert "max_output_tokens" in form
            assert f"{name}_model" in content["options"]["step"]["init"]["data"]
