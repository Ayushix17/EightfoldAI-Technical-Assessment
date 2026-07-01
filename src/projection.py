from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

CANONICAL_SPECS = {
    "fields": [
        {"path": "candidate_id", "type": "string", "required": True},
        {"path": "full_name", "type": "string", "required": True},
        {"path": "emails", "type": "string[]"},
        {"path": "phones", "type": "string[]"},
        {"path": "location", "type": "object"},
        {"path": "links", "type": "object"},
        {"path": "headline", "type": "string"},
        {"path": "years_experience", "type": "number"},
        {"path": "skills", "type": "object[]"},
        {"path": "experience", "type": "object[]"},
        {"path": "education", "type": "object[]"},
        {"path": "provenance", "type": "object[]"},
    ],
    "include_confidence": True,
    "include_provenance": True,
    "on_missing": "null",
}

_OMIT = object()
ACRONYMS = {"sql", "aws", "gcp", "api", "ml", "ui", "ux", "html", "css", "json", "xml", "llm", "gql"}
COUNTRY_ALIASES = {
    "united states": "US",
    "united states of america": "US",
    "usa": "US",
    "us": "US",
    "india": "IN",
    "canada": "CA",
    "united kingdom": "GB",
}


def load_projection_spec(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        return deepcopy(CANONICAL_SPECS)
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    spec = deepcopy(CANONICAL_SPECS)
    if isinstance(raw, list):
        spec["fields"] = [normalize_field_spec(field) for field in raw]
        return spec
    spec.update(raw)
    spec["fields"] = [normalize_field_spec(field) for field in spec.get("fields", [])]
    return spec


def normalize_field_spec(field: Any) -> dict[str, Any]:
    if isinstance(field, str):
        return {"path": field, "type": "string"}
    if not isinstance(field, dict):
        raise TypeError(f"invalid field spec: {field!r}")
    spec = dict(field)
    if "path" not in spec:
        raise ValueError("field spec missing path")
    spec.setdefault("type", "string")
    return spec


def project_records(records: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
    projected: list[dict[str, Any]] = []
    for record in records:
        item: dict[str, Any] = {}
        for field_spec in spec.get("fields", []):
            output_key = field_spec["path"]
            source_path = field_spec.get("from", output_key)
            value = extract_path(record, source_path)
            value = normalize_projected_value(value, field_spec)
            value = apply_missing_policy(value, field_spec, spec)
            if value is _OMIT:
                continue
            item[output_key] = value
        if spec.get("include_confidence", True):
            item["overall_confidence"] = record.get("overall_confidence")
        if spec.get("include_provenance", True):
            item["provenance"] = record.get("provenance", [])
        projected.append(item)
    return projected


def normalize_projected_value(value: Any, field_spec: dict[str, Any]) -> Any:
    if value is None:
        return None
    normalize = field_spec.get("normalize")
    type_name = field_spec.get("type", "string")
    if normalize == "E164":
        if type_name.endswith("[]") and isinstance(value, list):
            return [normalize_phone(v) for v in value if normalize_phone(v)]
        return normalize_phone(value)
    if normalize == "canonical":
        if isinstance(value, list):
            return [normalize_token(v) for v in value if normalize_token(v)]
        return normalize_token(value)
    if normalize == "country-code":
        return normalize_country(value)
    return value


def apply_missing_policy(value: Any, field_spec: dict[str, Any], spec: dict[str, Any]) -> Any:
    if value not in (None, [], ""):
        return value
    if spec.get("on_missing") == "omit":
        return _OMIT
    if spec.get("on_missing") == "error" and field_spec.get("required"):
        raise ValueError(f"missing required field {field_spec['path']}")
    if field_spec.get("type", "string").endswith("[]"):
        return []
    return None


def extract_path(value: Any, path: str) -> Any:
    tokens = parse_path(path)
    values = [value]
    wildcard = False
    for token in tokens:
        next_values: list[Any] = []
        wildcard = wildcard or token == "*"
        for current in values:
            next_values.extend(step_path(current, token))
        values = next_values
        if not values:
            return [] if wildcard else None
    if len(values) == 1:
        return values[0]
    return values


def parse_path(path: str) -> list[str]:
    parts: list[str] = []
    for segment in path.split("."):
        match = re.fullmatch(r"([^\[]+)(?:\[(.*?)\])?", segment)
        if not match:
            parts.append(segment)
            continue
        parts.append(match.group(1))
        if match.group(2) is not None:
            parts.append(match.group(2))
    return parts


def step_path(value: Any, token: str) -> list[Any]:
    if token == "*":
        if isinstance(value, list):
            return list(value)
        return []
    if isinstance(value, dict):
        if token in value:
            return [value[token]]
        return []
    if isinstance(value, list):
        try:
            index = int(token)
        except ValueError:
            return []
        if 0 <= index < len(value):
            return [value[index]]
    return []


def normalize_phone(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    digits = re.sub(r"\D", "", text)
    if not digits:
        return None
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    if len(digits) == 10:
        return f"+1{digits}"
    return f"+{digits}"


def normalize_token(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    text = text.replace("-", " ")
    tokens = [token for token in re.split(r"\s+", text) if token]
    formatted = []
    for token in tokens:
        if token.lower() in ACRONYMS:
            formatted.append(token.upper())
        else:
            formatted.append(token[:1].upper() + token[1:].lower())
    return " ".join(formatted)


def normalize_country(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    return COUNTRY_ALIASES.get(text.lower(), text.upper() if len(text) == 2 else text)
