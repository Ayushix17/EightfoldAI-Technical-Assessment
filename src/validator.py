from __future__ import annotations

from typing import Any


CANONICAL_REQUIRED = ["candidate_id", "full_name", "emails", "phones", "location", "links", "skills", "provenance", "overall_confidence"]


def validate_canonical_records(records: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    for index, record in enumerate(records):
        candidate_id = record.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id:
            errors.append(f"record {index}: missing candidate_id")
        elif candidate_id in seen_ids:
            errors.append(f"record {index}: duplicate candidate_id {candidate_id}")
        seen_ids.add(candidate_id)

        full_name = record.get("full_name")
        if not isinstance(full_name, str) or not full_name:
            errors.append(f"record {index}: missing full_name")

        for field in ("emails", "phones", "skills", "experience", "education", "provenance", "sources"):
            if field in record and not isinstance(record.get(field), list):
                errors.append(f"record {index}: {field} must be a list")

        for field in ("location", "links"):
            if field in record and not isinstance(record.get(field), dict):
                errors.append(f"record {index}: {field} must be an object")

        confidence = record.get("overall_confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            errors.append(f"record {index}: overall_confidence must be between 0 and 1")
    return errors


def validate_projected_records(records: list[dict[str, Any]], spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    field_specs = {field["path"]: field for field in spec.get("fields", [])}
    for index, record in enumerate(records):
        for path, field_spec in field_specs.items():
            if field_spec.get("required") and path not in record:
                errors.append(f"record {index}: missing required field {path}")
                continue
            if path not in record:
                continue
            value = record.get(path)
            if not _matches_type(value, field_spec.get("type", "string")):
                errors.append(f"record {index}: field {path} does not match type {field_spec.get('type')}")
        if spec.get("include_confidence", True):
            confidence = record.get("overall_confidence")
            if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
                errors.append(f"record {index}: overall_confidence must be between 0 and 1")
    return errors


def _matches_type(value: Any, type_name: str) -> bool:
    if value is None:
        return True
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "number":
        return isinstance(value, (int, float))
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "object":
        return isinstance(value, dict)
    if type_name.endswith("[]"):
        return isinstance(value, list)
    return True
