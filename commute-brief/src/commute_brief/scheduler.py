"""40-Minute Commute Pack Composer & Leitner/SM-2 Spaced Repetition Scheduler."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal

from commute_brief.config import BriefConfig
from commute_brief.curriculum import get_builtin_curriculum
from commute_brief.ingest import load_ingested_library
from commute_brief.models import (
    DailyPack,
    ProgressState,
    ReviewFlashcard,
    StudyUnit,
    UnitCompletion,
    UnitKind,
)
from commute_brief.synthesizer import SynthesisMode, synthesize_unit

TrackFilter = Literal["all", "book", "dsa", "interview"]

TRACK_TO_KIND: dict[str, UnitKind] = {
    "book": "book_chapter",
    "dsa": "dsa_pattern",
    "interview": "interview_drill",
}


def load_state(state_file: Path) -> ProgressState:
    """Load persisted learner progress state from disk."""
    if not state_file.exists():
        return ProgressState()
    raw = json.loads(state_file.read_text(encoding="utf-8"))
    return ProgressState.from_dict(raw)


def save_state(state_file: Path, state: ProgressState) -> None:
    """Persist learner progress state to disk."""
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")


def get_full_catalog(cfg: BriefConfig) -> list[StudyUnit]:
    """Return combined study catalog with user-ingested books prioritized before built-in books."""
    ingested = load_ingested_library(cfg.library_file)
    builtin = get_builtin_curriculum()
    return [*ingested, *builtin]


def _pick_next_units(
    pool: list[StudyUnit],
    state: ProgressState,
    *,
    count: int = 1,
    exclude_ids: set[str] | None = None,
) -> list[StudyUnit]:
    """Select next study unit(s): unseen first (user-ingested prioritized), then least-recently studied."""
    blocked = exclude_ids or set()
    candidates = [u for u in pool if u.id not in blocked]
    if not candidates:
        return []

    unseen = [u for u in candidates if u.id not in state.completions]
    if unseen:
        # User-ingested chapters stay ahead of built-in units while preserving chapter order
        ordered = sorted(unseen, key=lambda u: (0 if u.is_user_ingested else 1))
        return ordered[:count]

    # All seen: recycle oldest studied unit first for spaced mastery
    ordered_seen = sorted(
        candidates,
        key=lambda u: (
            state.completions[u.id].completed_on,
            state.completions[u.id].times_studied,
        ),
    )
    return ordered_seen[:count]


def collect_due_spaced_recall(
    catalog: list[StudyUnit],
    state: ProgressState,
    *,
    target_date: date,
    intervals_days: tuple[int, ...] = (1, 3, 7, 14),
    max_cards: int = 4,
    exclude_unit_ids: set[str] | None = None,
) -> list[ReviewFlashcard]:
    """Gather spaced-repetition active recall flashcards due on `target_date`."""
    by_id = {u.id: u for u in catalog}
    blocked = exclude_unit_ids or set()
    due: list[ReviewFlashcard] = []

    for unit_id, comp in sorted(state.completions.items(), key=lambda kv: kv[1].completed_on):
        if unit_id in blocked:
            continue
        unit = by_id.get(unit_id)
        if not unit or not unit.active_recall:
            continue

        studied_dt = date.fromisoformat(comp.completed_on)
        elapsed = (target_date - studied_dt).days
        if elapsed <= 0:
            continue

        stage = min(comp.review_stage, len(intervals_days) - 1)
        due_interval = intervals_days[stage]

        # Trigger review if elapsed meets/exceeds current Leitner interval (and wasn't reviewed today)
        if elapsed >= due_interval and comp.last_reviewed_on != target_date.isoformat():
            qa = unit.active_recall[comp.review_stage % len(unit.active_recall)]
            due.append(
                ReviewFlashcard(
                    source_unit_id=unit.id,
                    source_title=unit.title,
                    studied_on=comp.completed_on,
                    interval_days=due_interval,
                    qa=qa,
                )
            )
            if len(due) >= max_cards:
                break

    return due


def compose_daily_pack(
    cfg: BriefConfig,
    *,
    pack_date: date | None = None,
    track: TrackFilter = "all",
    target_minutes: int | None = None,
    synthesis_mode: SynthesisMode = "auto",
    dry_run: bool = False,
) -> DailyPack:
    """Compose a ~40-minute morning commute pack and optionally advance state."""
    run_date = pack_date or date.today()
    date_str = run_date.isoformat()
    budget_minutes = target_minutes or cfg.target_minutes

    catalog = get_full_catalog(cfg)
    state = load_state(cfg.state_file)

    selected: list[StudyUnit] = []
    chosen_ids: set[str] = set()

    if track == "all":
        books = [u for u in catalog if u.kind == "book_chapter"]
        dsas = [u for u in catalog if u.kind == "dsa_pattern"]
        interviews = [u for u in catalog if u.kind == "interview_drill"]

        # Standard 40-min cadence: 1 Book (~20m) + 1 DSA (~12m) + 1 Interview (~8m)
        for pool in (books, dsas, interviews):
            picked = _pick_next_units(pool, state, count=1, exclude_ids=chosen_ids)
            for u in picked:
                if sum(x.estimated_minutes for x in selected) + u.estimated_minutes <= budget_minutes + 6 or not selected:
                    selected.append(u)
                    chosen_ids.add(u.id)

        # If caller asked for a longer session (e.g. 60+ min), top up with extra DSA/Interview units
        total_now = sum(u.estimated_minutes for u in selected)
        if budget_minutes - total_now >= 12:
            for pool in (dsas, interviews, books):
                if budget_minutes - total_now < 8:
                    break
                for u in _pick_next_units(pool, state, count=1, exclude_ids=chosen_ids):
                    if total_now + u.estimated_minutes <= budget_minutes + 5:
                        selected.append(u)
                        chosen_ids.add(u.id)
                        total_now += u.estimated_minutes
    else:
        kind = TRACK_TO_KIND[track]
        pool = [u for u in catalog if u.kind == kind]
        total_now = 0
        while total_now < budget_minutes:
            picked = _pick_next_units(pool, state, count=1, exclude_ids=chosen_ids)
            if not picked:
                break
            u = picked[0]
            if selected and total_now + u.estimated_minutes > budget_minutes + 6:
                break
            selected.append(u)
            chosen_ids.add(u.id)
            total_now += u.estimated_minutes

    # Synthesize any user-ingested units (Ollama / Gemini / Offline polish)
    synthesized_units: list[StudyUnit] = []
    modes_used: set[str] = set()
    for unit in selected:
        processed, used_mode = synthesize_unit(unit, cfg, mode=synthesis_mode)
        synthesized_units.append(processed)
        modes_used.add(used_mode)

    spaced_cards = collect_due_spaced_recall(
        catalog,
        state,
        target_date=run_date,
        intervals_days=cfg.review_intervals_days,
        max_cards=4,
        exclude_unit_ids=chosen_ids,
    )

    recall_minutes = max(0, min(5, len(spaced_cards)))
    total_minutes = sum(u.estimated_minutes for u in synthesized_units) + recall_minutes
    pack_number = state.pack_count + 1

    # Pick concise title from lead unit
    lead_title = synthesized_units[0].title if synthesized_units else "Daily CS Deep Dive"
    if len(lead_title) > 58:
        lead_title = lead_title[:55].rstrip() + "..."
    pack_title = f"Commute Brief #{pack_number} — {lead_title}"

    effective_mode = ", ".join(sorted(modes_used)) if modes_used else "offline"

    pack = DailyPack(
        date=date_str,
        pack_number=pack_number,
        title=pack_title,
        estimated_minutes=total_minutes,
        synthesis_mode=effective_mode,
        units=synthesized_units,
        spaced_recall=spaced_cards,
        track_filter=track,
    )

    if not dry_run:
        state.pack_count = pack_number
        for u in synthesized_units:
            prev = state.completions.get(u.id)
            if prev:
                prev.completed_on = date_str
                prev.times_studied += 1
            else:
                state.completions[u.id] = UnitCompletion(unit_id=u.id, completed_on=date_str)

        for card in spaced_cards:
            comp = state.completions.get(card.source_unit_id)
            if comp:
                comp.last_reviewed_on = date_str
                comp.review_stage = min(comp.review_stage + 1, len(cfg.review_intervals_days) - 1)

        state.history.append(
            {
                "date": date_str,
                "pack_number": pack_number,
                "unit_ids": [u.id for u in synthesized_units],
                "estimated_minutes": total_minutes,
                "spaced_recall_count": len(spaced_cards),
            }
        )
        save_state(cfg.state_file, state)

    return pack
