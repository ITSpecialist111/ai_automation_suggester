"""Suggestion parsing and formatting helpers."""

from __future__ import annotations

import json
import math
import re
import textwrap
from datetime import datetime
from typing import Any
from uuid import uuid4

import yaml

YAML_RE = re.compile(r"```(?:yaml|yml)\s*([\s\S]+?)\s*```", flags=re.IGNORECASE)
JSON_RE = re.compile(r"```json\s*([\s\S]+?)\s*```", flags=re.IGNORECASE)
JSON_ESCAPE_RE = re.compile(r"\\(u[0-9a-fA-F]{4}|.)", flags=re.DOTALL)
VALID_JSON_ESCAPES = frozenset('"\\/bfnrt')
STRING_FIELDS_AFTER_YAML = "entities_used|automation_ids_used|confidence|warnings"
PARSE_REPAIR_WARNING = "The provider returned malformed JSON; suggestions were parsed best-effort."
TRUNCATION_WARNING = "The provider reported a length finish reason; the suggestion may be truncated."
TRUNCATED_STRUCTURED_OUTPUT_DESCRIPTION = (
    "The provider stopped at the Max Output Tokens limit before finishing its structured response. "
    "Increase Max Output Tokens in the integration options (for example to 4096) and try again. "
    "Reasoning and thinking tokens count toward this limit on many models."
)
# Providers report output-limit stops with different keys and casing, for
# example OpenAI "length", Anthropic "max_tokens", Gemini "MAX_TOKENS", and
# Ollama done_reason "length".
TRUNCATION_REASON_KEYS = ("finish_reason", "native_finish_reason", "stop_reason", "done_reason")
TRUNCATION_REASONS = frozenset(
    {"length", "max_tokens", "max_output_tokens", "model_length", "model_context_window_exceeded"}
)
ENTITY_ID_RE = re.compile(r"(?<![a-z0-9_])([a-z0-9_]+\.[a-z0-9_]+)(?![a-z0-9_])", re.IGNORECASE)
TEMPLATE_ENTITY_CALL_RE = re.compile(
    r"(?:states|is_state|is_state_attr|state_attr|has_value|entity_name|state_translated)"
    r"\s*\(\s*['\"]([a-z0-9_]+\.[a-z0-9_]+)['\"]",
    re.IGNORECASE,
)
TEMPLATE_STATE_OBJ_RE = re.compile(
    r"\bstates\.([a-z0-9_]+\.[a-z0-9_]+)(?![a-z0-9_])",
    re.IGNORECASE,
)
SERVICE_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$", re.IGNORECASE)
ENTITY_REFERENCE_KEYS = {"entity_id", "entity_ids"}
SERVICE_REFERENCE_KEYS = {"service", "action"}


STRUCTURED_OUTPUT_INSTRUCTIONS = """
Return a JSON object with this shape and no surrounding Markdown:
{
  "suggestions": [
    {
      "title": "Short automation title",
      "description": "Why this automation is useful and how it works",
      "yaml": "Home Assistant automation YAML",
      "entities_used": ["domain.entity_id"],
      "automation_ids_used": [],
      "script_ids_used": [],
      "confidence": 0.0,
      "warnings": []
    }
  ]
}
Only reference entity_ids present in the prompt. Keep suggestions review-only;
do not claim that automations have been created or changed.
"""


def response_was_truncated(response_metadata: dict[str, Any] | None) -> bool:
    """Return True when provider metadata reports an output-limit stop."""

    if not response_metadata:
        return False
    for key in TRUNCATION_REASON_KEYS:
        reason = response_metadata.get(key)
        if isinstance(reason, str) and reason.strip().lower() in TRUNCATION_REASONS:
            return True
    details = response_metadata.get("incomplete_details")
    if isinstance(details, dict):
        reason = details.get("reason")
        return isinstance(reason, str) and reason.strip().lower() in TRUNCATION_REASONS
    return False


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _unique_strings(values: list[Any]) -> list[str]:
    """Return non-empty strings in their original order without duplicates."""

    return list(dict.fromkeys(str(value).strip() for value in values if str(value).strip()))


def _template_entity_ids(value: str) -> list[str]:
    return [
        *TEMPLATE_ENTITY_CALL_RE.findall(value),
        *TEMPLATE_STATE_OBJ_RE.findall(value),
    ]


def _entity_ids_from_value(value: Any, visited: set[int] | None = None) -> list[str]:
    """Extract entity IDs from a scalar or nested entity target value."""

    seen = visited if visited is not None else set()
    if isinstance(value, (list, tuple, set)):
        obj_id = id(value)
        if obj_id in seen:
            return []
        seen.add(obj_id)
        return [entity_id for item in value for entity_id in _entity_ids_from_value(item, seen)]
    if isinstance(value, str):
        if "{{" in value or "{%" in value:
            return _template_entity_ids(value)
        return ENTITY_ID_RE.findall(value)
    return []


def _yaml_references(parsed: Any) -> tuple[list[str], list[str]]:
    """Extract entity and service references from parsed automation YAML."""

    entity_ids: list[str] = []
    services: list[str] = []
    visited: set[int] = set()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            obj_id = id(value)
            if obj_id in visited:
                return
            visited.add(obj_id)
            for raw_key, child in value.items():
                key = str(raw_key)
                if key in ENTITY_REFERENCE_KEYS:
                    entity_ids.extend(_entity_ids_from_value(child))
                if key in SERVICE_REFERENCE_KEYS and isinstance(child, str):
                    service = child.strip()
                    # ``action`` may also contain a nested action list; only a
                    # domain.service scalar is a service reference.
                    if SERVICE_RE.fullmatch(service):
                        services.append(service)
                walk(child)
        elif isinstance(value, list):
            obj_id = id(value)
            if obj_id in visited:
                return
            visited.add(obj_id)
            for child in value:
                walk(child)
        elif isinstance(value, str) and ("{{" in value or "{%" in value):
            entity_ids.extend(_template_entity_ids(value))

    walk(parsed)
    return _unique_strings(entity_ids), _unique_strings(services)


def _repair_json_escapes(text: str) -> str:
    """Repair backslash escapes that JSON rejects but models commonly emit.

    An escaped single quote becomes a quote. Other invalid escapes, such as a
    YAML ``\\xED`` escape copied from a double-quoted scalar, keep their
    backslash literally so YAML can still interpret them.
    """

    def repair(match: re.Match[str]) -> str:
        escaped = match.group(1)
        if escaped in VALID_JSON_ESCAPES or len(escaped) == 5:
            return match.group(0)
        if escaped == "'":
            return "'"
        return "\\\\" + escaped

    return JSON_ESCAPE_RE.sub(repair, text)


def _json_loads_tolerant(text: str) -> Any:
    """Decode JSON, retrying with repairs for common model string defects."""

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # strict=False also accepts literal newlines and tabs inside strings.
        return json.loads(_repair_json_escapes(text), strict=False)


def _try_json_loads(raw_response: str) -> dict | list | None:
    """Try to decode model output as JSON, including fenced JSON."""

    text = raw_response.strip()
    fenced = JSON_RE.search(text)
    if fenced:
        text = fenced.group(1).strip()

    try:
        return _json_loads_tolerant(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return _json_loads_tolerant(text[start : end + 1])
            except json.JSONDecodeError:
                return None
    return None


def _decode_jsonish_string(value: str) -> str:
    """Decode a JSON string fragment when possible."""

    try:
        return str(_json_loads_tolerant(f'"{value}"'))
    except json.JSONDecodeError:
        return value.replace('\\"', '"').replace("\\n", "\n").strip()


def _extract_string_field(segment: str, field: str) -> str | None:
    match = re.search(rf'"{re.escape(field)}"\s*:\s*"((?:\\.|[^"\\])*)"', segment)
    return _decode_jsonish_string(match.group(1)).strip() if match else None


def _extract_array_field(segment: str, field: str) -> list:
    match = re.search(rf'"{re.escape(field)}"\s*:\s*(\[[\s\S]*?\])', segment)
    if not match:
        return []
    try:
        value = json.loads(match.group(1))
    except json.JSONDecodeError:
        return []
    return value if isinstance(value, list) else []


def _extract_number_field(segment: str, field: str) -> float | None:
    match = re.search(rf'"{re.escape(field)}"\s*:\s*(-?\d+(?:\.\d+)?)', segment)
    return float(match.group(1)) if match else None


def _extract_yaml_field(segment: str) -> str | None:
    malformed = re.search(
        rf'"yaml"\s*:\s*""\s*\r?\n(?P<yaml>[\s\S]*?)\r?\n\s*""\s*,?\s*(?=\r?\n\s*"(?:{STRING_FIELDS_AFTER_YAML})"|\r?\n\s*\}})',
        segment,
    )
    if malformed:
        return textwrap.dedent(malformed.group("yaml")).strip() or None

    valid = re.search(r'"yaml"\s*:\s*"((?:\\.|[^"\\])*)"', segment)
    if valid:
        return _decode_jsonish_string(valid.group(1)).strip() or None
    return None


def _try_loose_structured_items(raw_response: str) -> list[dict[str, Any]]:
    """Extract suggestions from malformed JSON-like provider responses."""

    if '"suggestions"' not in raw_response and '"title"' not in raw_response:
        return []

    title_matches = list(re.finditer(r'"title"\s*:', raw_response))
    items: list[dict[str, Any]] = []
    for index, match in enumerate(title_matches):
        start = raw_response.rfind("{", 0, match.start())
        if start == -1:
            start = match.start()
        end = title_matches[index + 1].start() if index + 1 < len(title_matches) else len(raw_response)
        segment = raw_response[start:end]

        title = _extract_string_field(segment, "title")
        description = _extract_string_field(segment, "description")
        yaml_code = _extract_yaml_field(segment)
        if not any((title, description, yaml_code)):
            continue

        item: dict[str, Any] = {
            "title": title,
            "description": description,
            "yaml": yaml_code,
            "entities_used": _extract_array_field(segment, "entities_used"),
            "automation_ids_used": _extract_array_field(segment, "automation_ids_used"),
            "script_ids_used": _extract_array_field(segment, "script_ids_used"),
            "warnings": _extract_array_field(segment, "warnings"),
        }
        confidence = _extract_number_field(segment, "confidence")
        if confidence is not None:
            item["confidence"] = confidence
        items.append(item)

    return items


def _inspect_yaml(yaml_code: str | None) -> tuple[list[str], list[str], list[str]]:
    """Validate YAML and return warnings, referenced entities, and services."""

    warnings: list[str] = []
    if not yaml_code:
        warnings.append("No automation YAML was returned.")
        return warnings, [], []
    try:
        parsed = yaml.safe_load(yaml_code)
    except yaml.YAMLError as err:
        warnings.append(f"Returned YAML could not be parsed: {err}")
        return warnings, [], []
    if parsed is None:
        warnings.append("Returned YAML was empty after parsing.")
    elif not isinstance(parsed, (dict, list)):
        warnings.append("Returned YAML parsed to an unexpected scalar value.")
    entity_ids, services = _yaml_references(parsed)
    return warnings, entity_ids, services


def _validate_yaml(yaml_code: str | None) -> list[str]:
    """Return YAML validation warnings for backward-compatible callers."""

    warnings, _, _ = _inspect_yaml(yaml_code)
    return warnings


def _normalise_suggestion(
    item: dict[str, Any],
    *,
    provider: str,
    model: str,
    created_at: datetime,
    entities_processed: list[str],
    inherited_warnings: list[str],
    response_metadata: dict[str, Any],
) -> dict[str, Any]:
    title = str(item.get("title") or "AI automation suggestion").strip()
    description = str(item.get("description") or item.get("shortDescription") or "").strip()
    yaml_code = item.get("yaml") or item.get("yaml_block") or item.get("yamlCode")
    yaml_code = str(yaml_code).strip() if yaml_code else None
    fenced_yaml = YAML_RE.fullmatch(yaml_code) if yaml_code else None
    if fenced_yaml:
        yaml_code = fenced_yaml.group(1).strip()
    warnings = [str(w) for w in inherited_warnings]
    warnings.extend(str(w) for w in _as_list(item.get("warnings")))
    yaml_warnings, yaml_entity_ids, services_used = _inspect_yaml(yaml_code)
    warnings.extend(yaml_warnings)

    declared_entity_ids = _unique_strings(_as_list(item.get("entities_used")))
    entities_used = _unique_strings([*declared_entity_ids, *yaml_entity_ids])
    processed_entities = set(entities_processed)
    for entity_id in entities_used:
        if entity_id not in processed_entities:
            warnings.append(
                f"Referenced entity '{entity_id}' was not in the sampled entity context; verify it before use."
            )

    confidence = None
    raw_confidence = item.get("confidence")
    if raw_confidence is not None and not isinstance(raw_confidence, bool):
        try:
            parsed_confidence = float(raw_confidence)
        except (TypeError, ValueError):
            warnings.append("The provider returned a non-numeric confidence value; it was ignored.")
        else:
            if math.isfinite(parsed_confidence) and 0.0 <= parsed_confidence <= 1.0:
                confidence = parsed_confidence
            else:
                warnings.append("The provider returned confidence outside the 0 to 1 range; it was ignored.")

    if response_was_truncated(response_metadata):
        warnings.append(TRUNCATION_WARNING)
    if response_metadata.get("status") == "incomplete":
        warnings.append("The provider returned an incomplete response.")

    return {
        # IDs and workflow status belong to Home Assistant, not the model.
        "id": str(uuid4()),
        "title": title,
        "shortDescription": description[:180] if description else title,
        "detailedDescription": description,
        "description": description,
        "yamlCode": yaml_code,
        "yaml_block": yaml_code,
        "provider": provider,
        "model": model,
        "status": "new",
        "created_at": created_at.isoformat(),
        "entities_used": entities_used,
        "yaml_entities_used": yaml_entity_ids,
        "services_used": services_used,
        "automation_ids_used": _unique_strings(_as_list(item.get("automation_ids_used"))),
        "script_ids_used": _unique_strings(_as_list(item.get("script_ids_used"))),
        "entities_processed": entities_processed,
        "confidence": confidence,
        "warnings": list(dict.fromkeys(warnings)),
        "response_metadata": dict(response_metadata),
    }


def parse_suggestion_response(
    raw_response: str,
    *,
    provider: str,
    model: str,
    created_at: datetime,
    entities_processed: list[str],
    inherited_warnings: list[str] | None = None,
    response_metadata: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Parse a provider response into stored suggestion dictionaries."""

    inherited = inherited_warnings or []
    metadata = response_metadata or {}
    structured = _try_json_loads(raw_response)
    if isinstance(structured, dict):
        raw_items = structured.get("suggestions")
        if raw_items is None:
            raw_items = [structured]
        elif isinstance(raw_items, dict):
            raw_items = [raw_items]
        elif not isinstance(raw_items, list):
            raw_items = []
        suggestions = [
            _normalise_suggestion(
                item if isinstance(item, dict) else {"description": str(item)},
                provider=provider,
                model=model,
                created_at=created_at,
                entities_processed=entities_processed,
                inherited_warnings=inherited,
                response_metadata=metadata,
            )
            for item in raw_items
        ]
        if suggestions:
            return suggestions
    elif isinstance(structured, list):
        suggestions = [
            _normalise_suggestion(
                item if isinstance(item, dict) else {"description": str(item)},
                provider=provider,
                model=model,
                created_at=created_at,
                entities_processed=entities_processed,
                inherited_warnings=inherited,
                response_metadata=metadata,
            )
            for item in structured
        ]
        if suggestions:
            return suggestions

    loose_items = _try_loose_structured_items(raw_response)
    if loose_items:
        loose_warnings = [*inherited, PARSE_REPAIR_WARNING]
        return [
            _normalise_suggestion(
                item,
                provider=provider,
                model=model,
                created_at=created_at,
                entities_processed=entities_processed,
                inherited_warnings=loose_warnings,
                response_metadata=metadata,
            )
            for item in loose_items
        ]

    yaml_match = YAML_RE.search(raw_response)
    yaml_code = yaml_match.group(1).strip() if yaml_match else None
    if yaml_match:
        description = YAML_RE.sub("", raw_response).strip()
    elif raw_response.lstrip().startswith(("{", "[")) or '"suggestions"' in raw_response:
        if response_was_truncated(metadata):
            description = TRUNCATED_STRUCTURED_OUTPUT_DESCRIPTION
        else:
            description = "The provider returned structured output that could not be parsed. Try regenerating with a lower entity limit or a newer model."
    else:
        description = raw_response.strip()
    return [
        _normalise_suggestion(
            {
                "title": "AI automation suggestion",
                "description": description,
                "yaml": yaml_code,
            },
            provider=provider,
            model=model,
            created_at=created_at,
            entities_processed=entities_processed,
            inherited_warnings=inherited,
            response_metadata=metadata,
        )
    ]


def format_suggestion_notification(suggestion: dict[str, Any]) -> str:
    """Render one suggestion for a Home Assistant notification."""

    parts = [f"## {suggestion.get('title', 'AI automation suggestion')}"]
    description = suggestion.get("description")
    if description:
        parts.append(str(description))
    yaml_code = suggestion.get("yamlCode") or suggestion.get("yaml_block")
    if yaml_code:
        parts.append("```yaml\n" + str(yaml_code).strip() + "\n```")
    warnings = suggestion.get("warnings") or []
    if warnings:
        parts.append("Warnings:\n" + "\n".join(f"- {_format_notification_warning(warning)}" for warning in warnings))
    return "\n\n".join(parts)


def _format_notification_warning(warning: Any) -> str:
    """Return a concise user-facing warning for notifications."""

    text = str(warning)
    if text == PARSE_REPAIR_WARNING:
        return "Provider response needed formatting repair before display. Review the YAML before using it."
    if text == TRUNCATION_WARNING:
        return "The AI response may have been cut off. Review the YAML before using it."
    return text