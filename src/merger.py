from __future__ import annotations

from collections import defaultdict
from statistics import mean
from typing import Any

from src.matcher import record_key
from src.models import Match, SourceRecord
from src.normalizer import normalize_country, normalize_text

STATE_TO_REGION = {
    "CA": "California",
    "NY": "New York",
    "WA": "Washington",
    "TX": "Texas",
    "MA": "Massachusetts",
}
STATE_NAMES = {value.lower(): key for key, value in STATE_TO_REGION.items()}


def merge_profiles(records: list[SourceRecord], matches: list[Match]) -> list[dict[str, Any]]:
    parent = {record_key(record): record_key(record) for record in records}
    by_key = {record_key(record): record for record in records}

    for match in matches:
        _union(parent, match.left_key, match.right_key)

    groups: dict[str, list[SourceRecord]] = defaultdict(list)
    for key, profile in by_key.items():
        groups[_find(parent, key)].append(profile)

    merged = [_merge_group(group) for group in groups.values()]
    merged.sort(key=lambda item: item["candidate_id"])
    return merged


def _merge_group(group: list[SourceRecord]) -> dict[str, Any]:
    emails = _collect(group, "emails")
    phones = _collect(group, "phones")
    skills = _collect_skills(group)
    links = _merge_links(group)
    location = _merge_location(group)
    experience = _merge_objects(group, "experience")
    education = _merge_objects(group, "education")
    years = _first_number(group, "years_experience")
    candidate_id = _candidate_id(group, emails, phones)
    provenance = _build_provenance(group)

    canonical = {
        "candidate_id": candidate_id,
        "full_name": _first_text(group, "full_name"),
        "emails": emails,
        "phones": phones,
        "location": location,
        "links": links,
        "headline": _first_text(group, "headline") or None,
        "years_experience": years,
        "skills": skills,
        "experience": experience,
        "education": education,
        "provenance": provenance,
        "sources": sorted({record.source for record in group}),
    }
    canonical["overall_confidence"] = _overall_confidence(canonical)
    return canonical


def _candidate_id(group: list[SourceRecord], emails: list[str], phones: list[str]) -> str:
    if emails:
        return f"candidate:{emails[0]}"
    if phones:
        return f"candidate:{phones[0]}"
    first = group[0]
    return f"candidate:{first.source}:{first.source_id}"


def _collect(group: list[SourceRecord], field: str) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for record in group:
        for value in record.data.get(field, []) or []:
            text = normalize_text(value)
            if not text:
                continue
            key = text.lower()
            if key not in seen:
                seen.add(key)
                values.append(text if field != "emails" else text.lower())
    return values


def _collect_skills(group: list[SourceRecord]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for record in group:
        for skill in record.data.get("skills", []):
            key = normalize_text(skill).lower()
            if not key:
                continue
            bucket = buckets.setdefault(key, {"name": normalize_text(skill), "confidence": 0.0, "sources": []})
            bucket["confidence"] = max(bucket["confidence"], 0.6 + 0.1 * len(record.data.get("skills", [])))
            bucket["sources"].append({"source": record.source, "source_id": record.source_id, "field": "skills", "method": "normalized"})
    for bucket in buckets.values():
        bucket["confidence"] = round(min(bucket["confidence"], 0.99), 2)
        bucket["sources"] = _dedupe_sources(bucket["sources"])
    return sorted(buckets.values(), key=lambda item: item["name"].lower())


def _merge_links(group: list[SourceRecord]) -> dict[str, Any]:
    merged = {"linkedin": None, "github": None, "portfolio": None, "other": []}
    other: list[str] = []
    for record in group:
        links = record.data.get("links", {}) or {}
        for key in ("linkedin", "github", "portfolio"):
            if not merged[key] and links.get(key):
                merged[key] = links.get(key)
        for value in links.get("other", []) or []:
            text = normalize_text(value)
            if text and text.lower() not in {item.lower() for item in other}:
                other.append(text)
    merged["other"] = other
    return merged


def _merge_location(group: list[SourceRecord]) -> dict[str, Any]:
    city = None
    region = None
    country = None
    for record in group:
        location = record.data.get("location") or {}
        if isinstance(location, dict):
            city = city or location.get("city")
            region = region or location.get("region")
            country = country or location.get("country")
    if region and isinstance(region, str) and region.lower() in STATE_NAMES:
        country_code = "US"
    elif region and isinstance(region, str) and region.upper() in STATE_TO_REGION:
        country_code = "US"
        region = STATE_TO_REGION[region.upper()]
    else:
        country_code = normalize_country(country or region or "")
        if country_code and len(country_code) == 2:
            pass
    if city and region:
        trimmed = city.replace(f" {region}", "").replace(f", {region}", "").strip()
        if trimmed != city:
            city = trimmed
    if city and isinstance(city, str):
        for abbrev, full in STATE_TO_REGION.items():
            if city.endswith(f" {abbrev}"):
                city = city[: -(len(abbrev) + 1)]
                region = region or full
                country_code = country_code or "US"
            elif city.endswith(f" {full}"):
                city = city[: -(len(full) + 1)]
                region = region or full
                country_code = country_code or "US"
    return {"city": city, "region": region, "country": country_code}


def _merge_objects(group: list[SourceRecord], field: str) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for record in group:
        for item in record.data.get(field, []) or []:
            if not isinstance(item, dict):
                continue
            normalized = tuple(sorted((key, _freeze(value)) for key, value in item.items()))
            if normalized in seen:
                continue
            seen.add(normalized)
            merged.append(item)
    return merged


def _first_text(group: list[SourceRecord], field: str) -> str:
    for record in group:
        value = normalize_text(record.data.get(field, ""))
        if value:
            return value
    return ""


def _first_number(group: list[SourceRecord], field: str) -> float | None:
    for record in group:
        value = record.data.get(field)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _build_provenance(group: list[SourceRecord]) -> list[dict[str, Any]]:
    provenance: list[dict[str, Any]] = []
    for record in group:
        for field, value in record.data.items():
            if value in (None, "", [], {}):
                continue
            provenance.append({"field": field, "source": record.source, "source_id": record.source_id, "method": "normalized"})
    return _dedupe_sources(provenance)


def _overall_confidence(profile: dict[str, Any]) -> float:
    core_fields = ["full_name", "emails", "phones", "location", "headline", "skills", "experience", "education"]
    present = 0
    for field in core_fields:
        value = profile.get(field)
        if isinstance(value, list):
            if value:
                present += 1
        elif isinstance(value, dict):
            if any(v not in (None, "", [], {}) for v in value.values()):
                present += 1
        elif value not in (None, "", []):
            present += 1
    completeness = present / len(core_fields)
    source_diversity = min(len(profile.get("sources", [])), 4) / 4
    skill_support = mean([item.get("confidence", 0.5) for item in profile.get("skills", [])]) if profile.get("skills") else 0.5
    identifier_strength = 0.35 if profile.get("emails") or profile.get("phones") else 0.15
    score = 0.25 + completeness * 0.4 + source_diversity * 0.15 + skill_support * 0.15 + identifier_strength * 0.05
    return round(min(score, 1.0), 2)


def _dedupe_sources(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple] = set()
    output: list[dict[str, Any]] = []
    for item in items:
        key = tuple(sorted(item.items()))
        if key not in seen:
            seen.add(key)
            output.append(item)
    return output


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return tuple(sorted((key, _freeze(val)) for key, val in value.items()))
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _find(parent: dict[str, str], key: str) -> str:
    while parent[key] != key:
        parent[key] = parent[parent[key]]
        key = parent[key]
    return key


def _union(parent: dict[str, str], left: str, right: str) -> None:
    left_root = _find(parent, left)
    right_root = _find(parent, right)
    if left_root != right_root:
        parent[right_root] = left_root
