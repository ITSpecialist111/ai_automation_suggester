"""Lightweight stubs for unit tests without a Home Assistant runtime."""

from __future__ import annotations

import sys
import types
from pathlib import Path


def _install_homeassistant_stubs() -> None:
    homeassistant = types.ModuleType("homeassistant")
    components = types.ModuleType("homeassistant.components")
    components.__path__ = []
    http_component = types.ModuleType("homeassistant.components.http")
    llm_component = types.ModuleType("homeassistant.components.llm")
    persistent_notification = types.ModuleType("homeassistant.components.persistent_notification")
    sensor = types.ModuleType("homeassistant.components.sensor")
    config_entries = types.ModuleType("homeassistant.config_entries")
    const = types.ModuleType("homeassistant.const")
    exceptions = types.ModuleType("homeassistant.exceptions")
    entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
    core = types.ModuleType("homeassistant.core")
    helpers = types.ModuleType("homeassistant.helpers")
    area_registry = types.ModuleType("homeassistant.helpers.area_registry")
    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    entity_registry = types.ModuleType("homeassistant.helpers.entity_registry")
    floor_registry = types.ModuleType("homeassistant.helpers.floor_registry")
    label_registry = types.ModuleType("homeassistant.helpers.label_registry")
    llm_helpers = types.ModuleType("homeassistant.helpers.llm")
    typing_helpers = types.ModuleType("homeassistant.helpers.typing")
    aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
    selector = types.ModuleType("homeassistant.helpers.selector")
    storage = types.ModuleType("homeassistant.helpers.storage")
    update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")

    class HomeAssistant:
        pass

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs):
            pass

        def async_show_form(self, **kwargs):
            return kwargs

        def async_create_entry(self, **kwargs):
            return kwargs

    class DataUpdateCoordinator:
        def __init__(self, hass, logger, *, config_entry=None, name, update_interval=None):
            self.hass = hass
            self.logger = logger
            self.config_entry = config_entry
            self.name = name
            self.update_interval = update_interval
            self.data = None
            self.last_update_success = True

        async def async_request_refresh(self):
            self.data = await self._async_update_data()

        async def async_refresh(self):
            self.data = await self._async_update_data()

    class Store:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, hass, version, key):
            self.data = None

        async def async_load(self):
            return self.data

        async def async_save(self, data):
            self.data = data

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    class SensorEntity:
        pass

    class SensorEntityDescription:
        def __init__(self, key, **kwargs):
            self.key = key
            for name, value in kwargs.items():
                setattr(self, name, value)

    class SensorStateClass:
        MEASUREMENT = "measurement"

    class EntityCategory:
        DIAGNOSTIC = "diagnostic"

    class DeviceInfo(dict):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)

    class ConfigEntryNotReady(Exception):
        pass

    class ServiceValidationError(Exception):
        pass

    class ServiceCall:
        def __init__(self, data=None, *, return_response=False):
            self.data = data or {}
            self.return_response = return_response

    class SupportsResponse:
        NONE = "none"
        ONLY = "only"
        OPTIONAL = "optional"

    class HomeAssistantView:
        def json(self, result, status_code=200):
            return {"result": result, "status_code": status_code}

    class LLMTools:
        def __init__(self, tools, prompt=None):
            self.tools = tools
            self.prompt = prompt

    class ToolAnnotations:
        def __init__(
            self,
            *,
            read_only=False,
            destructive=True,
            idempotent=False,
            open_world=True,
        ):
            self.read_only = read_only
            self.destructive = destructive
            self.idempotent = idempotent
            self.open_world = open_world

    class ToolInput:
        def __init__(self, tool_name, tool_args=None):
            self.tool_name = tool_name
            self.tool_args = tool_args or {}

    class ToolResult:
        def __init__(self, data, error=False):
            self.data = data
            self.error = error

    class Tool:
        name = ""
        title = None
        description = None
        annotations = None
        integration = None
        parameters = None

    http_component.HomeAssistantView = HomeAssistantView
    llm_component.LLMTools = LLMTools
    llm_helpers.LLM_API_ASSIST = "assist"
    llm_helpers.LLM_API_HOME_ASSISTANT = "home_assistant"
    llm_helpers.LLMContext = object
    llm_helpers.Tool = Tool
    llm_helpers.ToolAnnotations = ToolAnnotations
    llm_helpers.ToolInput = ToolInput
    llm_helpers.ToolResult = ToolResult
    typing_helpers.ConfigType = dict
    exceptions.ConfigEntryNotReady = ConfigEntryNotReady
    exceptions.ServiceValidationError = ServiceValidationError
    sensor.SensorEntity = SensorEntity
    sensor.SensorEntityDescription = SensorEntityDescription
    sensor.SensorStateClass = SensorStateClass
    config_entries.ConfigEntry = object
    config_entries.ConfigFlow = ConfigFlow
    config_entries.OptionsFlow = ConfigFlow
    selector.TextSelector = lambda config: str
    selector.TextSelectorConfig = dict
    const.STATE_UNKNOWN = "unknown"
    const.EntityCategory = EntityCategory
    entity_platform.AddEntitiesCallback = object
    device_registry.DeviceInfo = DeviceInfo
    update_coordinator.CoordinatorEntity = CoordinatorEntity
    core.callback = lambda func: func
    core.HomeAssistant = HomeAssistant
    core.ServiceCall = ServiceCall
    core.SupportsResponse = SupportsResponse
    aiohttp_client.async_get_clientsession = lambda hass: hass.session
    update_coordinator.DataUpdateCoordinator = DataUpdateCoordinator
    storage.Store = Store
    area_registry.AreaRegistry = object
    area_registry.async_get = lambda hass: None
    device_registry.DeviceRegistry = object
    device_registry.async_get = lambda hass: None
    entity_registry.EntityRegistry = object
    entity_registry.async_get = lambda hass: None
    floor_registry.FloorRegistry = object
    floor_registry.async_get = lambda hass: None
    label_registry.LabelRegistry = object
    label_registry.async_get = lambda hass: None

    components.http = http_component
    components.llm = llm_component
    components.persistent_notification = persistent_notification
    components.sensor = sensor
    helpers.entity_platform = entity_platform
    helpers.selector = selector
    homeassistant.config_entries = config_entries
    homeassistant.const = const
    homeassistant.exceptions = exceptions
    helpers.area_registry = area_registry
    helpers.device_registry = device_registry
    helpers.entity_registry = entity_registry
    helpers.floor_registry = floor_registry
    helpers.label_registry = label_registry
    helpers.llm = llm_helpers
    helpers.typing = typing_helpers
    homeassistant.components = components
    homeassistant.core = core
    homeassistant.helpers = helpers

    modules = {
        "homeassistant": homeassistant,
        "homeassistant.components": components,
        "homeassistant.components.http": http_component,
        "homeassistant.components.llm": llm_component,
        "homeassistant.components.persistent_notification": persistent_notification,
        "homeassistant.components.sensor": sensor,
        "homeassistant.config_entries": config_entries,
        "homeassistant.const": const,
        "homeassistant.core": core,
        "homeassistant.exceptions": exceptions,
        "homeassistant.helpers": helpers,
        "homeassistant.helpers.area_registry": area_registry,
        "homeassistant.helpers.device_registry": device_registry,
        "homeassistant.helpers.entity_registry": entity_registry,
        "homeassistant.helpers.floor_registry": floor_registry,
        "homeassistant.helpers.label_registry": label_registry,
        "homeassistant.helpers.llm": llm_helpers,
        "homeassistant.helpers.typing": typing_helpers,
        "homeassistant.helpers.aiohttp_client": aiohttp_client,
        "homeassistant.helpers.entity_platform": entity_platform,
        "homeassistant.helpers.selector": selector,
        "homeassistant.helpers.storage": storage,
        "homeassistant.helpers.update_coordinator": update_coordinator,
    }
    for name, module in modules.items():
        sys.modules.setdefault(name, module)


if "homeassistant" not in sys.modules:
    _install_homeassistant_stubs()


PACKAGE_NAME = "custom_components.ai_automation_suggester"
PACKAGE_PATH = Path(__file__).resolve().parents[1] / "custom_components" / "ai_automation_suggester"
custom_components_package = types.ModuleType("custom_components")
custom_components_package.__path__ = [str(PACKAGE_PATH.parent)]
integration_package = types.ModuleType(PACKAGE_NAME)
integration_package.__path__ = [str(PACKAGE_PATH)]
sys.modules.setdefault("custom_components", custom_components_package)
sys.modules.setdefault(PACKAGE_NAME, integration_package)
