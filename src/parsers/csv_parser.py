import csv
from pathlib import Path

from src.models import SourceRecord


def parse_csv(path: str | Path) -> list[SourceRecord]:
    records: list[SourceRecord] = []
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for index, row in enumerate(reader, start=1):
            if not any((value or "").strip() for value in row.values() if value is not None):
                continue
            source_id = (row.get("id") or row.get("candidate_id") or f"row-{index}").strip()
            full_name = " ".join(part for part in [row.get("first_name", ""), row.get("last_name", "")] if part).strip()
            if not full_name:
                full_name = (row.get("name") or row.get("full_name") or "").strip()
            data = {
                "full_name": full_name,
                "emails": _split_values(row.get("email") or row.get("emails")),
                "phones": _split_values(row.get("phone") or row.get("phones")),
                "title": (row.get("title") or row.get("role") or "").strip(),
                "company": (row.get("company") or row.get("employer") or "").strip(),
                "headline": (row.get("headline") or "").strip(),
                "location": (row.get("location") or "").strip(),
                "skills": _split_values(row.get("skills")),
                "links": {
                    "linkedin": _first_nonempty(row.get("linkedin_url"), row.get("linkedin")),
                    "github": _first_nonempty(row.get("github_url"), row.get("github")),
                    "portfolio": _first_nonempty(row.get("portfolio_url"), row.get("portfolio")),
                    "other": _split_values(row.get("other_links")),
                },
                "experience": [],
                "education": [],
                "years_experience": _parse_number(row.get("years_experience")),
            }
            records.append(SourceRecord(source="employees_csv", source_id=source_id, kind="structured", data=data, raw=dict(row)))
    return records


def _split_values(value: str | None) -> list[str]:
    text = (value or "").strip()
    if not text:
        return []
    pieces: list[str] = []
    for chunk in text.replace("|", ";").replace(",", ";").split(";"):
        item = chunk.strip()
        if item:
            pieces.append(item)
    return pieces


def _first_nonempty(*values: str | None) -> str:
    for value in values:
        text = (value or "").strip()
        if text:
            return text
    return ""


def _parse_number(value: str | None) -> float | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None
