"""Command-line interface for hyprdeck (Rich CLI + Textual TUI launcher)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from hyprdeck import __version__
from hyprdeck.app import HyprdeckApp
from hyprdeck.config import HyprdeckConfig, load_config, save_default_config
from hyprdeck.modules.display import DisplayManager
from hyprdeck.modules.doctor import DoctorManager
from hyprdeck.modules.recorder import RecorderManager
from hyprdeck.modules.storage import StorageAndBatteryManager, format_bytes
from hyprdeck.runner import CommandRecord, CommandRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hyprdeck",
        description="Arch Linux + Hyprland + ThinkPad T480 TUI & CLI Control Center.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"hyprdeck {__version__}",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Force safe simulation mode (never mutate host; log exact commands).",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Force live execution mode even if Hyprland is not detected.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to custom TOML config (default: ~/.config/hyprdeck/config.toml).",
    )

    sub = parser.add_subparsers(dest="command")

    # hyprdeck status
    sub.add_parser("status", help="Show Rich summary of NVMe, T480 batteries, monitors & CUPS.")

    # hyprdeck doctor
    sub.add_parser("doctor", help="Run USB drive, CUPS printing & systemd hang diagnostics.")

    # hyprdeck display
    p_disp = sub.add_parser(
        "display", help="Manage Hyprland headless iPad display & Weylus/Sunshine."
    )
    disp_sub = p_disp.add_subparsers(dest="display_action")
    disp_sub.add_parser("status", help="Inspect Hyprland monitors and iPad URL.")
    disp_sub.add_parser("ipad-on", help="Create & configure HEADLESS-IPAD output.")
    disp_sub.add_parser("ipad-off", help="Remove HEADLESS-IPAD output.")
    disp_sub.add_parser("start-weylus", help="Start Weylus server for iPad browser.")
    disp_sub.add_parser("stop-weylus", help="Stop Weylus server.")
    disp_sub.add_parser("start-sunshine", help="Start Sunshine user service.")
    disp_sub.add_parser("stop-sunshine", help="Stop Sunshine user service.")
    p_move = disp_sub.add_parser("move-ws", help="Move a workspace to the iPad monitor.")
    p_move.add_argument("workspace", type=int, help="Hyprland workspace number.")

    # hyprdeck record
    p_rec = sub.add_parser("record", help="Control wf-recorder + slurp recording studio.")
    rec_sub = p_rec.add_subparsers(dest="record_action")
    rec_sub.add_parser("presets", help="List available recording presets.")
    p_rec_start = rec_sub.add_parser("start", help="Start recording with a preset.")
    p_rec_start.add_argument(
        "preset",
        nargs="?",
        default=None,
        help="Preset name (youtube-1080p60, region-slurp, fullscreen-silent, lossless-mkv).",
    )
    p_rec_start.add_argument("--geometry", default=None, help="Explicit slurp geometry string.")
    rec_sub.add_parser("stop", help="Stop active recording cleanly via SIGINT.")
    rec_sub.add_parser("list", help="List recent recordings with size & duration.")

    # hyprdeck storage
    p_stor = sub.add_parser(
        "storage", help="256 GB NVMe disk guard & ThinkPad T480 battery control."
    )
    stor_sub = p_stor.add_subparsers(dest="storage_action")
    stor_sub.add_parser("scan", help="Scan NVMe usage and reclaimable caches.")
    p_clean = stor_sub.add_parser("clean", help="Clean a specific cache target.")
    p_clean.add_argument(
        "target",
        help="Cache target key (pacman, aur, docker, pip, npm, gradle, ollama).",
    )
    p_bat = stor_sub.add_parser("battery", help="Inspect or apply T480 battery charge thresholds.")
    p_bat.add_argument(
        "preset",
        nargs="?",
        default=None,
        help="Optional preset to apply (desk-80, balanced-85, travel-100).",
    )

    # hyprdeck init-config
    p_init = sub.add_parser("init-config", help="Write default ~/.config/hyprdeck/config.toml.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing config file.")

    return parser


def _print_records(console: Console, records: list[CommandRecord]) -> None:
    for rec in records:
        tag = "[bold #e5b84b]DRY-RUN[/]" if rec.dry_run else "[bold #38bdf8]LIVE[/]"
        rc_style = "#34d399" if rec.ok else "#f87171"
        console.print(f"{tag} [{rc_style}]rc={rec.returncode}[/] [bold]$ {rec.command_str}[/]")
        if rec.stdout:
            console.print(f"  {rec.stdout}")
        if rec.stderr:
            console.print(f"  [#f87171]{rec.stderr}[/]")


def _cmd_status(console: Console, config: HyprdeckConfig, runner: CommandRunner) -> int:
    disp = DisplayManager(config.display, runner).get_status()
    stor_mgr = StorageAndBatteryManager(config.storage, config.battery, runner)
    disk = stor_mgr.get_disk_summary()
    bats = stor_mgr.get_battery_overview()
    rec_mgr = RecorderManager(config.recorder, runner)
    printer = DoctorManager(runner).inspect_printing()

    mode = "DRY-RUN" if runner.dry_run else "LIVE"
    header = Panel(
        f"[bold #38bdf8]HYPRDECK v{__version__}[/]  ·  Mode: [bold #e5b84b]{mode}[/]  ·  "
        f"Hyprland: {'LIVE' if runner.env_info.is_hyprland else 'OFFLINE'}",
        border_style="#38bdf8",
    )
    console.print(header)

    table = Table(title="System Telemetry", border_style="#24324a", header_style="bold #38bdf8")
    table.add_column("Subsystem", style="bold")
    table.add_column("State")
    table.add_column("Details")

    table.add_row(
        "NVMe SSD",
        f"{disk.used_pct:.1f}% ({disk.status.upper()})",
        f"{format_bytes(disk.used_bytes)} / {format_bytes(disk.total_bytes)} "
        f"({format_bytes(disk.free_bytes)} free)",
    )
    bat_parts = [
        f"{b.name} {b.capacity_pct}% (health {b.health_pct:.0f}%, "
        f"{b.start_threshold}-{b.end_threshold}%)"
        for b in bats.batteries
    ]
    table.add_row(
        "T480 Batteries",
        f"{bats.combined_capacity_pct}% · {bats.overall_status}",
        " | ".join(bat_parts),
    )
    mon_names = ", ".join(f"{m.name} ({m.resolution_str})" for m in disp.monitors) or "none"
    table.add_row(
        "Display / iPad",
        "HEADLESS ON" if disp.headless_active else "HEADLESS OFF",
        f"{mon_names} · URL: {disp.ipad_url}",
    )
    table.add_row(
        "CUPS Printing",
        "ACTIVE" if printer.cups_active else printer.cups_state.upper(),
        f"Default: {printer.default_printer or 'none'} · Queues: {len(printer.printers)}",
    )
    table.add_row(
        "Recorder",
        "RECORDING" if rec_mgr.is_recording() else "IDLE",
        f"Output dir: {config.recorder.resolved_output_dir()}",
    )
    console.print(table)
    return 0


def _cmd_doctor(console: Console, runner: CommandRunner) -> int:
    report = DoctorManager(runner).run_full_diagnosis()

    usb_table = Table(
        title="External USB Drives", border_style="#24324a", header_style="bold #38bdf8"
    )
    usb_table.add_column("Device")
    usb_table.add_column("Label")
    usb_table.add_column("FS")
    usb_table.add_column("Size")
    usb_table.add_column("Mountpoint")
    usb_table.add_column("Model")
    if not report.devices:
        usb_table.add_row("—", "—", "—", "—", "—", "No external drives detected")
    else:
        for dev in report.devices:
            usb_table.add_row(
                dev.device_path,
                dev.label or "—",
                dev.fstype or "—",
                dev.size,
                dev.mountpoint or "(unmounted)",
                dev.model or dev.transport,
            )
    console.print(usb_table)

    p = report.printer
    console.print(
        Panel(
            f"CUPS: [bold]{p.cups_state}[/]  |  "
            f"Default: [bold #38bdf8]{p.default_printer or 'none'}[/]  |  "
            f"USB Printers: {len(p.usb_printers)}\n"
            + (
                "\n".join(f"• {issue}" for issue in p.issues)
                if p.issues
                else "No printing issues detected."
            ),
            title="CUPS / HPLIP Printing",
            border_style="#e5b84b",
        )
    )

    ftable = Table(
        title="Systemd Boot & Shutdown-Hang Findings",
        border_style="#24324a",
        header_style="bold #38bdf8",
    )
    ftable.add_column("Severity")
    ftable.add_column("Unit")
    ftable.add_column("Summary")
    ftable.add_column("Suggested Fix")
    if not report.findings:
        ftable.add_row("OK", "systemd", "No hangs or timeouts found", "—")
    else:
        for f in report.findings:
            ftable.add_row(f.severity.upper(), f.unit, f.summary, f.suggestion)
    console.print(ftable)
    return 0


def _cmd_display(
    console: Console,
    args: argparse.Namespace,
    config: HyprdeckConfig,
    runner: CommandRunner,
) -> int:
    mgr = DisplayManager(config.display, runner)
    action = args.display_action or "status"

    if action == "status":
        st = mgr.get_status()
        table = Table(
            title="Hyprland Monitors", border_style="#24324a", header_style="bold #38bdf8"
        )
        table.add_column("Name")
        table.add_column("Resolution")
        table.add_column("Position")
        table.add_column("Scale")
        table.add_column("WS")
        for m in st.monitors:
            table.add_row(
                m.name, m.resolution_str, f"{m.x},{m.y}", f"{m.scale:g}x", str(m.active_workspace)
            )
        console.print(table)
        console.print(
            f"iPad URL: [bold #e5b84b]{st.ipad_url}[/]  ·  "
            f"Weylus: {'ON' if st.weylus_running else 'OFF'}  ·  "
            f"Sunshine: {'ON' if st.sunshine_running else 'OFF'}"
        )
        return 0
    if action == "ipad-on":
        records = mgr.enable_ipad_display()
        _print_records(console, records)
        return 0 if all(r.ok for r in records) else 1
    if action == "ipad-off":
        rec = mgr.disable_ipad_display()
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "start-weylus":
        rec = mgr.start_backend("weylus")
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "stop-weylus":
        rec = mgr.stop_backend("weylus")
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "start-sunshine":
        rec = mgr.start_backend("sunshine")
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "stop-sunshine":
        rec = mgr.stop_backend("sunshine")
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "move-ws":
        rec = mgr.move_workspace_to_ipad(args.workspace)
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    return 1


def _cmd_record(
    console: Console,
    args: argparse.Namespace,
    config: HyprdeckConfig,
    runner: CommandRunner,
) -> int:
    mgr = RecorderManager(config.recorder, runner)
    action = args.record_action or "presets"

    if action == "presets":
        table = Table(
            title="Recording Presets", border_style="#24324a", header_style="bold #38bdf8"
        )
        table.add_column("Preset", style="bold #e5b84b")
        table.add_column("Format")
        table.add_column("Audio")
        table.add_column("Region")
        table.add_column("Description")
        for p in mgr.list_presets():
            table.add_row(
                p.name,
                f"{p.extension} ({p.codec})",
                "Yes" if p.audio else "Silent",
                "slurp" if p.use_slurp else "full",
                p.description,
            )
        console.print(table)
        return 0
    if action == "start":
        try:
            _session, rec = mgr.start_recording(args.preset, geometry=args.geometry)
        except KeyError as exc:
            console.print(f"[#f87171]{exc}[/]")
            return 2
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "stop":
        rec = mgr.stop_recording()
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "list":
        files = mgr.list_recordings()
        table = Table(
            title="Recent Recordings", border_style="#24324a", header_style="bold #38bdf8"
        )
        table.add_column("File")
        table.add_column("Size")
        table.add_column("Duration")
        table.add_column("Modified")
        if not files:
            table.add_row("(no recordings found)", "—", "—", "—")
        else:
            for item in files:
                table.add_row(item.name, item.size_human, item.duration_human, item.modified_at)
        console.print(table)
        return 0
    return 1


def _cmd_storage(
    console: Console,
    args: argparse.Namespace,
    config: HyprdeckConfig,
    runner: CommandRunner,
) -> int:
    mgr = StorageAndBatteryManager(config.storage, config.battery, runner)
    action = args.storage_action or "scan"

    if action == "scan":
        disk = mgr.get_disk_summary()
        console.print(
            f"[bold #38bdf8]NVMe {disk.mount}[/]: {disk.used_pct:.1f}% used "
            f"({format_bytes(disk.used_bytes)} / {format_bytes(disk.total_bytes)}, "
            f"{format_bytes(disk.free_bytes)} free)"
        )
        table = Table(title="Cache Targets", border_style="#24324a", header_style="bold #38bdf8")
        table.add_column("Key", style="bold #e5b84b")
        table.add_column("Label")
        table.add_column("Size")
        table.add_column("Path")
        for target in mgr.scan_caches():
            table.add_row(
                target.key,
                target.label,
                target.size_human if target.exists else "0 B",
                str(target.path),
            )
        console.print(table)
        return 0
    if action == "clean":
        try:
            rec = mgr.clean_cache(args.target)
        except KeyError as exc:
            console.print(f"[#f87171]{exc}[/]")
            return 2
        _print_records(console, [rec])
        return 0 if rec.ok else 1
    if action == "battery":
        if args.preset and args.preset != "status":
            try:
                records = mgr.apply_battery_preset(args.preset)
            except KeyError as exc:
                console.print(f"[#f87171]{exc}[/]")
                return 2
            _print_records(console, records)
            return 0 if all(r.ok for r in records) else 1

        overview = mgr.get_battery_overview()
        table = Table(
            title="ThinkPad T480 Dual Batteries",
            border_style="#24324a",
            header_style="bold #38bdf8",
        )
        table.add_column("Battery")
        table.add_column("Role")
        table.add_column("Status")
        table.add_column("Charge")
        table.add_column("Health")
        table.add_column("Thresholds")
        for bat in overview.batteries:
            thresh = (
                f"{bat.start_threshold}-{bat.end_threshold}%"
                if bat.start_threshold is not None and bat.end_threshold is not None
                else "n/a"
            )
            table.add_row(
                bat.name,
                bat.role,
                bat.status,
                f"{bat.capacity_pct}%",
                f"{bat.health_pct:.1f}%",
                thresh,
            )
        console.print(table)
        return 0
    return 1


def main(argv: Sequence[str] | None = None, *, console: Console | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    out = console or Console()

    if args.command == "init-config":
        try:
            written = save_default_config(path=args.config, overwrite=args.force)
        except FileExistsError as exc:
            out.print(f"[#e5b84b]{exc}[/] (use --force to overwrite)")
            return 1
        out.print(f"[bold #34d399]Wrote default hyprdeck config:[/] {written}")
        return 0

    config = load_config(args.config)
    dry_run_flag: bool | None = True if args.dry_run else (False if args.live else None)
    runner = CommandRunner(dry_run=dry_run_flag)

    if args.command is None:
        app = HyprdeckApp(config=config, runner=runner)
        app.run()
        return 0
    if args.command == "status":
        return _cmd_status(out, config, runner)
    if args.command == "doctor":
        return _cmd_doctor(out, runner)
    if args.command == "display":
        return _cmd_display(out, args, config, runner)
    if args.command == "record":
        return _cmd_record(out, args, config, runner)
    if args.command == "storage":
        return _cmd_storage(out, args, config, runner)

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
