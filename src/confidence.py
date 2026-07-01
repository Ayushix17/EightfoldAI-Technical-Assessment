from __future__ import annotations

from statistics import mean


def skill_confidence(source_count: int, evidence_count: int = 1) -> float:
    score = 0.55 + min(source_count, 4) * 0.12 + min(evidence_count, 3) * 0.04
    return round(min(score, 0.98), 2)


def overall_confidence(profile: dict) -> float:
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
