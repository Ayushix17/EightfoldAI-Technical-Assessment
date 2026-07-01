from __future__ import annotations

from difflib import SequenceMatcher

from src.models import Match, SourceRecord


def find_matches(records: list[SourceRecord], threshold: float) -> list[Match]:
    matches: list[Match] = []
    for index, left in enumerate(records):
        for right in records[index + 1 :]:
            if left.source == right.source:
                continue
            score, reasons = score_pair(left, right)
            if score >= threshold:
                matches.append(Match(left_key=record_key(left), right_key=record_key(right), score=score, reasons=reasons))
    return matches


def score_pair(left: SourceRecord, right: SourceRecord) -> tuple[float, list[str]]:
    score = 0.0
    reasons: list[str] = []

    if overlap(left.data.get("emails", []), right.data.get("emails", [])):
        score += 0.85
        reasons.append("email")
    if overlap(left.data.get("phones", []), right.data.get("phones", [])):
        score += 0.55
        reasons.append("phone")

    name_score = _similarity(left.data.get("full_name", "").lower(), right.data.get("full_name", "").lower())
    score += 0.1 * name_score
    if name_score >= 0.85:
        reasons.append("name")

    skill_overlap = _jaccard(set(left.data.get("skills", [])), set(right.data.get("skills", [])))
    score += 0.05 * skill_overlap
    if skill_overlap >= 0.4:
        reasons.append("skills")

    if left.data.get("location") and right.data.get("location") and left.data.get("location") == right.data.get("location"):
        score += 0.03
        reasons.append("location")

    return min(score, 1.0), reasons


def record_key(record: SourceRecord) -> str:
    return f"{record.source}:{record.source_id}"


def overlap(left: list[str], right: list[str]) -> bool:
    return bool(set(left) & set(right))


def _similarity(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)
