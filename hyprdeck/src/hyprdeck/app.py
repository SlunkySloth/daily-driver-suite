"""Polished Textual TUI Control Center for Arch Linux + Hyprland + ThinkPad T480."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, DataTable, Footer, RichLog, Static, TabbedContent, TabPane

from hyprdeck.config import HyprdeckConfig, load_config
from hyprdeck.modules.display import DisplayManager
from hyprdeck.modules.doctor import DoctorManager
from hyprdeck.modules.recorder import RecorderManager
from hyprdeck.modules.storage import StorageAndBatteryManager, format_bytes
from hyprdeck.runner import CommandRecord, CommandRunner


class HyprdeckApp(App[None]):
    """HYPRDECK — Arch Linux + Hyprland + ThinkPad T480 TUI Control Center."""

    TITLE = "HYPRDECK // T480 + HYPRLAND"
    SUB_TITLE = "Arch Linux Control Center"

    BINDINGS = [
        Binding("1", "switch_tab('tab-display')", "1 Display", show=True),
        Binding("2", "switch_tab('tab-recorder')", "2 Recorder", show=True),
        Binding("3", "switch_tab('tab-storage')", "3 Storage & T480", show=True),
        Binding("4", "switch_tab('tab-doctor')", "4 Doctor", show=True),
        Binding("d", "toggle_dry_run", "Dry-Run", show=True),
        Binding("r", "refresh_all", "Refresh", show=True),
        Binding("l", "toggle_audit_log", "Audit Log", show=True),
        Binding("q", "quit", "Quit", show=True),
    ]

    # Matte navy/black (#0b101b, #111827, #172033) + electric blue (#38bdf8) + warm gold (#e5b84b)
    CSS = """
    Screen {
        background: #0b101b;
        color: #e2e8f0;
    }

    #top-bar {
        dock: top;
        height: 3;
        background: #111827;
        border-bottom: solid #24324a;
        padding: 0 2;
        layout: horizontal;
        align-vertical: middle;
    }

    #brand-title {
        width: 1fr;
        color: #38bdf8;
        text-style: bold;
    }

    #mode-badge {
        width: auto;
        padding: 0 2;
        margin-right: 2;
        text-style: bold;
    }

    #mode-badge.mode-dry {
        background: #2b2312;
        color: #e5b84b;
        border: solid #e5b84b;
    }

    #mode-badge.mode-live {
        background: #0d2538;
        color: #38bdf8;
        border: solid #38bdf8;
    }

    #telemetry-summary {
        width: auto;
        color: #cbd5e1;
    }

    TabbedContent {
        height: 1fr;
        background: #0b101b;
    }

    ContentSwitcher {
        background: #0b101b;
    }

    Tabs {
        background: #111827;
        border-bottom: solid #1f2d42;
    }

    Tab {
        color: #8fa3bf;
        background: #111827;
        padding: 0 2;
    }

    Tab:hover {
        color: #e2e8f0;
        background: #172033;
    }

    Tab.-active {
        color: #38bdf8;
        background: #172033;
        text-style: bold;
    }

    Underline > .underline--bar {
        color: #38bdf8;
        background: #172033;
    }

    TabPane {
        padding: 1 2;
        background: #0b101b;
    }

    .pane-scroll {
        height: 1fr;
    }

    .card {
        background: #111827;
        border: solid #24324a;
        padding: 0 2;
        margin-bottom: 1;
        height: auto;
    }

    .card-elevated {
        background: #172033;
        border: solid #2a3b57;
        padding: 0 2;
        margin-bottom: 1;
        height: auto;
    }

    .section-title {
        color: #38bdf8;
        text-style: bold;
        margin-bottom: 0;
    }

    .gold-title {
        color: #e5b84b;
        text-style: bold;
        margin-bottom: 0;
    }

    .muted {
        color: #8fa3bf;
    }

    .action-row {
        height: auto;
        margin-top: 1;
        margin-bottom: 0;
        layout: horizontal;
    }

    Button {
        margin-right: 1;
        background: #172033;
        color: #e2e8f0;
        border: solid #2d405c;
        min-width: 12;
        height: 3;
    }

    Button:hover {
        background: #1e2d45;
        border: solid #38bdf8;
        color: #ffffff;
    }

    Button.-primary {
        background: #0f2c44;
        color: #38bdf8;
        border: solid #38bdf8;
    }

    Button.-primary:hover {
        background: #164063;
        color: #ffffff;
    }

    Button.-warning {
        background: #2b2312;
        color: #e5b84b;
        border: solid #e5b84b;
    }

    Button.-warning:hover {
        background: #3d3117;
        color: #ffffff;
    }

    Button.-error {
        background: #2f1419;
        color: #f87171;
        border: solid #f87171;
    }

    DataTable {
        background: #111827;
        border: solid #24324a;
        height: auto;
        max-height: 8;
        margin-bottom: 1;
    }

    DataTable > .datatable--header {
        background: #172033;
        color: #38bdf8;
        text-style: bold;
    }

    DataTable > .datatable--cursor {
        background: #1b314a;
        color: #ffffff;
    }

    #audit-panel {
        dock: bottom;
        height: 8;
        background: #0e1524;
        border-top: solid #38bdf8;
        padding: 0 2;
    }

    #audit-panel.hidden {
        display: none;
    }

    #audit-header {
        height: 1;
        color: #e5b84b;
        text-style: bold;
    }

    #audit-log {
        height: 1fr;
        background: #0b101b;
        border: solid #1f2d42;
        padding: 0 1;
    }

    Footer {
        background: #111827;
        color: #cbd5e1;
        border-top: solid #24324a;
    }
    """

    def __init__(
        self,
        *,
        config: HyprdeckConfig | None = None,
        runner: CommandRunner | None = None,
        dry_run: bool | None = None,
    ) -> None:
        super().__init__()
        self.config = config or load_config()
        self.runner = runner or CommandRunner(dry_run=dry_run)
        self.display_mgr = DisplayManager(self.config.display, self.runner)
        self.recorder_mgr = RecorderManager(self.config.recorder, self.runner)
        self.storage_mgr = StorageAndBatteryManager(
            self.config.storage,
            self.config.battery,
            self.runner,
        )
        self.doctor_mgr = DoctorManager(self.runner)
        self._audit_visible = True
        self._selected_usb_device: str | None = None
        self.runner.add_listener(self._on_command_record)

    def compose(self) -> ComposeResult:
        with Horizontal(id="top-bar"):
            yield Static("HYPRDECK // T480 + HYPRLAND", id="brand-title")
            yield Static("", id="mode-badge")
            yield Static("NVMe --%  |  BAT --%", id="telemetry-summary")

        with TabbedContent(id="main-tabs", initial="tab-display"):
            with TabPane("1 Display", id="tab-display"):
                with VerticalScroll(classes="pane-scroll"):
                    with Vertical(classes="card-elevated"):
                        yield Static(
                            "iPad Extended Display // Hyprland + Weylus / Sunshine",
                            classes="section-title",
                        )
                        yield Static("Loading display status...", id="display-status-text")
                        with Horizontal(classes="action-row"):
                            yield Button("Enable iPad Display", id="btn-ipad-on", variant="primary")
                            yield Button(
                                "Disable iPad Display", id="btn-ipad-off", variant="warning"
                            )
                            yield Button(
                                f"Move WS {self.config.display.default_workspace} -> iPad",
                                id="btn-move-ws",
                            )
                        with Horizontal(classes="action-row"):
                            yield Button("Start Weylus", id="btn-weylus-start", variant="primary")
                            yield Button("Stop Weylus", id="btn-weylus-stop")
                            yield Button("Start Sunshine", id="btn-sunshine-start")
                            yield Button("Stop Sunshine", id="btn-sunshine-stop")
                    yield Static("Hyprland Monitors", classes="section-title")
                    yield DataTable(id="monitors-table")
                    with Vertical(classes="card"):
                        yield Static("Wayland / Firewall Troubleshooting", classes="gold-title")
                        yield Static("", id="display-tips-text", classes="muted")

            with TabPane("2 Recorder", id="tab-recorder"):
                with VerticalScroll(classes="pane-scroll"):
                    with Vertical(classes="card-elevated"):
                        yield Static(
                            "YouTube & Wayland Studio // wf-recorder + slurp",
                            classes="section-title",
                        )
                        yield Static("Idle — ready to record.", id="recorder-status-text")
                        with Horizontal(classes="action-row"):
                            yield Button("YouTube 1080p60", id="btn-rec-youtube", variant="primary")
                            yield Button("Region (slurp)", id="btn-rec-slurp", variant="primary")
                            yield Button("Fullscreen Silent", id="btn-rec-silent")
                            yield Button("Lossless MKV", id="btn-rec-mkv")
                            yield Button("Stop (SIGINT)", id="btn-rec-stop", variant="error")
                    yield Static("Presets", classes="section-title")
                    yield DataTable(id="presets-table")
                    yield Static("Recent Recordings", classes="section-title")
                    yield DataTable(id="recordings-table")

            with TabPane("3 Storage & T480", id="tab-storage"):
                with VerticalScroll(classes="pane-scroll"):
                    with Vertical(classes="card-elevated"):
                        yield Static("256 GB NVMe SSD Guard", classes="section-title")
                        yield Static("Scanning disk usage...", id="nvme-status-text")
                        with Horizontal(classes="action-row"):
                            yield Button("Clean Pacman", id="btn-clean-pacman", variant="warning")
                            yield Button("Clean Docker", id="btn-clean-docker", variant="warning")
                            yield Button("Clean Pip", id="btn-clean-pip")
                            yield Button("Clean NPM", id="btn-clean-npm")
                            yield Button("Clean Gradle", id="btn-clean-gradle")
                            yield Button("Rescan", id="btn-rescan-storage", variant="primary")
                    yield DataTable(id="caches-table")
                    with Vertical(classes="card-elevated"):
                        yield Static(
                            "ThinkPad T480 Dual-Battery (BAT0 + BAT1)", classes="gold-title"
                        )
                        yield Static("Reading batteries...", id="battery-status-text")
                        with Horizontal(classes="action-row"):
                            yield Button("Desk 40-80%", id="btn-bat-desk", variant="primary")
                            yield Button("Balanced 50-85%", id="btn-bat-balanced")
                            yield Button("Travel 95-100%", id="btn-bat-travel", variant="warning")
                    yield DataTable(id="battery-table")

            with TabPane("4 Doctor", id="tab-doctor"):
                with VerticalScroll(classes="pane-scroll"):
                    with Vertical(classes="card-elevated"):
                        yield Static("External USB Drives & NTFS Repair", classes="section-title")
                        yield Static(
                            "Select a USB device below or run action on first detected drive.",
                            id="usb-status-text",
                            classes="muted",
                        )
                        with Horizontal(classes="action-row"):
                            yield Button("Mount USB", id="btn-usb-mount", variant="primary")
                            yield Button("Unmount USB", id="btn-usb-unmount")
                            yield Button(
                                "Repair NTFS (ntfsfix)", id="btn-usb-ntfsfix", variant="warning"
                            )
                            yield Button(
                                "Run Full Diagnosis", id="btn-doctor-run", variant="primary"
                            )
                    yield DataTable(id="usb-table")
                    with Vertical(classes="card"):
                        yield Static("CUPS / HPLIP USB Printing", classes="gold-title")
                        yield Static("Checking CUPS...", id="cups-status-text")
                        with Horizontal(classes="action-row"):
                            yield Button("Restart CUPS", id="btn-cups-restart", variant="warning")
                            yield Button("Clear Print Queue", id="btn-cups-clear")
                    yield Static("Systemd Boot & Shutdown-Hang Findings", classes="section-title")
                    yield DataTable(id="doctor-findings-table")

        with Container(id="audit-panel"):
            yield Static("COMMAND AUDIT LOG  (press 'l' to toggle)", id="audit-header")
            yield RichLog(id="audit-log", highlight=False, markup=True)

        yield Footer()

    def on_mount(self) -> None:
        self._init_tables()
        self._update_mode_badge()
        self._refresh_all_panels()

        audit = self.query_one("#audit-log", RichLog)
        mode_label = "DRY-RUN (safe simulation)" if self.runner.dry_run else "LIVE"
        notice = (
            " — Hyprland not detected, auto-safe active" if self.runner.auto_safe_triggered else ""
        )
        audit.write(f"[bold #38bdf8]hyprdeck ready[/] · mode=[bold #e5b84b]{mode_label}[/]{notice}")

    def _init_tables(self) -> None:
        monitors = self.query_one("#monitors-table", DataTable)
        monitors.cursor_type = "row"
        monitors.add_columns("Output", "Resolution", "Pos", "Scale", "WS", "Role")

        presets = self.query_one("#presets-table", DataTable)
        presets.cursor_type = "row"
        presets.add_columns("Preset", "Format", "Audio", "Slurp", "Description")

        recordings = self.query_one("#recordings-table", DataTable)
        recordings.cursor_type = "row"
        recordings.add_columns("File", "Size", "Duration", "Modified")

        caches = self.query_one("#caches-table", DataTable)
        caches.cursor_type = "row"
        caches.add_columns("Target", "Size", "Path", "Action")

        bat_table = self.query_one("#battery-table", DataTable)
        bat_table.cursor_type = "row"
        bat_table.add_columns(
            "Battery", "Role", "Status", "Charge", "Health", "Thresholds", "Energy"
        )

        usb_table = self.query_one("#usb-table", DataTable)
        usb_table.cursor_type = "row"
        usb_table.add_columns("Device", "Label", "FS", "Size", "Mountpoint", "Model")

        findings = self.query_one("#doctor-findings-table", DataTable)
        findings.cursor_type = "row"
        findings.add_columns("Severity", "Unit", "Finding", "Suggested Fix")

    def _on_command_record(self, record: CommandRecord) -> None:
        if not self.is_mounted:
            return
        try:
            audit = self.query_one("#audit-log", RichLog)
        except Exception:
            return
        tag = "[#e5b84b]DRY[/]" if record.dry_run else "[#38bdf8]LIVE[/]"
        rc_color = "#34d399" if record.ok else "#f87171"
        summary = record.stdout or record.stderr or "(no output)"
        first_line = summary.splitlines()[0][:140]
        audit.write(
            f"[#8fa3bf]{record.timestamp}[/] {tag} [{rc_color}]rc={record.returncode}[/] "
            f"[bold #e2e8f0]$ {record.command_str}[/]  [#8fa3bf]→ {first_line}[/]"
        )

    def _update_mode_badge(self) -> None:
        badge = self.query_one("#mode-badge", Static)
        badge.remove_class("mode-dry", "mode-live")
        if self.runner.dry_run:
            badge.add_class("mode-dry")
            badge.update("DRY-RUN")
        else:
            badge.add_class("mode-live")
            badge.update("LIVE")

    def _refresh_all_panels(self) -> None:
        self._refresh_display()
        self._refresh_recorder()
        self._refresh_storage_and_battery()
        self._refresh_doctor()

    def _refresh_display(self) -> None:
        status = self.display_mgr.get_status()
        headless_txt = "[bold #34d399]ACTIVE[/]" if status.headless_active else "[#8fa3bf]OFF[/]"
        weylus_txt = "[bold #34d399]RUNNING[/]" if status.weylus_running else "[#8fa3bf]STOPPED[/]"
        sunshine_txt = (
            "[bold #34d399]RUNNING[/]" if status.sunshine_running else "[#8fa3bf]STOPPED[/]"
        )

        self.query_one("#display-status-text", Static).update(
            f"Virtual Output ([bold]{status.virtual_monitor}[/]): {headless_txt}   "
            f"Weylus: {weylus_txt}   Sunshine: {sunshine_txt}\n"
            f"LAN IP: [bold #38bdf8]{status.lan_ip}[/]   "
            f"iPad URL: [bold #e5b84b]{status.ipad_url}[/]   "
            f"Sunshine UI: [#38bdf8]{status.sunshine_url}[/]"
        )

        table = self.query_one("#monitors-table", DataTable)
        table.clear()
        for mon in status.monitors:
            role = (
                "iPad Virtual" if mon.is_headless else ("Primary *" if mon.focused else "Display")
            )
            table.add_row(
                mon.name,
                mon.resolution_str,
                f"{mon.x},{mon.y}",
                f"{mon.scale:g}x",
                str(mon.active_workspace),
                role,
            )

        self.query_one("#display-tips-text", Static).update(
            "\n".join(f"• {tip}" for tip in status.tips)
        )

    def _refresh_recorder(self) -> None:
        session = self.recorder_mgr.active_session
        if session and session.active:
            rec_text = (
                f"[bold #f87171]● RECORDING[/]  preset=[bold #e5b84b]{session.preset}[/]  "
                f"PID={session.pid}  started={session.started_at}\n"
                f"Output: [#38bdf8]{session.output_path}[/]"
            )
        else:
            out_dir = self.config.recorder.resolved_output_dir()
            rec_text = (
                f"[#34d399]● IDLE[/]  Output Dir: [#38bdf8]{out_dir}[/]  "
                f"Audio: [#e5b84b]{self.recorder_mgr.detect_audio_source()}[/]"
            )
        self.query_one("#recorder-status-text", Static).update(rec_text)

        ptable = self.query_one("#presets-table", DataTable)
        ptable.clear()
        for preset in self.recorder_mgr.list_presets():
            ptable.add_row(
                preset.name,
                f"{preset.extension.upper()} / {preset.codec}",
                "Yes" if preset.audio else "Silent",
                "Yes" if preset.use_slurp else "Full",
                preset.description,
            )

        rtable = self.query_one("#recordings-table", DataTable)
        rtable.clear()
        files = self.recorder_mgr.list_recordings(limit=12)
        if not files:
            rtable.add_row("(no recordings yet)", "—", "—", "—")
        else:
            for item in files:
                rtable.add_row(item.name, item.size_human, item.duration_human, item.modified_at)

    def _refresh_storage_and_battery(self) -> None:
        disk = self.storage_mgr.get_disk_summary()
        disk_color = (
            "#f87171"
            if disk.status == "critical"
            else ("#e5b84b" if disk.status == "warn" else "#34d399")
        )
        self.query_one("#nvme-status-text", Static).update(
            f"Mount [bold]{disk.mount}[/]: "
            f"[bold {disk_color}]{disk.used_pct:.1f}% used[/]  "
            f"({format_bytes(disk.used_bytes)} / {format_bytes(disk.total_bytes)}, "
            f"[bold #38bdf8]{format_bytes(disk.free_bytes)} free[/])  "
            f"Warn ≥ {self.config.storage.warn_threshold_pct}%"
        )

        ctable = self.query_one("#caches-table", DataTable)
        ctable.clear()
        for target in self.storage_mgr.scan_caches():
            ctable.add_row(
                target.label,
                target.size_human if target.exists else "0 B (absent)",
                str(target.path),
                " ".join(target.clean_command[:3]),
            )

        overview = self.storage_mgr.get_battery_overview()
        sim_tag = " [dim](simulated T480 sysfs)[/]" if overview.simulated else ""
        preset_str = overview.active_preset or "custom"
        self.query_one("#battery-status-text", Static).update(
            f"Combined: [bold #38bdf8]{overview.combined_capacity_pct}%[/]  "
            f"State: [bold]{overview.overall_status}[/]  "
            f"Preset: [bold #e5b84b]{preset_str}[/]{sim_tag}"
        )

        btable = self.query_one("#battery-table", DataTable)
        btable.clear()
        for bat in overview.batteries:
            thresh = (
                f"{bat.start_threshold}-{bat.end_threshold}%"
                if bat.start_threshold is not None and bat.end_threshold is not None
                else "n/a"
            )
            btable.add_row(
                bat.name,
                bat.role,
                bat.status,
                f"{bat.capacity_pct}%",
                f"{bat.health_pct:.1f}%",
                thresh,
                f"{bat.energy_now_wh:.1f}/{bat.energy_full_wh:.1f} Wh",
            )

        self.query_one("#telemetry-summary", Static).update(
            f"NVMe [{disk_color}]{disk.used_pct:.0f}%[/]  |  "
            f"BAT [#38bdf8]{overview.combined_capacity_pct}%[/]"
        )

    def _refresh_doctor(self) -> None:
        report = self.doctor_mgr.run_full_diagnosis()

        utable = self.query_one("#usb-table", DataTable)
        utable.clear()
        self._selected_usb_device = report.devices[0].device_path if report.devices else None
        if not report.devices:
            utable.add_row("(none)", "—", "—", "—", "—", "No external USB drives detected")
        else:
            for dev in report.devices:
                utable.add_row(
                    dev.device_path,
                    dev.label or "—",
                    dev.fstype or "—",
                    dev.size,
                    dev.mountpoint or "(unmounted)",
                    dev.model or dev.transport,
                )

        p = report.printer
        cups_badge = "[bold #34d399]ACTIVE[/]" if p.cups_active else "[bold #f87171]INACTIVE[/]"
        usb_info = p.usb_printers[0] if p.usb_printers else "No USB printer detected"
        issues_txt = f"\n[#e5b84b]Issues: {' | '.join(p.issues)}[/]" if p.issues else ""
        self.query_one("#cups-status-text", Static).update(
            f"CUPS: {cups_badge}   Default: [bold #38bdf8]{p.default_printer or 'none'}[/]   "
            f"Queues: {len(p.printers)}\nUSB: [#8fa3bf]{usb_info}[/]{issues_txt}"
        )

        ftable = self.query_one("#doctor-findings-table", DataTable)
        ftable.clear()
        if not report.findings:
            ftable.add_row(
                "OK", "systemd", "No boot or shutdown hangs detected", "All systems nominal"
            )
        else:
            for finding in report.findings:
                ftable.add_row(
                    finding.severity.upper(),
                    finding.unit,
                    finding.summary,
                    finding.suggestion,
                )

    def action_switch_tab(self, tab_id: str) -> None:
        self.set_focus(None)
        self.query_one("#main-tabs", TabbedContent).active = tab_id

    def action_toggle_dry_run(self) -> None:
        self.runner.dry_run = not self.runner.dry_run
        self._update_mode_badge()
        audit = self.query_one("#audit-log", RichLog)
        mode_txt = "DRY-RUN" if self.runner.dry_run else "LIVE"
        audit.write(f"[bold #e5b84b]Mode switched -> {mode_txt}[/]")

    def action_refresh_all(self) -> None:
        self._refresh_all_panels()
        self.query_one("#audit-log", RichLog).write(
            "[#38bdf8]Telemetry refreshed across all tabs.[/]"
        )

    def action_toggle_audit_log(self) -> None:
        panel = self.query_one("#audit-panel", Container)
        self._audit_visible = not self._audit_visible
        panel.set_class(not self._audit_visible, "hidden")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if event.data_table.id == "usb-table":
            row = event.data_table.get_row(event.row_key)
            if row and str(row[0]).startswith("/dev/"):
                self._selected_usb_device = str(row[0])
                self.query_one("#usb-status-text", Static).update(
                    f"Selected USB device: [bold #38bdf8]{self._selected_usb_device}[/]"
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id or ""

        # Tab 1: Display
        if bid == "btn-ipad-on":
            self.display_mgr.enable_ipad_display()
            self._refresh_display()
        elif bid == "btn-ipad-off":
            self.display_mgr.disable_ipad_display()
            self._refresh_display()
        elif bid == "btn-weylus-start":
            self.display_mgr.start_backend("weylus")
            self._refresh_display()
        elif bid == "btn-weylus-stop":
            self.display_mgr.stop_backend("weylus")
            self._refresh_display()
        elif bid == "btn-sunshine-start":
            self.display_mgr.start_backend("sunshine")
            self._refresh_display()
        elif bid == "btn-sunshine-stop":
            self.display_mgr.stop_backend("sunshine")
            self._refresh_display()
        elif bid == "btn-move-ws":
            self.display_mgr.move_workspace_to_ipad()
            self._refresh_display()

        # Tab 2: Recorder
        elif bid == "btn-rec-youtube":
            self.recorder_mgr.start_recording("youtube-1080p60")
            self._refresh_recorder()
        elif bid == "btn-rec-slurp":
            self.recorder_mgr.start_recording("region-slurp")
            self._refresh_recorder()
        elif bid == "btn-rec-silent":
            self.recorder_mgr.start_recording("fullscreen-silent")
            self._refresh_recorder()
        elif bid == "btn-rec-mkv":
            self.recorder_mgr.start_recording("lossless-mkv")
            self._refresh_recorder()
        elif bid == "btn-rec-stop":
            self.recorder_mgr.stop_recording()
            self._refresh_recorder()

        # Tab 3: Storage & Battery
        elif bid == "btn-clean-pacman":
            self.storage_mgr.clean_cache("pacman")
            self._refresh_storage_and_battery()
        elif bid == "btn-clean-docker":
            self.storage_mgr.clean_cache("docker")
            self._refresh_storage_and_battery()
        elif bid == "btn-clean-pip":
            self.storage_mgr.clean_cache("pip")
            self._refresh_storage_and_battery()
        elif bid == "btn-clean-npm":
            self.storage_mgr.clean_cache("npm")
            self._refresh_storage_and_battery()
        elif bid == "btn-clean-gradle":
            self.storage_mgr.clean_cache("gradle")
            self._refresh_storage_and_battery()
        elif bid == "btn-rescan-storage":
            self._refresh_storage_and_battery()
            self.query_one("#audit-log", RichLog).write(
                "[#38bdf8]Storage & T480 battery rescanned.[/]"
            )
        elif bid == "btn-bat-desk":
            self.storage_mgr.apply_battery_preset("desk-80")
            self._refresh_storage_and_battery()
        elif bid == "btn-bat-balanced":
            self.storage_mgr.apply_battery_preset("balanced-85")
            self._refresh_storage_and_battery()
        elif bid == "btn-bat-travel":
            self.storage_mgr.apply_battery_preset("travel-100")
            self._refresh_storage_and_battery()

        # Tab 4: Doctor
        elif bid == "btn-usb-mount":
            dev = self._selected_usb_device or "/dev/sda1"
            self.doctor_mgr.mount_drive(dev)
            self._refresh_doctor()
        elif bid == "btn-usb-unmount":
            dev = self._selected_usb_device or "/dev/sda1"
            self.doctor_mgr.unmount_drive(dev)
            self._refresh_doctor()
        elif bid == "btn-usb-ntfsfix":
            dev = self._selected_usb_device or "/dev/sda1"
            self.doctor_mgr.repair_ntfs(dev)
            self._refresh_doctor()
        elif bid == "btn-cups-restart":
            self.doctor_mgr.restart_cups()
            self._refresh_doctor()
        elif bid == "btn-cups-clear":
            self.doctor_mgr.clear_print_queue()
            self._refresh_doctor()
        elif bid == "btn-doctor-run":
            self._refresh_doctor()
            self.query_one("#audit-log", RichLog).write(
                "[#38bdf8]Full peripheral & systemd diagnosis complete.[/]"
            )
