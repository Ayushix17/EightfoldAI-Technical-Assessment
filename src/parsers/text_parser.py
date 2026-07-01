import re
from pathlib import Path

from src.models import SourceRecord


EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_PATTERN = re.compile(r"\+?\d[\d\s().-]{7,}\d")


def parse_text(path: str | Path) -> list[SourceRecord]:
    text = Path(path).read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    email = _first_match(EMAIL_PATTERN, text)
    phone = _first_match(PHONE_PATTERN, text)

    data = {
        "full_name": lines[0] if lines else "",
        "emails": [email] if email else [],
        "phones": [phone] if phone else [],
        "title": lines[1] if len(lines) > 1 else "",
        "company": "",
        "headline": lines[1] if len(lines) > 1 else "",
        "location": _value_after_label(lines, "Location"),
        "skills": _skills(lines),
        "links": {"linkedin": "", "github": "", "portfolio": "", "other": []},
        "experience": [],
        "education": [],
        "years_experience": None,
    }

    return [SourceRecord(source="resume_txt", source_id=Path(path).stem, kind="unstructured", data=data, raw={"text": text})]


def _first_match(pattern: re.Pattern[str], text: str) -> str:
    match = pattern.search(text)
    return match.group(0).strip() if match else ""


def _value_after_label(lines: list[str], label: str) -> str:
    prefix = f"{label}:"
    for line in lines:
        if line.lower().startswith(prefix.lower()):
            return line.split(":", 1)[1].strip()
    return ""


def _skills(lines: list[str]) -> list[str]:
    value = _value_after_label(lines, "Skills")
    return [skill.strip() for skill in value.split(",") if skill.strip()]
