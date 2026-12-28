"""iPad Extended Display controller for Hyprland + Weylus/Sunshine."""

from __future__ import annotations

import json
import shlex
import socket
import subprocess
from dataclasses import dataclass

from hyprdeck.config import DisplayConfig
from hyprdeck.runner import CommandRecord, CommandRunner


@dataclass(frozen=True)
class MonitorInfo:
    """Single Hyprland monitor descriptor."""

    name: str
    width: int
    height: int
    refresh_rate: float
    x: int
    y: int
    scale: float
    active_workspace: int
    focused: bool = False
    is_headless: bool = False

    @property
    def resolution_str(self) -> str:
        return f"{self.width}x{self.height}@{self.refresh_rate:.0f}Hz"


@dataclass(frozen=True)
class DisplayStatus:
    """Complete iPad extended display telemetry snapshot."""

    monitors: list[MonitorInfo]
    headless_active: bool
    virtual_monitor: str
    lan_ip: str
    weylus_running: bool
    sunshine_running: bool
    ipad_url: str
    sunshine_url: str
    tips: list[str]


def parse_hyprctl_monitors(raw_json: str, virtual_name: str = "HEADLESS-IPAD") -> list[MonitorInfo]:
    """Parse JSON returned by `hyprctl monitors -j` into MonitorInfo records."""
    if not raw_json.strip():
        return []
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, list):
        return []

    monitors: list[MonitorInfo] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "unknown"))
        ws = item.get("activeWorkspace") or {}
        ws_id = int(ws.get("id", 1)) if isinstance(ws, dict) else 1
        is_headless = name == virtual_name or name.upper().startswith("HEADLESS")
        monitors.append(
            MonitorInfo(
                name=name,
                width=int(item.get("width", 0)),
                height=int(item.get("height", 0)),
                refresh_rate=float(item.get("refreshRate", 60.0)),
                x=int(item.get("x", 0)),
                y=int(item.get("y", 0)),
                scale=float(item.get("scale", 1.0)),
                active_workspace=ws_id,
                focused=bool(item.get("focused", False)),
                is_headless=is_headless,
            )
        )
    return monitors


class DisplayManager:
    """Manages Hyprland virtual headless output and Weylus/Sunshine iPad streaming."""

    def __init__(self, config: DisplayConfig, runner: CommandRunner) -> None:
        self.config = config
        self.runner = runner
        self._sim_headless_active = False
        self._sim_weylus_running = False
        self._sim_sunshine_running = False
        self._sim_ipad_workspace = config.default_workspace

    def _parse_resolution(self) -> tuple[int, int, float]:
        raw = self.config.resolution.strip()
        rate = 60.0
        if "@" in raw:
            res_part, rate_part = raw.split("@", 1)
            try:
                rate = float(rate_part)
            except ValueError:
                rate = 60.0
        else:
            res_part = raw
        try:
            w_str, h_str = res_part.lower().split("x", 1)
            return int(w_str), int(h_str), rate
        except ValueError:
            return 1920, 1200, 60.0

    def _simulated_monitors_json(self) -> str:
        monitors: list[dict[str, object]] = [
            {
                "id": 0,
                "name": "eDP-1",
                "description": "Lenovo ThinkPad T480 Built-in Display",
                "width": 1920,
                "height": 1080,
                "refreshRate": 60.0,
                "x": 0,
                "y": 0,
                "scale": 1.0,
                "activeWorkspace": {"id": 1, "name": "1"},
                "focused": True,
            }
        ]
        if self._sim_headless_active:
            w, h, rate = self._parse_resolution()
            monitors.append(
                {
                    "id": 1,
                    "name": self.config.virtual_monitor,
                    "description": "Headless virtual output for iPad",
                    "width": w,
                    "height": h,
                    "refreshRate": rate,
                    "x": 1920,
                    "y": 0,
                    "scale": self.config.scale,
                    "activeWorkspace": {
                        "id": self._sim_ipad_workspace,
                        "name": str(self._sim_ipad_workspace),
                    },
                    "focused": False,
                }
            )
        return json.dumps(monitors)

    def detect_lan_ip(self) -> str:
        """Detect the host's primary LAN IPv4 address for iPad browser/Moonlight connection."""
        if self.runner.dry_run:
            return "192.168.1.42"
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.settimeout(0.5)
            sock.connect(("10.255.255.255", 1))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
        except OSError:
            pass
        finally:
            sock.close()
        return "127.0.0.1"

    def get_monitors(self) -> list[MonitorInfo]:
        """Query Hyprland monitors via `hyprctl monitors -j`."""
        rec = self.runner.run(
            ["hyprctl", "monitors", "-j"],
            mutating=False,
            simulated_stdout=self._simulated_monitors_json(),
            note="query-monitors",
            record_to_log=False,
        )
        if not rec.ok:
            return []
        return parse_hyprctl_monitors(rec.stdout, virtual_name=self.config.virtual_monitor)

    def is_weylus_running(self) -> bool:
        if self.runner.dry_run:
            return self._sim_weylus_running
        rec = self.runner.run(
            ["pgrep", "-x", "weylus"],
            mutating=False,
            record_to_log=False,
        )
        return rec.ok

    def is_sunshine_running(self) -> bool:
        if self.runner.dry_run:
            return self._sim_sunshine_running
        rec = self.runner.run(
            ["systemctl", "--user", "is-active", self.config.sunshine_service],
            mutating=False,
            record_to_log=False,
        )
        return rec.ok and rec.stdout.strip() == "active"

    def build_tips(self, lan_ip: str) -> list[str]:
        """Return practical Wayland/Hyprland + iPad troubleshooting tips."""
        port = self.config.weylus_port
        return [
            f"Weylus URL: open http://{lan_ip}:{port} in iPad Safari (same Wi-Fi / USB tethering).",
            f"Firewall: ensure TCP {port} (Weylus) or TCP/UDP 47984-48010 (Sunshine) is open "
            f"(e.g. `sudo ufw allow {port}/tcp`).",
            "Wayland capture: verify `xdg-desktop-portal-hyprland` & PipeWire are active for "
            "screen streaming and `uinput` permissions for stylus/touch input.",
            f"Sunshine + Moonlight: pair at https://{lan_ip}:47990 and select output "
            f"`{self.config.virtual_monitor}` for low-latency 60fps.",
        ]

    def get_status(self) -> DisplayStatus:
        """Assemble full iPad extended display telemetry."""
        monitors = self.get_monitors()
        headless_active = any(
            m.name == self.config.virtual_monitor or m.is_headless for m in monitors
        )
        lan_ip = self.detect_lan_ip()
        ipad_url = f"http://{lan_ip}:{self.config.weylus_port}"
        sunshine_url = f"https://{lan_ip}:47990"
        return DisplayStatus(
            monitors=monitors,
            headless_active=headless_active,
            virtual_monitor=self.config.virtual_monitor,
            lan_ip=lan_ip,
            weylus_running=self.is_weylus_running(),
            sunshine_running=self.is_sunshine_running(),
            ipad_url=ipad_url,
            sunshine_url=sunshine_url,
            tips=self.build_tips(lan_ip),
        )

    def build_enable_commands(self) -> list[list[str]]:
        """Build Hyprland commands to create and position the headless iPad display."""
        mon = self.config.virtual_monitor
        spec = f"{mon},{self.config.resolution},{self.config.position},{self.config.scale:g}"
        return [
            ["hyprctl", "output", "create", "headless", mon],
            ["hyprctl", "keyword", "monitor", spec],
        ]

    def enable_ipad_display(self) -> list[CommandRecord]:
        """Create and configure the virtual headless Hyprland output for iPad."""
        records: list[CommandRecord] = []
        for idx, cmd in enumerate(self.build_enable_commands()):
            note = "create-headless" if idx == 0 else "configure-monitor"
            rec = self.runner.run(
                cmd,
                mutating=True,
                simulated_stdout="ok",
                note=note,
            )
            records.append(rec)
        if all(r.ok for r in records) and self.runner.dry_run:
            self._sim_headless_active = True
        return records

    def disable_ipad_display(self) -> CommandRecord:
        """Remove the virtual headless Hyprland output."""
        cmd = ["hyprctl", "output", "remove", self.config.virtual_monitor]
        rec = self.runner.run(
            cmd,
            mutating=True,
            simulated_stdout="ok",
            note="remove-headless",
        )
        if rec.ok and self.runner.dry_run:
            self._sim_headless_active = False
        return rec

    def build_start_backend_command(self, backend: str | None = None) -> list[str]:
        """Build the start command for Weylus or Sunshine."""
        target = (backend or self.config.backend).lower()
        if target == "sunshine":
            return ["systemctl", "--user", "start", self.config.sunshine_service]
        if target == "weylus":
            return [
                "weylus",
                "--no-gui",
                "--bind-address",
                "0.0.0.0",
                "--web-port",
                str(self.config.weylus_port),
                "--try-uinput",
            ]
        raise ValueError(f"Unsupported display backend '{target}'. Use 'weylus' or 'sunshine'.")

    def start_backend(self, backend: str | None = None) -> CommandRecord:
        """Start Weylus (background daemon) or Sunshine (systemd user unit)."""
        target = (backend or self.config.backend).lower()
        cmd = self.build_start_backend_command(target)

        if target == "sunshine" or self.runner.dry_run:
            rec = self.runner.run(
                cmd,
                mutating=True,
                simulated_stdout=f"[dry-run] Started {target}: {shlex.join(cmd)}",
                note=f"start-{target}",
            )
            if rec.ok and self.runner.dry_run:
                if target == "weylus":
                    self._sim_weylus_running = True
                else:
                    self._sim_sunshine_running = True
            return rec

        # Live Weylus launch: spawn detached so TUI/CLI does not block.
        if not self.runner.has_binary("weylus"):
            return self.runner.run(cmd, mutating=True, note="start-weylus")
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return self.runner.record(
                CommandRecord(
                    timestamp=self.runner._now_iso(),
                    command=cmd,
                    dry_run=False,
                    returncode=0,
                    stdout=f"Started weylus (PID {proc.pid}) on port {self.config.weylus_port}",
                    stderr="",
                    duration_ms=1.0,
                    note="start-weylus",
                )
            )
        except OSError as exc:
            return self.runner.record(
                CommandRecord(
                    timestamp=self.runner._now_iso(),
                    command=cmd,
                    dry_run=False,
                    returncode=126,
                    stdout="",
                    stderr=str(exc),
                    duration_ms=1.0,
                    note="start-weylus",
                )
            )

    def stop_backend(self, backend: str | None = None) -> CommandRecord:
        """Stop Weylus or Sunshine."""
        target = (backend or self.config.backend).lower()
        if target == "sunshine":
            cmd = ["systemctl", "--user", "stop", self.config.sunshine_service]
        elif target == "weylus":
            cmd = ["pkill", "-x", "weylus"]
        else:
            raise ValueError(f"Unsupported display backend '{target}'. Use 'weylus' or 'sunshine'.")

        rec = self.runner.run(
            cmd,
            mutating=True,
            simulated_stdout=f"[dry-run] Stopped {target}",
            note=f"stop-{target}",
        )
        if rec.ok and self.runner.dry_run:
            if target == "weylus":
                self._sim_weylus_running = False
            else:
                self._sim_sunshine_running = False
        return rec

    def move_workspace_to_ipad(self, workspace: int | None = None) -> CommandRecord:
        """Move a Hyprland workspace onto the iPad virtual monitor."""
        ws = workspace if workspace is not None else self.config.default_workspace
        cmd = [
            "hyprctl",
            "dispatch",
            "moveworkspacetomonitor",
            str(ws),
            self.config.virtual_monitor,
        ]
        rec = self.runner.run(
            cmd,
            mutating=True,
            simulated_stdout=f"ok (moved workspace {ws} -> {self.config.virtual_monitor})",
            note="move-workspace",
        )
        if rec.ok and self.runner.dry_run:
            self._sim_ipad_workspace = ws
        return rec
