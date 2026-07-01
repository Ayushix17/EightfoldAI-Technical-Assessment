import json
from pathlib import Path

from src.models import SourceRecord


def parse_json(path: str | Path) -> list[SourceRecord]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        data = data.get("profiles") or data.get("items") or [data]
    records: list[SourceRecord] = []
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            continue
        raw_id = item.get("profile_id") or item.get("id") or item.get("url") or f"item-{index}"
        source_id = raw_id if isinstance(raw_id, str) else f"item-{index}"
        data_item = {
            "full_name": (item.get("name") or item.get("full_name") or "").strip(),
            "emails": _as_list(item.get("email") or item.get("emails")),
            "phones": _as_list(item.get("phone") or item.get("phones")),
            "title": (item.get("headline") or item.get("title") or "").strip(),
            "company": (item.get("company") or "").strip(),
            "headline": (item.get("headline") or "").strip(),
            "location": _location_value(item.get("location")),
            "skills": _as_list(item.get("skills")),
            "links": {
                "linkedin": _first_nonempty(item.get("linkedin_url"), item.get("linkedin"), item.get("profile_url"), item.get("url")),
                "github": _first_nonempty(item.get("github_url"), item.get("github")),
                "portfolio": _first_nonempty(item.get("portfolio_url"), item.get("portfolio")),
                "other": _as_list(item.get("other_links")),
            },
            "experience": _as_list(item.get("experience")),
            "education": _as_list(item.get("education")),
            "years_experience": _parse_number(item.get("years_experience")),
        }
        records.append(SourceRecord(source="linkedin_json", source_id=source_id, kind="structured", data=data_item, raw=dict(item)))
    return records


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    text = str(value).strip()
    return [text] if text else []


def _location_value(value):
    if isinstance(value, dict):
        return value
    return str(value or "").strip()


def _first_nonempty(*values) -> str:
    for value in values:
        text = str(value or "").strip()
        if text:
            return text
    return ""


def _parse_number(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
