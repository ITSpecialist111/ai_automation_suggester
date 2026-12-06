"""Tests for integration action response support and Home Assistant 2026.12 LLM tools."""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from homeassistant.core import ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.llm import LLM_API_ASSIST, LLM_API_HOME_ASSISTANT, ToolInput, ToolResult

from custom_components.ai_automation_suggester import llm as llm_module
from custom_components.ai_automation_suggester.const import DOMAIN
from custom_components.ai_automation_suggester.coordinator import AIAutomationCoordinator
from custom_components.ai_automation_suggester.store import async_get_suggestion_store


def _load_integration_init():
    init_path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "ai_automation_suggester"
        / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location(
        "custom_components.ai_automation_suggester",
        init_path,
        submodule_search_locations=[str(init_path.parent)],
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


async_setup = _load_integration_init().async_setup


def _make_hass_for_setup():
    registered = {}

    class Services:
        def async_register(self, domain, service, handler, schema=None, supports_response=None):
            registered[(domain, service)] = {
                "handler": handler,
                "schema": schema,
                "supports_response": supports_response,
            }

    hass = SimpleNamespace(
        data={},
        services=Services(),
        http=SimpleNamespace(register_view=lambda view: None),
        session=None,
        states=SimpleNamespace(async_entity_ids=lambda *args: [], get=lambda eid: None),
    )
    return hass, registered


def _make_stub_coordinator(hass, entry_id="entry-1"):
    entry = SimpleNamespace(
        entry_id=entry_id,
        title="AI Automation Suggester (OpenAI)",
        data={"provider": "OpenAI", "openai_api_key": "sk-secret-key-12345"},
        options={},
    )
    coordinator = AIAutomationCoordinator(hass, entry)
    return coordinator


def test_generate_suggestions_registers_optional_response_and_returns_payload():
    hass, registered = _make_hass_for_setup()
    assert asyncio.run(async_setup(hass, {})) is True

    service_info = registered[(DOMAIN, "generate_suggestions")]
    assert service_info["supports_response"] == SupportsResponse.OPTIONAL

    coordinator = _make_stub_coordinator(hass)
    hass.data[DOMAIN]["entry-1"] = coordinator

    async def fake_generate(**kwargs):
        coordinator.data = {
            "provider": "OpenAI",
            "model": "gpt-5.4-mini",
            "suggestion_count": 1,
            "entities_processed": ["light.kitchen", "sensor.motion"],
            "suggestion": {"id": "sug-1", "title": "Motion lights", "yamlCode": "triggers: []"},
            "suggestion_history": [
                {"id": "sug-1", "title": "Motion lights", "yamlCode": "triggers: []"}
            ],
            "warnings": [],
            "request_succeeded": True,
        }

    coordinator.async_generate_suggestions = fake_generate
    handler = service_info["handler"]

    no_response = asyncio.run(handler(ServiceCall({"all_entities": True}, return_response=False)))
    assert no_response is None

    with_response = asyncio.run(handler(ServiceCall({"all_entities": True}, return_response=True)))
    assert with_response == {
        "provider": "OpenAI",
        "model": "gpt-5.4-mini",
        "suggestion_count": 1,
        "history_count": 1,
        "entities_processed_count": 2,
        "latest_suggestion": {"id": "sug-1", "title": "Motion lights", "yamlCode": "triggers: []"},
        "suggestions": [{"id": "sug-1", "title": "Motion lights", "yamlCode": "triggers: []"}],
        "warnings": [],
    }


def test_ha_2026_12_llm_tools_contract_and_execution():
    hass, _ = _make_hass_for_setup()
    # Returns None when no provider entry is loaded yet.
    assert llm_module.async_get_tools(hass, SimpleNamespace(), LLM_API_HOME_ASSISTANT) is None

    coordinator = _make_stub_coordinator(hass)
    hass.data.setdefault(DOMAIN, {})["entry-1"] = coordinator

    # Never exposes admin automation tools on the device-control Assist API.
    assert llm_module.async_get_tools(hass, SimpleNamespace(), LLM_API_ASSIST) is None

    llm_tools = llm_module.async_get_tools(hass, SimpleNamespace(), LLM_API_HOME_ASSISTANT)
    assert llm_tools is not None
    assert llm_tools.prompt and "review-only" in llm_tools.prompt
    assert len(llm_tools.tools) == 3

    for tool in llm_tools.tools:
        assert tool.name.startswith(f"{DOMAIN}__")
        assert tool.integration == DOMAIN
        assert tool.title
        assert tool.annotations is not None
        assert tool.annotations.destructive is False

    by_name = {tool.name: tool for tool in llm_tools.tools}
    list_tool = by_name[f"{DOMAIN}__list_suggestions"]
    generate_tool = by_name[f"{DOMAIN}__generate_suggestions"]
    update_tool = by_name[f"{DOMAIN}__update_suggestion_status"]

    assert list_tool.annotations.read_only is True
    assert list_tool.annotations.open_world is False
    assert generate_tool.annotations.open_world is True
    assert update_tool.annotations.idempotent is True

    store = async_get_suggestion_store(hass)
    stored = asyncio.run(
        store.async_add_suggestions(
            [
                {
                    "id": "sug-a",
                    "title": "Porch dusk light",
                    "description": "Turn on porch light at sunset.",
                    "yamlCode": "triggers: []\nactions: []",
                    "status": "new",
                    "provider": "OpenAI",
                    "model": "gpt-5.4-mini",
                    "created_at": "2026-12-06T10:00:00",
                    "entities_used": ["light.porch"],
                    "services_used": ["light.turn_on"],
                    "confidence": 0.9,
                    "warnings": [],
                }
            ],
            retention=10,
        )
    )
    sug_id = stored[0]["id"]

    listed = asyncio.run(
        list_tool.async_call(hass, ToolInput(list_tool.name, {"status": "new"}), SimpleNamespace())
    )
    assert isinstance(listed, ToolResult)
    assert listed.error is False
    assert listed.data["total_matching"] == 1
    assert listed.data["suggestions"][0]["title"] == "Porch dusk light"

    updated = asyncio.run(
        update_tool.async_call(
            hass,
            ToolInput(update_tool.name, {"suggestion_id": sug_id, "status": "accepted"}),
            SimpleNamespace(),
        )
    )
    assert updated.error is False
    assert updated.data["suggestion"]["status"] == "accepted"

    missing = asyncio.run(
        update_tool.async_call(
            hass,
            ToolInput(update_tool.name, {"suggestion_id": "missing-id", "status": "dismissed"}),
            SimpleNamespace(),
        )
    )
    assert missing.error is True

    async def fail_with_secret(**kwargs):
        raise RuntimeError("Invalid key Bearer sk-live-super-secret-value")

    coordinator.async_generate_suggestions = fail_with_secret
    failed_gen = asyncio.run(
        generate_tool.async_call(
            hass,
            ToolInput(generate_tool.name, {"entity_limit": 25}),
            SimpleNamespace(),
        )
    )
    assert failed_gen.error is True
    assert "sk-live-super-secret-value" not in failed_gen.data["error"]


def test_update_suggestion_service_raises_when_missing():
    hass, registered = _make_hass_for_setup()
    asyncio.run(async_setup(hass, {}))
    update_handler = registered[(DOMAIN, "update_suggestion")]["handler"]

    with pytest.raises(ServiceValidationError, match="Suggestion not found"):
        asyncio.run(update_handler(ServiceCall({"suggestion_id": "nope", "status": "accepted"})))
