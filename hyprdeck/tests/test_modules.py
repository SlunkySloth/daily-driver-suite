"""Comprehensive unit tests for hyprdeck config, runner, modules, and CLI."""

from __future__ import annotations

import json
import signal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from rich.console import Console

from hyprdeck.cli import main as cli_main
from hyprdeck.config import (
    BatteryConfig,
    DisplayConfig,
    RecorderConfig,
    StorageConfig,
    load_config,
    save_default_config,
)
from hyprdeck.modules.display import DisplayManager, parse_hyprctl_monitors
from hyprdeck.modules.doctor import (
    DoctorManager,
    parse_lsblk_json,
    parse_shutdown_journal,
    parse_systemd_blame,
)
from hyprdeck.modules.recorder import RecorderManager
from hyprdeck.modules.storage import (
    StorageAndBatteryManager,
    directory_size_bytes,
    format_bytes,
    read_battery_sysfs,
)
from hyprdeck.runner import CommandRecord, CommandRunner

# ---------------------------------------------------------------------------
# Config tests
# ---------------------------------------------------------------------------


def test_config_save_and_load_roundtrip(tmp_path: Path) -> None:
    cfg_file = tmp_path / "hyprdeck" / "config.toml"
    written = save_default_config(cfg_file)
    assert written == cfg_file
    assert cfg_file.exists()

    with pytest.raises(FileExistsError):
        save_default_config(cfg_file, overwrite=False)

    loaded = load_config(cfg_file)
    assert loaded.display.virtual_monitor == "HEADLESS-IPAD"
    assert loaded.display.weylus_port == 1701
    assert loaded.display.default_workspace == 9
    assert loaded.storage.warn_threshold_pct == 80
    assert loaded.battery.internal_battery == "BAT0"
    assert loaded.battery.external_battery == "BAT1"
    assert loaded.battery.get_preset("desk-80").end_threshold == 80
    assert loaded.battery.get_preset("balanced-85").start_threshold == 50
    assert loaded.battery.get_preset("travel-100").end_threshold == 100


def test_config_custom_overrides_and_preset_aliases(tmp_path: Path) -> None:
    cfg_file = tmp_path / "custom.toml"
    cfg_file.write_text(
        """
[display]
virtual_monitor = "HEADLESS-PRO"
resolution = "2388x1668@60"
weylus_port = 1799
default_workspace = 7

[recorder]
output_dir = "/tmp/hyprdeck-test-videos"
audio_source = "custom_sink.monitor"

[storage]
warn_threshold_pct = 75
paccache_keep = 3
""",
        encoding="utf-8",
    )
    cfg = load_config(cfg_file)
    assert cfg.display.virtual_monitor == "HEADLESS-PRO"
    assert cfg.display.weylus_port == 1799
    assert cfg.display.default_workspace == 7
    assert cfg.recorder.audio_source == "custom_sink.monitor"
    assert cfg.storage.warn_threshold_pct == 75
    assert cfg.storage.paccache_keep == 3

    # Alias compatibility
    assert cfg.recorder.get_preset("region-clean").name == "region-slurp"
    assert cfg.recorder.get_preset("davinci-mkv").name == "lossless-mkv"
    with pytest.raises(KeyError):
        cfg.recorder.get_preset("nonexistent-preset")


# ---------------------------------------------------------------------------
# CommandRunner tests
# ---------------------------------------------------------------------------


def test_runner_dry_run_never_calls_subprocess() -> None:
    runner = CommandRunner(dry_run=True)
    received: list[CommandRecord] = []
    runner.add_listener(received.append)

    with patch("hyprdeck.runner.subprocess.run") as mock_run:
        rec = runner.run(["sudo", "paccache", "-rk2"], mutating=True)
        mock_run.assert_not_called()

    assert rec.dry_run is True
    assert rec.ok is True
    assert rec.command == ["sudo", "paccache", "-rk2"]
    assert "paccache -rk2" in rec.command_str
    assert len(runner.history) == 1
    assert len(received) == 1


def test_runner_live_missing_binary_and_safe_execution() -> None:
    runner = CommandRunner(dry_run=False)
    missing = runner.run(["definitely_not_a_real_binary_xyz_999"], mutating=True)
    assert missing.returncode == 127
    assert "not found" in missing.stderr.lower()

    fake_proc = MagicMock(returncode=0, stdout="hello world\n", stderr="")
    with (
        patch("hyprdeck.runner.shutil.which", return_value="/usr/bin/echo"),
        patch("hyprdeck.runner.subprocess.run", return_value=fake_proc) as mock_run,
    ):
        rec = runner.run(["echo", "hello world"], mutating=True)

    assert rec.ok is True
    assert rec.dry_run is False
    assert rec.stdout == "hello world"
    mock_run.assert_called_once()
    assert mock_run.call_args.kwargs["shell"] is False


# ---------------------------------------------------------------------------
# Display module tests
# ---------------------------------------------------------------------------


def test_parse_hyprctl_monitors() -> None:
    raw = json.dumps(
        [
            {
                "name": "eDP-1",
                "width": 1920,
                "height": 1080,
                "refreshRate": 60.02,
                "x": 0,
                "y": 0,
                "scale": 1.0,
                "activeWorkspace": {"id": 2},
                "focused": True,
            },
            {
                "name": "HEADLESS-IPAD",
                "width": 1920,
                "height": 1200,
                "refreshRate": 60.0,
                "x": 1920,
                "y": 0,
                "scale": 1.0,
                "activeWorkspace": {"id": 9},
                "focused": False,
            },
        ]
    )
    monitors = parse_hyprctl_monitors(raw)
    assert len(monitors) == 2
    assert monitors[0].name == "eDP-1"
    assert monitors[0].focused is True
    assert monitors[0].is_headless is False
    assert monitors[1].name == "HEADLESS-IPAD"
    assert monitors[1].is_headless is True
    assert monitors[1].active_workspace == 9


def test_display_manager_commands_and_dry_run_state() -> None:
    runner = CommandRunner(dry_run=True)
    mgr = DisplayManager(DisplayConfig(), runner)

    st0 = mgr.get_status()
    assert st0.headless_active is False
    assert st0.ipad_url.startswith("http://")
    assert ":1701" in st0.ipad_url
    assert len(st0.tips) >= 3

    enable_recs = mgr.enable_ipad_display()
    assert len(enable_recs) == 2
    assert enable_recs[0].command == ["hyprctl", "output", "create", "headless", "HEADLESS-IPAD"]
    assert enable_recs[1].command == [
        "hyprctl",
        "keyword",
        "monitor",
        "HEADLESS-IPAD,1920x1200@60,auto-right,1",
    ]
    assert mgr.get_status().headless_active is True

    ws_rec = mgr.move_workspace_to_ipad(9)
    assert ws_rec.command == [
        "hyprctl",
        "dispatch",
        "moveworkspacetomonitor",
        "9",
        "HEADLESS-IPAD",
    ]

    weylus_start = mgr.start_backend("weylus")
    assert weylus_start.command[:3] == ["weylus", "--no-gui", "--bind-address"]
    assert mgr.get_status().weylus_running is True

    sun_start = mgr.start_backend("sunshine")
    assert sun_start.command == ["systemctl", "--user", "start", "sunshine"]
    assert mgr.get_status().sunshine_running is True

    mgr.stop_backend("weylus")
    mgr.stop_backend("sunshine")
    off_rec = mgr.disable_ipad_display()
    assert off_rec.command == ["hyprctl", "output", "remove", "HEADLESS-IPAD"]
    assert mgr.get_status().headless_active is False


# ---------------------------------------------------------------------------
# Recorder module tests
# ---------------------------------------------------------------------------


def test_recorder_presets_and_dry_run_lifecycle(tmp_path: Path) -> None:
    runner = CommandRunner(dry_run=True)
    cfg = RecorderConfig(output_dir=str(tmp_path))
    mgr = RecorderManager(cfg, runner)

    cmd_yt, path_yt = mgr.build_command("youtube-1080p60")
    assert cmd_yt[0] == "wf-recorder"
    assert "-x" in cmd_yt and "yuv420p" in cmd_yt
    assert any(arg.startswith("--audio=") for arg in cmd_yt)
    assert path_yt.suffix == ".mp4"

    cmd_silent, _ = mgr.build_command("fullscreen-silent")
    assert not any(arg.startswith("--audio=") for arg in cmd_silent)

    cmd_mkv, path_mkv = mgr.build_command("lossless-mkv")
    assert path_mkv.suffix == ".mkv"
    assert "crf=0" in cmd_mkv

    # Slurp preset triggers slurp selection and passes -g
    session, start_rec = mgr.start_recording("region-slurp")
    assert session is not None and session.active is True
    assert "-g" in start_rec.command
    assert mgr.is_recording() is True

    stop_rec = mgr.stop_recording()
    assert stop_rec.command == ["kill", "-INT", str(session.pid)]
    assert mgr.is_recording() is False

    # Recording file inventory
    sample = tmp_path / "demo_clip.mp4"
    sample.write_bytes(b"0" * 4096)
    files = mgr.list_recordings()
    assert len(files) == 1
    assert files[0].name == "demo_clip.mp4"
    assert files[0].size_bytes == 4096


def test_recorder_live_stop_sends_sigint(tmp_path: Path) -> None:
    runner = CommandRunner(dry_run=False)
    cfg = RecorderConfig(output_dir=str(tmp_path), audio_source="test.monitor")
    mgr = RecorderManager(cfg, runner)

    mock_proc = MagicMock()
    mock_proc.pid = 7777
    mock_proc.poll.return_value = None

    with (
        patch.object(runner, "has_binary", return_value=True),
        patch("hyprdeck.modules.recorder.subprocess.Popen", return_value=mock_proc),
    ):
        session, rec = mgr.start_recording("youtube-1080p60")
        assert session is not None
        assert rec.ok is True
        assert mgr.is_recording() is True

        stop_rec = mgr.stop_recording()

    mock_proc.send_signal.assert_called_once_with(signal.SIGINT)
    mock_proc.wait.assert_called_once()
    assert stop_rec.ok is True
    assert stop_rec.command == ["kill", "-INT", "7777"]
    assert mgr.is_recording() is False


# ---------------------------------------------------------------------------
# Storage & ThinkPad T480 Battery tests
# ---------------------------------------------------------------------------


def test_storage_cache_scanner_and_cleanup(tmp_path: Path) -> None:
    # Build synthetic home caches
    (tmp_path / ".cache" / "pip").mkdir(parents=True)
    (tmp_path / ".cache" / "pip" / "wheel.whl").write_bytes(b"x" * 2048)
    (tmp_path / ".npm").mkdir(parents=True)
    (tmp_path / ".npm" / "pkg.tgz").write_bytes(b"y" * 1024)
    (tmp_path / ".gradle" / "caches").mkdir(parents=True)
    (tmp_path / ".gradle" / "caches" / "data.bin").write_bytes(b"z" * 512)

    assert directory_size_bytes(tmp_path / ".cache" / "pip") == 2048
    assert directory_size_bytes(tmp_path / "does-not-exist") == 0
    assert format_bytes(1536) == "1.5 KiB"

    runner = CommandRunner(dry_run=True)
    mgr = StorageAndBatteryManager(StorageConfig(), BatteryConfig(), runner)

    disk = mgr.get_disk_summary("/")
    assert disk.total_bytes > 0
    assert disk.status in {"ok", "warn", "critical"}

    targets = {t.key: t for t in mgr.scan_caches(home=tmp_path)}
    assert targets["pip"].size_bytes == 2048
    assert targets["npm"].size_bytes == 1024
    assert targets["gradle"].size_bytes == 512
    assert targets["ollama"].exists is False

    rec = mgr.clean_cache("pacman", home=tmp_path)
    assert rec.command == ["sudo", "paccache", "-rk2"]
    assert rec.dry_run is True


def test_thinkpad_t480_dual_battery_sysfs_and_presets(tmp_path: Path) -> None:
    # Create mock ThinkPad T480 sysfs for BAT0 (internal 24Wh) and BAT1 (external 48Wh)
    bat0 = tmp_path / "BAT0"
    bat1 = tmp_path / "BAT1"
    bat0.mkdir()
    bat1.mkdir()

    for name, val in {
        "present": "1",
        "status": "Not charging",
        "capacity": "75",
        "energy_now": "15000000",
        "energy_full": "20000000",
        "energy_full_design": "24000000",
        "charge_control_start_threshold": "40",
        "charge_control_end_threshold": "80",
    }.items():
        (bat0 / name).write_text(val, encoding="utf-8")

    for name, val in {
        "present": "1",
        "status": "Discharging",
        "capacity": "80",
        "energy_now": "32000000",
        "energy_full": "40000000",
        "energy_full_design": "48000000",
        "charge_control_start_threshold": "40",
        "charge_control_end_threshold": "80",
    }.items():
        (bat1 / name).write_text(val, encoding="utf-8")

    b0 = read_battery_sysfs("BAT0", "Internal", tmp_path)
    assert b0 is not None
    assert b0.health_pct == pytest.approx(83.3, abs=0.1)
    assert b0.start_threshold == 40
    assert b0.end_threshold == 80

    runner = CommandRunner(dry_run=True)
    bat_cfg = BatteryConfig(sysfs_root=str(tmp_path))
    mgr = StorageAndBatteryManager(StorageConfig(), bat_cfg, runner)

    overview = mgr.get_battery_overview()
    assert overview.simulated is False
    assert len(overview.batteries) == 2
    # Weighted capacity: (15 + 32) / (20 + 40) = 47/60 = 78.3% -> 78%
    assert overview.combined_capacity_pct == 78
    assert overview.overall_status == "Discharging"
    assert overview.active_preset == "desk-80"

    # Apply travel-100 preset
    recs = mgr.apply_battery_preset("travel-100")
    assert len(recs) == 2
    assert recs[0].command == ["sudo", "tlp", "setcharge", "95", "100", "BAT0"]
    assert recs[1].command == ["sudo", "tlp", "setcharge", "95", "100", "BAT1"]

    # Missing sysfs falls back gracefully to simulated T480 dual batteries
    missing_overview = mgr.get_battery_overview(sysfs_root=tmp_path / "missing")
    assert missing_overview.simulated is True
    assert len(missing_overview.batteries) == 2


# ---------------------------------------------------------------------------
# Doctor module tests
# ---------------------------------------------------------------------------


def test_doctor_parsers_lsblk_blame_and_shutdown_journal() -> None:
    lsblk_sample = json.dumps(
        {
            "blockdevices": [
                {
                    "name": "nvme0n1",
                    "size": "238.5G",
                    "rm": False,
                    "tran": "nvme",
                    "model": "Samsung NVMe",
                    "children": [
                        {
                            "name": "nvme0n1p2",
                            "label": "arch",
                            "fstype": "ext4",
                            "size": "238G",
                            "mountpoint": "/",
                            "rm": False,
                        }
                    ],
                },
                {
                    "name": "sdb",
                    "size": "500G",
                    "rm": True,
                    "tran": "usb",
                    "model": "SanDisk Extreme",
                    "children": [
                        {
                            "name": "sdb1",
                            "label": "BACKUP",
                            "fstype": "ntfs",
                            "size": "465G",
                            "mountpoint": None,
                            "rm": True,
                        }
                    ],
                },
            ]
        }
    )
    devices = parse_lsblk_json(lsblk_sample)
    assert len(devices) == 2
    external = [d for d in devices if d.is_external]
    assert len(external) == 1
    assert external[0].device_path == "/dev/sdb1"
    assert external[0].fstype == "ntfs"
    assert external[0].model == "SanDisk Extreme"

    blame = """\
1min 12.500s NetworkManager-wait-online.service
 4.250s docker.service
 750ms tlp.service
"""
    slow = parse_systemd_blame(blame)
    assert slow[0] == (72.5, "NetworkManager-wait-online.service")
    assert slow[1] == (4.25, "docker.service")
    assert slow[2] == (0.75, "tlp.service")

    journal = "\n".join(
        [
            "Dec 27 23:00:01 t480 systemd[1]: A stop job is running for "
            "Docker Application Container Engine (1min 30s)",
            "Dec 27 23:01:31 t480 systemd[1]: docker.service: Stopping timed out. Killing.",
            "Dec 27 23:01:32 t480 systemd[1]: Failed unmounting /run/media/user/BACKUP.",
            "Dec 27 23:01:32 t480 umount[1234]: umount: /run/media/user/BACKUP: target is busy.",
            "Dec 27 23:01:33 t480 systemd[1]: Timed out waiting for device /dev/disk/by-uuid/1234.",
            "Dec 27 23:01:34 t480 kernel: watchdog: watchdog0: watchdog did not stop!",
        ]
    )
    findings = parse_shutdown_journal(journal)
    categories = {f.category for f in findings}
    assert {
        "shutdown-hang",
        "stop-timeout",
        "unmount-failed",
        "mount-busy",
        "device-timeout",
        "watchdog",
    }.issubset(categories)


def test_doctor_manager_actions() -> None:
    runner = CommandRunner(dry_run=True)
    doc = DoctorManager(runner)

    report = doc.run_full_diagnosis()
    assert len(report.devices) >= 1
    assert report.printer.cups_active is True
    assert len(report.findings) >= 1

    m_rec = doc.mount_drive("/dev/sda1")
    assert m_rec.command == ["udisksctl", "mount", "-b", "/dev/sda1"]
    u_rec = doc.unmount_drive("/dev/sda1")
    assert u_rec.command == ["udisksctl", "unmount", "-b", "/dev/sda1"]
    n_rec = doc.repair_ntfs("sda1")
    assert n_rec.command == ["sudo", "ntfsfix", "/dev/sda1"]
    c_rec = doc.restart_cups()
    assert c_rec.command == ["sudo", "systemctl", "restart", "cups"]
    q_rec = doc.clear_print_queue()
    assert q_rec.command == ["cancel", "-a"]


# ---------------------------------------------------------------------------
# CLI subcommand tests
# ---------------------------------------------------------------------------


def test_cli_subcommands_dry_run(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.toml"
    console = Console(record=True, width=120)

    assert cli_main(["--config", str(cfg_path), "init-config"], console=console) == 0
    assert cfg_path.exists()

    assert cli_main(["--dry-run", "--config", str(cfg_path), "status"], console=console) == 0
    assert cli_main(["--dry-run", "--config", str(cfg_path), "doctor"], console=console) == 0
    assert (
        cli_main(["--dry-run", "--config", str(cfg_path), "display", "ipad-on"], console=console)
        == 0
    )
    assert (
        cli_main(
            ["--dry-run", "--config", str(cfg_path), "display", "move-ws", "9"], console=console
        )
        == 0
    )
    assert (
        cli_main(["--dry-run", "--config", str(cfg_path), "record", "presets"], console=console)
        == 0
    )
    assert (
        cli_main(
            ["--dry-run", "--config", str(cfg_path), "record", "start", "youtube-1080p60"],
            console=console,
        )
        == 0
    )
    assert (
        cli_main(["--dry-run", "--config", str(cfg_path), "record", "stop"], console=console) == 0
    )
    assert (
        cli_main(["--dry-run", "--config", str(cfg_path), "storage", "scan"], console=console) == 0
    )
    assert (
        cli_main(
            ["--dry-run", "--config", str(cfg_path), "storage", "clean", "pacman"], console=console
        )
        == 0
    )
    assert (
        cli_main(
            ["--dry-run", "--config", str(cfg_path), "storage", "battery", "desk-80"],
            console=console,
        )
        == 0
    )

    output = console.export_text()
    assert "HYPRDECK" in output
    assert "HEADLESS-IPAD" in output
    assert "paccache -rk2" in output
    assert "tlp setcharge 40 80 BAT0" in output
