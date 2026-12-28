"""Rich CLI entry point for commute-brief."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress_bar import ProgressBar
from rich.table import Table

from commute_brief.config import BriefConfig
from commute_brief.exporters import export_epub, export_html, export_obsidian_markdown
from commute_brief.ingest import ingest_book_file
from commute_brief.scheduler import (
    compose_daily_pack,
    get_full_catalog,
    load_state,
)

console = Console()


def _apply_common_paths(cfg: BriefConfig, args: argparse.Namespace) -> BriefConfig:
    if getattr(args, "state_file", None):
        cfg.state_file = Path(args.state_file).expanduser()
    if getattr(args, "library_file", None):
        cfg.library_file = Path(args.library_file).expanduser()
    if getattr(args, "out_dir", None):
        cfg.output_dir = Path(args.out_dir).expanduser()
    if getattr(args, "obsidian_dir", None):
        cfg.obsidian_vault_dir = Path(args.obsidian_dir).expanduser()
    return cfg


def _cmd_generate(args: argparse.Namespace) -> int:
    cfg = _apply_common_paths(BriefConfig.from_env(), args)
    pack_date = date.fromisoformat(args.date) if args.date else date.today()

    pack = compose_daily_pack(
        cfg,
        pack_date=pack_date,
        track=args.track,
        target_minutes=args.minutes,
        synthesis_mode=args.mode,
        dry_run=args.dry_run,
    )

    html_path = export_html(pack, cfg.output_dir)
    epub_path = export_epub(pack, cfg.output_dir)
    md_paths = export_obsidian_markdown(
        pack,
        cfg.output_dir,
        obsidian_vault_dir=cfg.obsidian_vault_dir,
    )

    table = Table(title=f"{pack.title} ({pack.date})", header_style="bold cyan")
    table.add_column("Kind", style="bold yellow")
    table.add_column("Title")
    table.add_column("Source", style="dim")
    table.add_column("Est.", justify="right", style="cyan")
    for unit in pack.units:
        table.add_row(unit.kind, unit.title, unit.source_book, f"~{unit.estimated_minutes}m")

    console.print(table)
    console.print(
        Panel.fit(
            f"[bold cyan]Total Est. Reading Time:[/bold cyan] ~{pack.estimated_minutes} min\n"
            f"[bold cyan]Spaced Recall Cards:[/bold cyan] {len(pack.spaced_recall)}\n"
            f"[bold cyan]Synthesis Mode:[/bold cyan] {pack.synthesis_mode}\n"
            f"[bold cyan]Dry Run:[/bold cyan] {args.dry_run}\n"
            f"[bold yellow]HTML Reader:[/bold yellow] {html_path}\n"
            f"[bold yellow]EPUB 3 Book:[/bold yellow] {epub_path}\n"
            f"[bold yellow]Obsidian MD:[/bold yellow] {', '.join(str(p) for p in md_paths)}",
            title="Commute Pack Generated",
            border_style="cyan",
        )
    )
    return 0


def _cmd_ingest(args: argparse.Namespace) -> int:
    cfg = _apply_common_paths(BriefConfig.from_env(), args)
    units = ingest_book_file(
        Path(args.path),
        library_file=cfg.library_file,
        book_title=args.book,
        chunk_minutes=args.chunk_minutes,
        words_per_minute=cfg.words_per_minute,
    )

    table = Table(title=f"Ingested {len(units)} Commute Chunk(s)", header_style="bold cyan")
    table.add_column("Unit ID", style="dim")
    table.add_column("Title")
    table.add_column("Est.", justify="right", style="yellow")
    for u in units:
        table.add_row(u.id, u.title, f"~{u.estimated_minutes}m")

    console.print(table)
    console.print(f"[green]Saved to library:[/green] {cfg.library_file}")
    return 0


def _cmd_list_tracks(args: argparse.Namespace) -> int:
    cfg = _apply_common_paths(BriefConfig.from_env(), args)
    catalog = get_full_catalog(cfg)
    state = load_state(cfg.state_file)

    table = Table(title="Commute Brief Curriculum & Ingested Books", header_style="bold cyan")
    table.add_column("Status", justify="center")
    table.add_column("Kind", style="yellow")
    table.add_column("Track", style="cyan")
    table.add_column("Title")
    table.add_column("Est.", justify="right")

    for unit in catalog:
        comp = state.completions.get(unit.id)
        status = f"[green]DONE ({comp.completed_on})[/green]" if comp else "[dim]QUEUED[/dim]"
        tag = " [bold blue][USER][/bold blue]" if unit.is_user_ingested else ""
        table.add_row(status, unit.kind, unit.track, f"{unit.title}{tag}", f"~{unit.estimated_minutes}m")

    console.print(table)
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    cfg = _apply_common_paths(BriefConfig.from_env(), args)
    catalog = get_full_catalog(cfg)
    state = load_state(cfg.state_file)
    today = date.today()

    console.print(
        Panel.fit(
            f"[bold cyan]Total Packs Generated:[/bold cyan] {state.pack_count}\n"
            f"[bold cyan]Units Completed:[/bold cyan] {len(state.completions)} / {len(catalog)}\n"
            f"[bold cyan]State File:[/bold cyan] {cfg.state_file}",
            title="Commute Brief Status",
            border_style="cyan",
        )
    )

    by_kind = {
        "Book Chapters": [u for u in catalog if u.kind == "book_chapter"],
        "DSA & CP Patterns": [u for u in catalog if u.kind == "dsa_pattern"],
        "Interview Drills": [u for u in catalog if u.kind == "interview_drill"],
    }

    prog_table = Table(title="Progress by Track", header_style="bold yellow")
    prog_table.add_column("Track")
    prog_table.add_column("Completed", justify="right")
    prog_table.add_column("Bar", width=32)

    for label, units in by_kind.items():
        done = sum(1 for u in units if u.id in state.completions)
        total = max(1, len(units))
        prog_table.add_row(label, f"{done}/{len(units)}", ProgressBar(total=total, completed=done))
    console.print(prog_table)

    # Upcoming spaced repetition schedule
    by_id = {u.id: u for u in catalog}
    review_table = Table(title="Upcoming Spaced-Repetition Reviews", header_style="bold cyan")
    review_table.add_column("Unit")
    review_table.add_column("Studied On", style="dim")
    review_table.add_column("Next Review", style="yellow")
    review_table.add_column("Stage", justify="right")

    shown = 0
    for uid, comp in sorted(state.completions.items(), key=lambda kv: kv[1].completed_on):
        unit = by_id.get(uid)
        if not unit:
            continue
        stage = min(comp.review_stage, len(cfg.review_intervals_days) - 1)
        interval = cfg.review_intervals_days[stage]
        next_due = date.fromisoformat(comp.completed_on) + timedelta(days=interval)
        due_label = f"[bold green]DUE ({next_due.isoformat()})[/bold green]" if next_due <= today else next_due.isoformat()
        review_table.add_row(unit.title[:54], comp.completed_on, due_label, f"{interval}d")
        shown += 1
        if shown >= 10:
            break

    if shown:
        console.print(review_table)
    else:
        console.print("[dim]No completed units yet. Run `commute-brief generate` to build Pack #1.[/dim]")
    return 0


def _cmd_quiz(args: argparse.Namespace) -> int:
    cfg = _apply_common_paths(BriefConfig.from_env(), args)
    catalog = get_full_catalog(cfg)
    state = load_state(cfg.state_file)
    by_id = {u.id: u for u in catalog}

    # Pull from recently studied units first; fall back to first few built-in units if brand new
    studied_ids = sorted(
        state.completions.keys(),
        key=lambda uid: state.completions[uid].completed_on,
        reverse=True,
    )
    source_units = [by_id[uid] for uid in studied_ids if uid in by_id] or catalog[:3]

    cards = [(u.title, qa) for u in source_units for qa in u.active_recall][: args.limit]
    if not cards:
        console.print("[yellow]No flashcards available yet.[/yellow]")
        return 0

    console.print(
        Panel.fit(
            f"Active Recall Session — {len(cards)} flashcards. Press Enter to reveal each answer, or `q` to quit.",
            title="Commute Brief Quiz",
            border_style="yellow",
        )
    )

    for idx, (unit_title, qa) in enumerate(cards, start=1):
        console.print(f"\n[bold cyan][{idx}/{len(cards)}] {unit_title}[/bold cyan]")
        console.print(f"[bold white]Q: {qa.question}[/bold white]")
        if qa.hint:
            console.print(f"[dim]Hint: {qa.hint}[/dim]")
        try:
            resp = input("Press Enter to reveal answer (or 'q' to stop): ").strip().lower()
        except EOFError:
            resp = ""
        if resp == "q":
            break
        console.print(Panel(qa.answer, title="Answer", border_style="green"))

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="commute-brief",
        description="7:30 AM 40-minute commute deep-understanding study pipeline (Books, DSA/CP, Interview Drills).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # generate
    p_gen = sub.add_parser("generate", help="Generate today's 40-minute HTML, EPUB 3, and Obsidian study pack.")
    p_gen.add_argument("--date", default=None, help="Target date in YYYY-MM-DD format (default: today).")
    p_gen.add_argument("--out-dir", default="output", help="Output directory for HTML, EPUB 3, and Markdown.")
    p_gen.add_argument("--obsidian-dir", default=None, help="Optional Obsidian vault directory to also copy Markdown into.")
    p_gen.add_argument(
        "--mode",
        choices=["auto", "offline", "ollama", "gemini"],
        default="auto",
        help="Synthesis mode for user-ingested chapters (default: auto).",
    )
    p_gen.add_argument("--minutes", type=int, default=40, help="Target commute reading budget in minutes (default: 40).")
    p_gen.add_argument(
        "--track",
        choices=["all", "book", "dsa", "interview"],
        default="all",
        help="Track focus: all (default balanced 40m pack), book, dsa, or interview.",
    )
    p_gen.add_argument("--dry-run", action="store_true", help="Generate pack without advancing state.json.")
    p_gen.add_argument("--state-file", default=None, help="Path to progress state.json.")
    p_gen.add_argument("--library-file", default=None, help="Path to ingested books library JSON.")
    p_gen.set_defaults(func=_cmd_generate)

    # ingest
    p_ing = sub.add_parser("ingest", help="Ingest a .md, .txt, .epub, or .pdf book/chapter into the commute queue.")
    p_ing.add_argument("path", help="Path to book or chapter file (.md, .txt, .epub, .pdf).")
    p_ing.add_argument("--book", default=None, help="Display title of the book.")
    p_ing.add_argument("--chunk-minutes", type=int, default=20, help="Target minutes per commute chunk (default: 20).")
    p_ing.add_argument("--library-file", default=None, help="Path to ingested books library JSON.")
    p_ing.set_defaults(func=_cmd_ingest)

    # list-tracks
    p_list = sub.add_parser("list-tracks", help="List all built-in and ingested study units with completion status.")
    p_list.add_argument("--state-file", default=None, help="Path to progress state.json.")
    p_list.add_argument("--library-file", default=None, help="Path to ingested books library JSON.")
    p_list.set_defaults(func=_cmd_list_tracks)

    # status
    p_stat = sub.add_parser("status", help="Show track progress bars and upcoming spaced-repetition reviews.")
    p_stat.add_argument("--state-file", default=None, help="Path to progress state.json.")
    p_stat.add_argument("--library-file", default=None, help="Path to ingested books library JSON.")
    p_stat.set_defaults(func=_cmd_status)

    # quiz
    p_quiz = sub.add_parser("quiz", help="Run an interactive terminal active-recall flashcard session.")
    p_quiz.add_argument("--limit", type=int, default=5, help="Maximum flashcards in this session (default: 5).")
    p_quiz.add_argument("--state-file", default=None, help="Path to progress state.json.")
    p_quiz.add_argument("--library-file", default=None, help="Path to ingested books library JSON.")
    p_quiz.set_defaults(func=_cmd_quiz)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
