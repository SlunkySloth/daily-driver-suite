"""YouTube & Wayland screen recording studio powered by wf-recorder + slurp."""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from hyprdeck.config import RecorderConfig, RecordingPreset
from hyprdeck.runner import CommandRecord, CommandRunner

VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".mkv", ".webm", ".mov"})


@dataclass
class RecordingSession:
    """Represents an active or recently stopped wf-recorder session."""

    pid: int
    preset: str
    output_path: Path
    started_at: str
    command: list[str]
    active: bool = True
    dry_run: bool = False


@dataclass(frozen=True)
class RecordingFile:
    """Metadata for a recording stored on disk."""

    path: Path
    name: str
    size_bytes: int
    modified_at: str
    duration_sec: float | None = None

    @property
    def size_human(self) -> str:
        size = float(self.size_bytes)
        for unit in ("B", "KiB", "MiB", "GiB"):
            if size < 1024.0 or unit == "GiB":
                return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
            size /= 1024.0
        return f"{self.size_bytes} B"

    @property
    def duration_human(self) -> str:
        if self.duration_sec is None:
            return "—"
        total = int(round(self.duration_sec))
        mins, secs = divmod(total, 60)
        hours, mins = divmod(mins, 60)
        if hours:
            return f"{hours}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"


class RecorderManager:
    """Controls wf-recorder + slurp presets, SIGINT finalization, and output inventory."""

    def __init__(self, config: RecorderConfig, runner: CommandRunner) -> None:
        self.config = config
        self.runner = runner
        self._active_session: RecordingSession | None = None
        self._active_proc: subprocess.Popen[str] | None = None

    @property
    def active_session(self) -> RecordingSession | None:
        if self._active_proc is not None and self._active_proc.poll() is not None:
            if self._active_session is not None:
                self._active_session.active = False
            self._active_proc = None
        return self._active_session

    def is_recording(self) -> bool:
        session = self.active_session
        return session is not None and session.active

    def list_presets(self) -> list[RecordingPreset]:
        return list(self.config.presets.values())

    def get_preset(self, name: str) -> RecordingPreset:
        return self.config.get_preset(name)

    def detect_audio_source(self) -> str:
        """Detect PipeWire/PulseAudio default sink monitor when set to `auto`."""
        if self.config.audio_source and self.config.audio_source != "auto":
            return self.config.audio_source
        rec = self.runner.run(
            ["pactl", "get-default-sink"],
            mutating=False,
            simulated_stdout="alsa_output.pci-0000_00_1f.3.analog-stereo",
            note="detect-audio",
            record_to_log=False,
        )
        if rec.ok and rec.stdout.strip():
            sink = rec.stdout.strip().splitlines()[0].strip()
            return sink if sink.endswith(".monitor") else f"{sink}.monitor"
        return "default"

    def generate_output_path(self, preset: RecordingPreset) -> Path:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"hyprdeck_{preset.name}_{stamp}.{preset.extension}"
        return self.config.resolved_output_dir() / filename

    def build_command(
        self,
        preset_name: str,
        *,
        output_path: Path | None = None,
        geometry: str | None = None,
        audio_source: str | None = None,
    ) -> tuple[list[str], Path]:
        """Build exact `wf-recorder` argument vector for a given preset."""
        preset = self.get_preset(preset_name)
        target_path = output_path or self.generate_output_path(preset)

        cmd: list[str] = ["wf-recorder", "-c", preset.codec]
        if preset.pixel_format:
            cmd.extend(["-x", preset.pixel_format])
        if preset.framerate:
            cmd.extend(["-r", str(preset.framerate)])
        if preset.extra_args:
            cmd.extend(preset.extra_args)
        if geometry:
            cmd.extend(["-g", geometry])
        if preset.audio:
            src = audio_source or self.detect_audio_source()
            cmd.append(f"--audio={src}")
        cmd.extend(["-f", str(target_path)])
        return cmd, target_path

    def select_region(self) -> CommandRecord:
        """Run `slurp` interactively to capture a Wayland screen region."""
        return self.runner.run(
            ["slurp"],
            timeout=60.0,
            mutating=False,
            simulated_stdout="160,90 1600x900",
            note="slurp-region",
        )

    def start_recording(
        self,
        preset_name: str | None = None,
        *,
        geometry: str | None = None,
        output_path: Path | None = None,
    ) -> tuple[RecordingSession | None, CommandRecord]:
        """Start a new wf-recorder session (or simulate in dry-run mode)."""
        if self.is_recording():
            assert self._active_session is not None
            rec = self.runner.record(
                CommandRecord(
                    timestamp=self.runner._now_iso(),
                    command=["wf-recorder"],
                    dry_run=self.runner.dry_run,
                    returncode=1,
                    stdout="",
                    stderr=(
                        f"Recording already active (PID {self._active_session.pid}). Stop first."
                    ),
                    duration_ms=0.0,
                    note="record-busy",
                )
            )
            return self._active_session, rec

        chosen = preset_name or self.config.default_preset
        preset = self.get_preset(chosen)

        chosen_geom = geometry
        if preset.use_slurp and not chosen_geom:
            slurp_rec = self.select_region()
            if not slurp_rec.ok or not slurp_rec.stdout.strip():
                return None, slurp_rec
            chosen_geom = slurp_rec.stdout.strip().splitlines()[0].strip()

        cmd, target_path = self.build_command(
            preset.name,
            output_path=output_path,
            geometry=chosen_geom,
        )

        if self.runner.dry_run:
            rec = self.runner.run(
                cmd,
                mutating=True,
                simulated_stdout=f"[dry-run] Recording ({preset.name}) -> {target_path}",
                note=f"record-start:{preset.name}",
            )
            session = RecordingSession(
                pid=42420,
                preset=preset.name,
                output_path=target_path,
                started_at=rec.timestamp,
                command=cmd,
                active=True,
                dry_run=True,
            )
            self._active_session = session
            return session, rec

        if not self.runner.has_binary("wf-recorder"):
            rec = self.runner.run(cmd, mutating=True, note=f"record-start:{preset.name}")
            return None, rec

        target_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as exc:
            rec = self.runner.record(
                CommandRecord(
                    timestamp=self.runner._now_iso(),
                    command=cmd,
                    dry_run=False,
                    returncode=126,
                    stdout="",
                    stderr=str(exc),
                    duration_ms=1.0,
                    note=f"record-start:{preset.name}",
                )
            )
            return None, rec

        self._active_proc = proc
        session = RecordingSession(
            pid=proc.pid,
            preset=preset.name,
            output_path=target_path,
            started_at=self.runner._now_iso(),
            command=cmd,
            active=True,
            dry_run=False,
        )
        self._active_session = session
        rec = self.runner.record(
            CommandRecord(
                timestamp=session.started_at,
                command=cmd,
                dry_run=False,
                returncode=0,
                stdout=f"Recording started (PID {proc.pid}) -> {target_path}",
                stderr="",
                duration_ms=1.0,
                note=f"record-start:{preset.name}",
            )
        )
        return session, rec

    def stop_recording(self) -> CommandRecord:
        """Stop an active wf-recorder cleanly via SIGINT so MP4 moov atom finalizes."""
        session = self.active_session
        if session is None or not session.active:
            return self.runner.run(
                ["pkill", "-INT", "-x", "wf-recorder"],
                mutating=True,
                simulated_stdout="[dry-run] No tracked session; would send SIGINT to wf-recorder",
                note="record-stop-fallback",
            )

        stop_cmd = ["kill", "-INT", str(session.pid)]
        if session.dry_run or self.runner.dry_run:
            session.active = False
            self._active_proc = None
            return self.runner.run(
                stop_cmd,
                mutating=True,
                simulated_stdout=(
                    f"[dry-run] Sent SIGINT to PID {session.pid}; "
                    f"finalized {session.output_path.name}"
                ),
                note="record-stop-sigint",
            )

        stderr_msg = ""
        returncode = 0
        try:
            if self._active_proc is not None:
                self._active_proc.send_signal(signal.SIGINT)
                try:
                    self._active_proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    self._active_proc.terminate()
                    stderr_msg = "wf-recorder did not exit within 5s after SIGINT; sent SIGTERM"
            else:
                os.kill(session.pid, signal.SIGINT)
        except ProcessLookupError:
            stderr_msg = f"Process {session.pid} already exited"
        except OSError as exc:
            returncode = 1
            stderr_msg = str(exc)
        finally:
            session.active = False
            self._active_proc = None

        return self.runner.record(
            CommandRecord(
                timestamp=self.runner._now_iso(),
                command=stop_cmd,
                dry_run=False,
                returncode=returncode,
                stdout=(
                    f"Sent SIGINT to PID {session.pid}; finalized {session.output_path}"
                    if returncode == 0
                    else ""
                ),
                stderr=stderr_msg,
                duration_ms=5.0,
                note="record-stop-sigint",
            )
        )

    def _probe_duration(self, path: Path) -> float | None:
        if self.runner.dry_run or not self.runner.has_binary("ffprobe"):
            return None
        rec = self.runner.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            timeout=5.0,
            mutating=False,
            record_to_log=False,
        )
        if not rec.ok:
            return None
        try:
            return float(rec.stdout.strip())
        except ValueError:
            return None

    def list_recordings(self, limit: int = 20) -> list[RecordingFile]:
        """List recent recordings from output_dir with size and duration metadata."""
        out_dir = self.config.resolved_output_dir()
        if not out_dir.exists() or not out_dir.is_dir():
            return []

        entries: list[tuple[float, Path]] = []
        try:
            for item in out_dir.iterdir():
                if item.is_file() and item.suffix.lower() in VIDEO_EXTENSIONS:
                    try:
                        entries.append((item.stat().st_mtime, item))
                    except OSError:
                        continue
        except OSError:
            return []

        entries.sort(key=lambda pair: pair[0], reverse=True)
        results: list[RecordingFile] = []
        for mtime, path in entries[:limit]:
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            modified = datetime.fromtimestamp(mtime, tz=UTC).astimezone().strftime("%Y-%m-%d %H:%M")
            results.append(
                RecordingFile(
                    path=path,
                    name=path.name,
                    size_bytes=size,
                    modified_at=modified,
                    duration_sec=self._probe_duration(path),
                )
            )
        return results

    def format_command_preview(self, preset_name: str) -> str:
        """Return a human-readable shell preview string for a preset."""
        cmd, _ = self.build_command(preset_name)
        return shlex.join(cmd)
