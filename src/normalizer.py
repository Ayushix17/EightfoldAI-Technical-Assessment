from __future__ import annotations

import re
from typing import Any

from src.models import SourceRecord


ACRONYMS = {"sql", "aws", "gcp", "api", "ml", "ui", "ux", "html", "css", "json", "xml", "llm", "gql"}
STATE_TO_REGION = {
    "CA": "California",
    "NY": "New York",
    "WA": "Washington",
    "TX": "Texas",
    "MA": "Massachusetts",
}
REGION_TO_STATE = {value.lower(): key for key, value in STATE_TO_REGION.items()}
COUNTRY_ALIASES = {
    "united states": "US",
    "united states of america": "US",
    "usa": "US",
    "us": "US",
    "india": "IN",
    "canada": "CA",
    "united kingdom": "GB",
}


def normalize_source_record(record: SourceRecord) -> SourceRecord:
    data = dict(record.data)
    data["full_name"] = normalize_text(data.get("full_name", ""))
    data["emails"] = dedupe_strings([normalize_email(value) for value in data.get("emails", [])])
    data["phones"] = dedupe_strings([normalize_phone(value) for value in data.get("phones", [])])
    data["title"] = normalize_text(data.get("title", ""))
    data["company"] = normalize_text(data.get("company", ""))
    data["headline"] = normalize_text(data.get("headline", ""))
    data["location"] = normalize_location(data.get("location"))
    data["skills"] = dedupe_strings([normalize_skill(value) for value in data.get("skills", [])])
    data["experience"] = [normalize_experience(item) for item in data.get("experience", []) if isinstance(item, dict)]
    data["education"] = [normalize_education(item) for item in data.get("education", []) if isinstance(item, dict)]
    data["links"] = normalize_links(data.get("links", {}))
    data["years_experience"] = normalize_number(data.get("years_experience"))
    return SourceRecord(source=record.source, source_id=record.source_id, kind=record.kind, data=data, raw=record.raw, warnings=list(record.warnings))


def normalize_text(value: Any) -> str:
    text = str(value or "").strip()
    return re.sub(r"\s+", " ", text)


def normalize_email(value: Any) -> str:
    return normalize_text(value).lower()


def normalize_phone(value: Any) -> str:
    text = normalize_text(value)
    digits = re.sub(r"\D", "", text)
    if not digits:
        return ""
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    if len(digits) == 10:
        return f"+1{digits}"
    return f"+{digits}"


def normalize_skill(value: Any) -> str:
    text = normalize_text(value).replace("-", " ")
    if not text:
        return ""
    tokens = [token for token in re.split(r"\s+", text) if token]
    formatted = []
    for token in tokens:
        if token.lower() in ACRONYMS:
            formatted.append(token.upper())
        else:
            formatted.append(token[:1].upper() + token[1:].lower())
    return " ".join(formatted)


def normalize_location(value: Any) -> dict[str, str | None]:
    if isinstance(value, dict):
        city = normalize_text(value.get("city", "")) or None
        region = normalize_text(value.get("region", "")) or None
        country = normalize_country(value.get("country", ""))
        if region and len(region) == 2 and region.upper() in STATE_TO_REGION:
            region = STATE_TO_REGION[region.upper()]
            country = "US"
        elif region and region.lower() in REGION_TO_STATE:
            country = "US"
        return {"city": city, "region": region, "country": country}

    text = normalize_text(value)
    if not text:
        return {"city": None, "region": None, "country": None}

    pieces = [piece.strip() for piece in re.split(r"[,|]", text) if piece.strip()]
    if len(pieces) >= 2:
        city = pieces[0]
        region = pieces[1]
        country = pieces[2] if len(pieces) > 2 else None
    else:
        tokens = text.split()
        city = " ".join(tokens[:-1]) if len(tokens) > 1 else tokens[0]
        region = tokens[-1] if len(tokens) > 1 else None
        country = None

    if region and region.upper() in STATE_TO_REGION:
        country = "US"
        region = STATE_TO_REGION[region.upper()]
    elif region and region.lower() in REGION_TO_STATE:
        country = "US"
    else:
        country = normalize_country(country or region or "")

    return {"city": city or None, "region": region or None, "country": country}


def normalize_country(value: Any) -> str | None:
    text = normalize_text(value)
    if not text:
        return None
    return COUNTRY_ALIASES.get(text.lower(), text.upper() if len(text) == 2 else text)


def normalize_links(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"linkedin": None, "github": None, "portfolio": None, "other": []}
    other = value.get("other", [])
    if isinstance(other, str):
        other = [other]
    return {
        "linkedin": normalize_text(value.get("linkedin", "")) or None,
        "github": normalize_text(value.get("github", "")) or None,
        "portfolio": normalize_text(value.get("portfolio", "")) or None,
        "other": dedupe_strings([normalize_text(item) for item in other]),
    }


def normalize_experience(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "company": normalize_text(item.get("company", "")) or None,
        "title": normalize_text(item.get("title", "")) or None,
        "start": normalize_date(item.get("start")),
        "end": normalize_date(item.get("end")),
        "summary": normalize_text(item.get("summary", "")) or None,
    }


def normalize_education(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "institution": normalize_text(item.get("institution", "")) or None,
        "degree": normalize_text(item.get("degree", "")) or None,
        "field": normalize_text(item.get("field", "")) or None,
        "end_year": normalize_number(item.get("end_year")),
    }


def normalize_date(value: Any) -> str | None:
    text = normalize_text(value)
    if not text:
        return None
    match = re.match(r"^(\d{4})[-/](\d{1,2})", text)
    if match:
        return f"{int(match.group(1)):04d}-{int(match.group(2)):02d}"
    if re.fullmatch(r"\d{4}", text):
        return f"{text}-01"
    return text


def normalize_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def dedupe_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = normalize_text(value)
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            result.append(text)
    return result
