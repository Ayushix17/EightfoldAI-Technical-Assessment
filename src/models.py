from dataclasses import dataclass, field
from typing import Any


@dataclass
class SourceRecord:
    source: str
    source_id: str
    kind: str
    data: dict[str, Any] = field(default_factory=dict)
    raw: Any = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class Match:
    left_key: str
    right_key: str
    score: float
    reasons: list[str] = field(default_factory=list)


@dataclass
class CanonicalValue:
    value: Any
    sources: list[dict[str, Any]] = field(default_factory=list)

