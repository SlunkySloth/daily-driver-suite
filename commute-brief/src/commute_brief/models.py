"""Domain models for commute-brief study units, daily packs, and spaced repetition state."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

UnitKind = Literal["book_chapter", "dsa_pattern", "interview_drill"]


@dataclass
class QA:
    """An active-recall flashcard question and answer."""

    question: str
    answer: str
    hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> QA:
        return cls(
            question=str(data["question"]),
            answer=str(data["answer"]),
            hint=str(data.get("hint", "")),
        )


@dataclass
class StudyUnit:
    """A self-contained deep-understanding study module."""

    id: str
    track: str
    kind: UnitKind
    title: str
    source_book: str
    estimated_minutes: int
    intuition: str
    core_concepts: list[str]
    ascii_diagram: str
    worked_example: str
    python_code: str = ""
    cpp_code: str = ""
    common_pitfalls: list[str] = field(default_factory=list)
    active_recall: list[QA] = field(default_factory=list)
    practice_problems: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    invariant: str = ""
    complexity: str = ""
    is_user_ingested: bool = False
    raw_text: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["active_recall"] = [qa.to_dict() for qa in self.active_recall]
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StudyUnit:
        return cls(
            id=str(data["id"]),
            track=str(data["track"]),
            kind=data["kind"],
            title=str(data["title"]),
            source_book=str(data["source_book"]),
            estimated_minutes=int(data["estimated_minutes"]),
            intuition=str(data["intuition"]),
            core_concepts=[str(c) for c in data.get("core_concepts", [])],
            ascii_diagram=str(data.get("ascii_diagram", "")),
            worked_example=str(data.get("worked_example", "")),
            python_code=str(data.get("python_code", "")),
            cpp_code=str(data.get("cpp_code", "")),
            common_pitfalls=[str(p) for p in data.get("common_pitfalls", [])],
            active_recall=[QA.from_dict(q) for q in data.get("active_recall", [])],
            practice_problems=[str(p) for p in data.get("practice_problems", [])],
            tags=[str(t) for t in data.get("tags", [])],
            invariant=str(data.get("invariant", "")),
            complexity=str(data.get("complexity", "")),
            is_user_ingested=bool(data.get("is_user_ingested", False)),
            raw_text=str(data.get("raw_text", "")),
        )


@dataclass
class ReviewFlashcard:
    """A spaced-repetition recall card pulled from a previously studied unit."""

    source_unit_id: str
    source_title: str
    studied_on: str
    interval_days: int
    qa: QA

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_unit_id": self.source_unit_id,
            "source_title": self.source_title,
            "studied_on": self.studied_on,
            "interval_days": self.interval_days,
            "qa": self.qa.to_dict(),
        }


@dataclass
class DailyPack:
    """A complete 40-minute morning commute study pack."""

    date: str
    pack_number: int
    title: str
    estimated_minutes: int
    synthesis_mode: str
    units: list[StudyUnit]
    spaced_recall: list[ReviewFlashcard] = field(default_factory=list)
    track_filter: str = "all"

    @property
    def all_tags(self) -> list[str]:
        seen: list[str] = []
        for unit in self.units:
            for tag in unit.tags:
                if tag not in seen:
                    seen.append(tag)
        return seen

    @property
    def book_units(self) -> list[StudyUnit]:
        return [u for u in self.units if u.kind == "book_chapter"]

    @property
    def dsa_units(self) -> list[StudyUnit]:
        return [u for u in self.units if u.kind == "dsa_pattern"]

    @property
    def interview_units(self) -> list[StudyUnit]:
        return [u for u in self.units if u.kind == "interview_drill"]


@dataclass
class UnitCompletion:
    """Completion and Leitner spaced-repetition metadata for a studied unit."""

    unit_id: str
    completed_on: str
    review_stage: int = 0  # index into review_intervals_days
    last_reviewed_on: str | None = None
    times_studied: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UnitCompletion:
        return cls(
            unit_id=str(data["unit_id"]),
            completed_on=str(data["completed_on"]),
            review_stage=int(data.get("review_stage", 0)),
            last_reviewed_on=data.get("last_reviewed_on"),
            times_studied=int(data.get("times_studied", 1)),
        )


@dataclass
class ProgressState:
    """Persistent learner progress across daily commute packs."""

    pack_count: int = 0
    completions: dict[str, UnitCompletion] = field(default_factory=dict)
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "pack_count": self.pack_count,
            "completions": {k: v.to_dict() for k, v in self.completions.items()},
            "history": self.history,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProgressState:
        raw_comp = data.get("completions", {})
        return cls(
            pack_count=int(data.get("pack_count", 0)),
            completions={k: UnitCompletion.from_dict(v) for k, v in raw_comp.items()},
            history=list(data.get("history", [])),
        )
