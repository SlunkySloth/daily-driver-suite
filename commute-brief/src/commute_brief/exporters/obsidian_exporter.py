"""Obsidian Markdown exporter with YAML frontmatter, wikilinks, and collapsible callouts."""

from __future__ import annotations

from pathlib import Path

from commute_brief.models import QA, DailyPack, StudyUnit


def _callout_qa(qa: QA, idx: int, prefix_note: str = "") -> str:
    header = f"Q{idx}: {qa.question}"
    lines = [f"> [!question]- {header}"]
    if prefix_note:
        lines.append(f"> *{prefix_note}*")
        lines.append(">")
    if qa.hint:
        lines.append(f"> **Hint:** {qa.hint}")
        lines.append(">")
    for ans_line in qa.answer.splitlines():
        lines.append(f"> {ans_line}")
    return "\n".join(lines)


def _render_unit_md(unit: StudyUnit, index: int) -> str:
    kind_heading = {
        "book_chapter": "Book Chapter Deep-Dive",
        "dsa_pattern": "DSA & Competitive Programming Pattern",
        "interview_drill": "SWE & AI/ML Interview Drill",
    }.get(unit.kind, "Study Unit")

    lines: list[str] = [
        f"## {index}. [{kind_heading}] {unit.title}",
        f"*Source:* [[{unit.source_book}]] | *Track:* `{unit.track}` | *Est:* ~{unit.estimated_minutes} min",
        "",
    ]

    if unit.complexity:
        lines.extend(["> [!info] Complexity", f"> `{unit.complexity}`", ""])

    lines.extend(["> [!abstract] First-Principles Intuition"])
    for para in unit.intuition.splitlines():
        lines.append(f"> {para}")
    lines.append("")

    if unit.invariant:
        lines.append("> [!tip] Core Invariant")
        for para in unit.invariant.splitlines():
            lines.append(f"> {para}")
        lines.append("")

    if unit.core_concepts:
        lines.append("### Deep Concepts & Mechanics")
        for concept in unit.core_concepts:
            lines.append(f"- {concept}")
        lines.append("")

    if unit.ascii_diagram.strip():
        lines.extend(["### Mental Model Diagram", "```text", unit.ascii_diagram.rstrip(), "```", ""])

    if unit.worked_example.strip():
        lines.extend(["### Worked Dry-Run", unit.worked_example.strip(), ""])

    if unit.python_code.strip():
        lines.extend(["### Python 3 Template", "```python", unit.python_code.rstrip(), "```", ""])

    if unit.cpp_code.strip():
        lines.extend(["### C++17 Template", "```cpp", unit.cpp_code.rstrip(), "```", ""])

    if unit.common_pitfalls:
        lines.append("### Common Pitfalls & Traps")
        for pitfall in unit.common_pitfalls:
            lines.append(f"- {pitfall}")
        lines.append("")

    if unit.active_recall:
        lines.append("### Active Recall (Tap to Reveal)")
        for q_idx, qa in enumerate(unit.active_recall, start=1):
            lines.append(_callout_qa(qa, q_idx))
            lines.append("")

    if unit.practice_problems:
        lines.append("### Practice Queue")
        for prob in unit.practice_problems:
            lines.append(f"- [ ] {prob}")
        lines.append("")

    return "\n".join(lines).rstrip()


def render_obsidian_markdown(pack: DailyPack) -> str:
    """Render an Obsidian-native Markdown note with YAML frontmatter and callouts."""
    tracks = sorted({u.track for u in pack.units})
    tags = ["commute-brief", *pack.all_tags]

    frontmatter_lines = [
        "---",
        f"date: {pack.date}",
        f"pack_number: {pack.pack_number}",
        f'title: "{pack.title.replace(chr(34), chr(39))}"',
        f"reading_minutes: {pack.estimated_minutes}",
        f"synthesis_mode: {pack.synthesis_mode}",
        "status: unread",
        "tracks:",
        *[f'  - "{t}"' for t in tracks],
        "tags:",
        *[f"  - {t}" for t in tags],
        "---",
        "",
    ]

    body_lines: list[str] = [
        f"# {pack.title}",
        "",
        f"> [!summary] 7:30 AM Commute Study Plan (~{pack.estimated_minutes} min)",
        f"> - **Date:** [[{pack.date}]]",
        f"> - **Modules:** {len(pack.units)} deep units + {len(pack.spaced_recall)} spaced-repetition cards",
        "> - **Linked Hub:** [[Commute Brief Index]]",
        "",
        "---",
        "",
    ]

    for idx, unit in enumerate(pack.units, start=1):
        body_lines.append(_render_unit_md(unit, idx))
        body_lines.extend(["", "---", ""])

    if pack.spaced_recall:
        body_lines.append("## Spaced Repetition Review (Previous Commutes)")
        body_lines.append("")
        for idx, card in enumerate(pack.spaced_recall, start=1):
            note = f"Studied {card.studied_on} ({card.interval_days}d interval) — [[{card.source_title}]]"
            body_lines.append(_callout_qa(card.qa, idx, prefix_note=note))
            body_lines.append("")

    return "\n".join(frontmatter_lines + body_lines).rstrip() + "\n"


def export_obsidian_markdown(
    pack: DailyPack,
    output_dir: Path,
    *,
    obsidian_vault_dir: Path | None = None,
) -> list[Path]:
    """Write Obsidian Markdown into `output_dir` and optionally copy into `obsidian_vault_dir`."""
    content = render_obsidian_markdown(pack)
    filename = f"{pack.date}-commute-brief.md"
    written: list[Path] = []

    output_dir.mkdir(parents=True, exist_ok=True)
    primary = output_dir / filename
    primary.write_text(content, encoding="utf-8")
    written.append(primary)

    if obsidian_vault_dir is not None:
        vault_target = obsidian_vault_dir.expanduser()
        vault_target.mkdir(parents=True, exist_ok=True)
        vault_file = vault_target / filename
        vault_file.write_text(content, encoding="utf-8")
        written.append(vault_file)

    return written
