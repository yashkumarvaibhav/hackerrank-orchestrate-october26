"""Typed identifiers, timestamps and the observation, link and decision records shared by every stage."""
from __future__ import annotations
from typing import Any
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
import re


Row = dict[str, str]  # one parsed participant CSV row


def timestamp(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


EMAIL = re.compile(r"[\w.!%+\-]+@[\w.\-]+\.[A-Za-z]{2,}")
USER = re.compile(r"\buser_\d+\b", re.I)
HASH = re.compile(r"(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])", re.I)
PHONE = re.compile(r"\+\d[\d ()-]{7,}\d")
RESOURCE = re.compile(r"\b(?:account|search|analytics|support|export|data_flow|backup|tombstone|audit_record|marketing|cache|object|delivery_log|telemetry|legal_hold)_\d+\b")


def tokens(value: Any) -> set[str]:
    """Typed exact identifiers, never names or resource suffix arithmetic."""
    if not isinstance(value, str):
        return set()
    result = {"email:" + m.group().lower() for m in EMAIL.finditer(value)}
    result |= {"user:" + m.group().lower() for m in USER.finditer(value)}
    result |= {"hash:" + m.group().lower() for m in HASH.finditer(value)}
    result |= {"phone:" + re.sub(r"\D", "", m.group()) for m in PHONE.finditer(value)}
    return result


@dataclass
class Observation:
    system_id: str
    resource_id: str
    category: str
    state: str
    evidence_id: str
    observed_at: str
    captured_at: str
    location: str
    copy: str = "service"
    data: dict[str, Any] = field(default_factory=dict)
    subject_tokens: set[str] = field(default_factory=set)
    quality: int = 2

    @property
    def key(self) -> tuple[str, str]:
        return self.system_id, self.resource_id

    def eligible(self, cutoff: str | datetime) -> bool:
        return timestamp(self.observed_at) <= timestamp(cutoff) and timestamp(self.captured_at) <= timestamp(cutoff)

    def public(self) -> dict[str, Any]:
        d = asdict(self)
        d["subject_tokens"] = sorted(self.subject_tokens)
        return d


@dataclass
class Link:
    key: tuple[str, str]
    subject_tokens: set[str]
    observed_at: str
    captured_at: str
    evidence_id: str
    location: str

    def eligible(self, cutoff: str | datetime, mode: str) -> bool:
        return mode == "relaxed" or (timestamp(self.observed_at) <= timestamp(cutoff) and timestamp(self.captured_at) <= timestamp(cutoff))


@dataclass
class Decision:
    case_id: str
    deletion_status: str
    steps: list[dict[str, Any]]
    diagnostics: dict[str, Any] = field(default_factory=dict)
