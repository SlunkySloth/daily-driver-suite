"""Safe command execution, environment probing, and structured audit logging."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(frozen=True)
class CommandRecord:
    """Structured record of an executed or simulated system command."""

    timestamp: str
    command: list[str]
    dry_run: bool
    returncode: int
    stdout: str
    stderr: str
    duration_ms: float
    note: str = ""

    @property
    def command_str(self) -> str:
        return shlex.join(self.command)

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass(frozen=True)
class EnvironmentInfo:
    """Host capability snapshot for Arch Linux + Hyprland + ThinkPad T480."""

    platform: str
    is_linux: bool
    is_hyprland: bool
    hyprland_signature: str | None
    binaries: dict[str, str | None] = field(default_factory=dict)

    @property
    def should_recommend_dry_run(self) -> bool:
        return not (self.is_linux and self.is_hyprland)


PROBED_BINARIES: tuple[str, ...] = (
    "hyprctl",
    "wf-recorder",
    "slurp",
    "weylus",
    "sunshine",
    "pactl",
    "paccache",
    "docker",
    "tlp",
    "udisksctl",
    "lsblk",
    "ntfsfix",
    "systemctl",
    "journalctl",
    "systemd-analyze",
    "lpstat",
    "cancel",
    "hp-check",
    "ffprobe",
    "lsusb",
)


class CommandRunner:
    """Executes host commands safely with audit history and dry-run simulation."""

    def __init__(
        self,
        dry_run: bool | None = None,
        *,
        auto_safe: bool = True,
        max_history: int = 200,
    ) -> None:
        self._max_history = max_history
        self._history: list[CommandRecord] = []
        self._listeners: list[Callable[[CommandRecord], None]] = []
        self._env_info = self.probe_environment()

        if dry_run is None:
            self.dry_run = auto_safe and self._env_info.should_recommend_dry_run
            self.auto_safe_triggered = self.dry_run
        else:
            self.dry_run = dry_run
            self.auto_safe_triggered = False

    @property
    def env_info(self) -> EnvironmentInfo:
        return self._env_info

    @property
    def history(self) -> list[CommandRecord]:
        return list(self._history)

    def add_listener(self, callback: Callable[[CommandRecord], None]) -> None:
        """Subscribe to new CommandRecord events."""
        self._listeners.append(callback)

    def has_binary(self, name: str) -> bool:
        """Return True if an executable exists on PATH."""
        return shutil.which(name) is not None

    def is_hyprland_live(self) -> bool:
        """Return True when running inside a live Hyprland session."""
        return bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")) and self.has_binary("hyprctl")

    def probe_environment(self) -> EnvironmentInfo:
        """Inspect host OS, Hyprland signature, and installed tooling."""
        sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
        bins = {name: shutil.which(name) for name in PROBED_BINARIES}
        is_linux = sys.platform.startswith("linux")
        is_hyprland = bool(sig) and bins.get("hyprctl") is not None
        return EnvironmentInfo(
            platform=sys.platform,
            is_linux=is_linux,
            is_hyprland=is_hyprland,
            hyprland_signature=sig,
            binaries=bins,
        )

    def _now_iso(self) -> str:
        return datetime.now(UTC).astimezone().strftime("%H:%M:%S")

    def record(self, entry: CommandRecord) -> CommandRecord:
        """Append a record to the bounded audit log and notify listeners."""
        self._history.append(entry)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history :]
        for listener in self._listeners:
            listener(entry)
        return entry

    def run(
        self,
        args: list[str],
        *,
        timeout: float = 15.0,
        mutating: bool = True,
        simulated_stdout: str = "",
        simulated_stderr: str = "",
        simulated_returncode: int = 0,
        note: str = "",
        record_to_log: bool = True,
    ) -> CommandRecord:
        """Execute a command safely with `shell=False`, or simulate in dry-run mode."""
        if not args:
            raise ValueError("Command args must not be empty.")

        cmd = [str(part) for part in args]
        started = time.perf_counter()

        if self.dry_run and (mutating or simulated_stdout or simulated_stderr):
            elapsed = (time.perf_counter() - started) * 1000.0
            stdout = simulated_stdout or f"[dry-run] Would execute: {shlex.join(cmd)}"
            entry = CommandRecord(
                timestamp=self._now_iso(),
                command=cmd,
                dry_run=True,
                returncode=simulated_returncode,
                stdout=stdout,
                stderr=simulated_stderr,
                duration_ms=round(elapsed, 2),
                note=note or ("simulated" if not mutating else "dry-run"),
            )
            return self.record(entry) if record_to_log else entry

        binary = cmd[0]
        if shutil.which(binary) is None:
            elapsed = (time.perf_counter() - started) * 1000.0
            entry = CommandRecord(
                timestamp=self._now_iso(),
                command=cmd,
                dry_run=self.dry_run,
                returncode=127,
                stdout="",
                stderr=f"Binary not found on PATH: {binary}",
                duration_ms=round(elapsed, 2),
                note=note or "missing-binary",
            )
            return self.record(entry) if record_to_log else entry

        try:
            proc = subprocess.run(
                cmd,
                shell=False,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            elapsed = (time.perf_counter() - started) * 1000.0
            entry = CommandRecord(
                timestamp=self._now_iso(),
                command=cmd,
                dry_run=False,
                returncode=proc.returncode,
                stdout=proc.stdout.strip(),
                stderr=proc.stderr.strip(),
                duration_ms=round(elapsed, 2),
                note=note,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed = (time.perf_counter() - started) * 1000.0
            entry = CommandRecord(
                timestamp=self._now_iso(),
                command=cmd,
                dry_run=False,
                returncode=124,
                stdout=(exc.stdout or "").strip() if isinstance(exc.stdout, str) else "",
                stderr=f"Command timed out after {timeout:.1f}s",
                duration_ms=round(elapsed, 2),
                note=note or "timeout",
            )
        except OSError as exc:
            elapsed = (time.perf_counter() - started) * 1000.0
            entry = CommandRecord(
                timestamp=self._now_iso(),
                command=cmd,
                dry_run=False,
                returncode=126,
                stdout="",
                stderr=str(exc),
                duration_ms=round(elapsed, 2),
                note=note or "os-error",
            )

        return self.record(entry) if record_to_log else entry
