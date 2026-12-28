"""Systemd boot/shutdown-hang doctor, USB/NTFS drive tools, and CUPS/HPLIP inspector."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from hyprdeck.runner import CommandRecord, CommandRunner


@dataclass(frozen=True)
class BlockDevice:
    """Single block device / partition from lsblk."""

    name: str
    device_path: str
    label: str
    fstype: str
    size: str
    mountpoint: str | None
    removable: bool
    transport: str
    model: str
    is_external: bool


@dataclass(frozen=True)
class PrinterStatus:
    """CUPS & HP USB printer diagnostic snapshot."""

    cups_active: bool
    cups_state: str
    default_printer: str | None
    printers: list[str]
    usb_printers: list[str]
    issues: list[str]


@dataclass(frozen=True)
class SystemdFinding:
    """Actionable boot or shutdown-hang diagnostic finding."""

    severity: str  # "critical" | "warn" | "info"
    category: str
    unit: str
    summary: str
    evidence: str
    suggestion: str


@dataclass(frozen=True)
class DoctorReport:
    """Aggregated peripheral & systemd doctor report."""

    devices: list[BlockDevice]
    printer: PrinterStatus
    slow_services: list[tuple[float, str]]
    findings: list[SystemdFinding]


def parse_lsblk_json(raw_json: str) -> list[BlockDevice]:
    """Parse `lsblk -J -o NAME,LABEL,FSTYPE,SIZE,MOUNTPOINT,RM,TRAN,MODEL` output."""
    if not raw_json.strip():
        return []
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError:
        return []

    roots = data.get("blockdevices")
    if not isinstance(roots, list):
        return []

    devices: list[BlockDevice] = []

    def _walk(
        node: dict[str, object], parent_tran: str, parent_rm: bool, parent_model: str
    ) -> None:
        name = str(node.get("name") or "")
        tran = str(node.get("tran") or parent_tran or "").lower()
        rm_raw = node.get("rm")
        rm = bool(rm_raw) if rm_raw is not None else parent_rm
        model = str(node.get("model") or parent_model or "").strip()
        fstype = str(node.get("fstype") or "").strip()
        label = str(node.get("label") or "").strip()
        size = str(node.get("size") or "").strip()
        mp = node.get("mountpoint")
        mountpoint = str(mp) if mp else None
        is_external = tran == "usb" or rm

        children = node.get("children")
        if isinstance(children, list) and children:
            for child in children:
                if isinstance(child, dict):
                    _walk(child, tran, rm, model)
            # Include parent only if it has a filesystem directly without mounted partitions
            if fstype:
                devices.append(
                    BlockDevice(
                        name=name,
                        device_path=f"/dev/{name}",
                        label=label,
                        fstype=fstype,
                        size=size,
                        mountpoint=mountpoint,
                        removable=rm,
                        transport=tran or "unknown",
                        model=model,
                        is_external=is_external,
                    )
                )
        elif name:
            devices.append(
                BlockDevice(
                    name=name,
                    device_path=f"/dev/{name}",
                    label=label,
                    fstype=fstype,
                    size=size,
                    mountpoint=mountpoint,
                    removable=rm,
                    transport=tran or "unknown",
                    model=model,
                    is_external=is_external,
                )
            )

    for item in roots:
        if isinstance(item, dict):
            _walk(item, "", False, "")
    return devices


_BLAME_LINE_RE = re.compile(
    r"^\s*(?:(?P<mins>\d+)min\s+)?(?:(?P<secs>\d+(?:\.\d+)?)s|(?P<ms>\d+(?:\.\d+)?)ms)\s+(?P<unit>\S+)"
)


def parse_systemd_blame(raw_text: str, limit: int = 8) -> list[tuple[float, str]]:
    """Parse `systemd-analyze blame` lines into sorted (seconds, unit) tuples."""
    parsed: list[tuple[float, str]] = []
    for line in raw_text.splitlines():
        match = _BLAME_LINE_RE.match(line)
        if not match:
            continue
        mins = float(match.group("mins") or 0.0)
        secs = float(match.group("secs") or 0.0)
        ms = float(match.group("ms") or 0.0)
        total_sec = round(mins * 60.0 + secs + (ms / 1000.0), 3)
        parsed.append((total_sec, match.group("unit")))
    parsed.sort(key=lambda pair: pair[0], reverse=True)
    return parsed[:limit]


_STOP_JOB_RE = re.compile(r"A stop job is running for\s+(.+?)(?:\s*\(|\s*$)", re.IGNORECASE)
_TIMEOUT_DEV_RE = re.compile(r"Timed out waiting for device\s+(.+)", re.IGNORECASE)
_TIMEOUT_STOP_RE = re.compile(r"([A-Za-z0-9_.@-]+\.service):\s+Stopping timed out", re.IGNORECASE)
_UNMOUNT_FAIL_RE = re.compile(r"Failed unmounting\s+(.+)", re.IGNORECASE)
_BUSY_TARGET_RE = re.compile(r"umount:\s+(.+?):\s+target is busy", re.IGNORECASE)
_WATCHDOG_RE = re.compile(r"watchdog.*did not stop|Hardware watchdog", re.IGNORECASE)


def parse_shutdown_journal(raw_text: str) -> list[SystemdFinding]:
    """Analyze previous-boot journal lines for shutdown hangs and timeout root causes."""
    findings: list[SystemdFinding] = []
    seen_keys: set[tuple[str, str]] = set()

    def _add(
        severity: str,
        category: str,
        unit: str,
        summary: str,
        evidence: str,
        suggestion: str,
    ) -> None:
        key = (category, unit)
        if key in seen_keys:
            return
        seen_keys.add(key)
        findings.append(
            SystemdFinding(
                severity=severity,
                category=category,
                unit=unit,
                summary=summary,
                evidence=evidence.strip()[:160],
                suggestion=suggestion,
            )
        )

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        if match := _STOP_JOB_RE.search(stripped):
            unit = match.group(1).strip()
            _add(
                "critical",
                "shutdown-hang",
                unit,
                f"90s stop job delay triggered by {unit}",
                stripped,
                f"Inspect `systemctl status {unit}` or lower DefaultTimeoutStopSec=15s "
                "in /etc/systemd/system.conf.d/timeout.conf.",
            )
            continue

        if match := _TIMEOUT_STOP_RE.search(stripped):
            unit = match.group(1).strip()
            _add(
                "critical",
                "stop-timeout",
                unit,
                f"Service {unit} timed out during shutdown and was SIGKILLed",
                stripped,
                f"Check lingering child processes or set TimeoutStopSec=10s override for {unit}.",
            )
            continue

        if match := _UNMOUNT_FAIL_RE.search(stripped):
            target = match.group(1).strip()
            _add(
                "warn",
                "unmount-failed",
                target,
                f"Filesystem unmount failed during shutdown ({target})",
                stripped,
                "Unmount external USB/NTFS drives via `udisksctl unmount` before poweroff, "
                "and check open file handles with `lsof +f -- <mount>`.",
            )
            continue

        if match := _BUSY_TARGET_RE.search(stripped):
            target = match.group(1).strip()
            _add(
                "warn",
                "mount-busy",
                target,
                f"Mount point busy during shutdown ({target})",
                stripped,
                "Close terminals/file managers or background indexers holding files on this mount.",
            )
            continue

        if match := _TIMEOUT_DEV_RE.search(stripped):
            device = match.group(1).strip()
            _add(
                "warn",
                "device-timeout",
                device,
                f"Boot/shutdown timed out waiting for device {device}",
                stripped,
                "Add `nofail,x-systemd.device-timeout=5s` to optional external drives "
                "in /etc/fstab.",
            )
            continue

        if _WATCHDOG_RE.search(stripped):
            _add(
                "info",
                "watchdog",
                "watchdog",
                "Kernel watchdog notice on shutdown (usually harmless on ThinkPad T480)",
                stripped,
                "Optional: blacklist `iTCO_wdt` if you want cleaner silent shutdown logs.",
            )

    return findings


SIMULATED_LSBLK_JSON = json.dumps(
    {
        "blockdevices": [
            {
                "name": "nvme0n1",
                "label": None,
                "fstype": None,
                "size": "238.5G",
                "mountpoint": None,
                "rm": False,
                "tran": "nvme",
                "model": "SAMSUNG MZVLB256HAHQ-000L7",
                "children": [
                    {
                        "name": "nvme0n1p1",
                        "label": "EFI",
                        "fstype": "vfat",
                        "size": "512M",
                        "mountpoint": "/boot",
                        "rm": False,
                    },
                    {
                        "name": "nvme0n1p2",
                        "label": "arch_root",
                        "fstype": "ext4",
                        "size": "238G",
                        "mountpoint": "/",
                        "rm": False,
                    },
                ],
            },
            {
                "name": "sda",
                "label": None,
                "fstype": None,
                "size": "1T",
                "mountpoint": None,
                "rm": True,
                "tran": "usb",
                "model": "WD Elements 2621",
                "children": [
                    {
                        "name": "sda1",
                        "label": "MEDIA_NTFS",
                        "fstype": "ntfs",
                        "size": "931.5G",
                        "mountpoint": None,
                        "rm": True,
                    }
                ],
            },
        ]
    }
)

SIMULATED_BLAME = """\
11.420s NetworkManager-wait-online.service
 3.812s docker.service
 1.945s tlp.service
 1.120s cups.service
 640ms systemd-udev-trigger.service
 420ms systemd-journal-flush.service
"""

SIMULATED_JOURNAL = "\n".join(
    [
        "Dec 27 23:14:02 t480 systemd[1]: A stop job is running for "
        "Docker Application Container Engine (1min 30s)",
        "Dec 27 23:14:15 t480 systemd[1]: docker.service: Stopping timed out. Terminating.",
        "Dec 27 23:14:16 t480 systemd[1]: Failed unmounting /run/media/user/MEDIA_NTFS.",
        "Dec 27 23:14:17 t480 kernel: watchdog: watchdog0: watchdog did not stop!",
    ]
)


class DoctorManager:
    """Inspects USB drives, NTFS health, CUPS printing, and systemd hangs."""

    def __init__(self, runner: CommandRunner) -> None:
        self.runner = runner
        self._sim_mounted: dict[str, str | None] = {"/dev/sda1": None}
        self._sim_cups_active = True

    def list_block_devices(self, external_only: bool = True) -> list[BlockDevice]:
        """List block devices via `lsblk -J` (filtered to USB/removable by default)."""
        rec = self.runner.run(
            [
                "lsblk",
                "-J",
                "-o",
                "NAME,LABEL,FSTYPE,SIZE,MOUNTPOINT,RM,TRAN,MODEL",
            ],
            mutating=False,
            simulated_stdout=SIMULATED_LSBLK_JSON,
            note="lsblk-scan",
            record_to_log=False,
        )
        if not rec.ok:
            return []
        devices = parse_lsblk_json(rec.stdout)
        if self.runner.dry_run:
            updated: list[BlockDevice] = []
            for dev in devices:
                if dev.device_path in self._sim_mounted:
                    updated.append(
                        BlockDevice(
                            name=dev.name,
                            device_path=dev.device_path,
                            label=dev.label,
                            fstype=dev.fstype,
                            size=dev.size,
                            mountpoint=self._sim_mounted[dev.device_path],
                            removable=dev.removable,
                            transport=dev.transport,
                            model=dev.model,
                            is_external=dev.is_external,
                        )
                    )
                else:
                    updated.append(dev)
            devices = updated
        if external_only:
            return [d for d in devices if d.is_external]
        return devices

    def mount_drive(self, device_path: str) -> CommandRecord:
        """Mount a removable partition via `udisksctl mount -b`."""
        dev = device_path if device_path.startswith("/dev/") else f"/dev/{device_path}"
        rec = self.runner.run(
            ["udisksctl", "mount", "-b", dev],
            mutating=True,
            simulated_stdout=f"Mounted {dev} at /run/media/arch/MEDIA_NTFS",
            note="udisks-mount",
        )
        if rec.ok and self.runner.dry_run:
            self._sim_mounted[dev] = "/run/media/arch/MEDIA_NTFS"
        return rec

    def unmount_drive(self, device_path: str) -> CommandRecord:
        """Unmount a removable partition cleanly via `udisksctl unmount -b`."""
        dev = device_path if device_path.startswith("/dev/") else f"/dev/{device_path}"
        rec = self.runner.run(
            ["udisksctl", "unmount", "-b", dev],
            mutating=True,
            simulated_stdout=f"Unmounted {dev}.",
            note="udisks-unmount",
        )
        if rec.ok and self.runner.dry_run:
            self._sim_mounted[dev] = None
        return rec

    def build_ntfsfix_command(self, device_path: str) -> list[str]:
        """Return the exact `sudo ntfsfix` command to clear a Windows NTFS dirty bit."""
        dev = device_path if device_path.startswith("/dev/") else f"/dev/{device_path}"
        return ["sudo", "ntfsfix", dev]

    def repair_ntfs(self, device_path: str) -> CommandRecord:
        """Clear an NTFS dirty bit / Hibernation flag via `sudo ntfsfix`."""
        cmd = self.build_ntfsfix_command(device_path)
        return self.runner.run(
            cmd,
            mutating=True,
            simulated_stdout=(
                f"[dry-run] NTFS partition {cmd[-1]} processed successfully (dirty bit cleared)."
            ),
            note="ntfsfix",
        )

    def inspect_printing(self) -> PrinterStatus:
        """Inspect CUPS daemon, configured printers, and USB HP printer presence."""
        cups_rec = self.runner.run(
            ["systemctl", "is-active", "cups"],
            mutating=False,
            simulated_stdout="active" if self._sim_cups_active else "inactive",
            note="cups-status",
            record_to_log=False,
        )
        cups_state = cups_rec.stdout.strip() or ("inactive" if not cups_rec.ok else "active")
        cups_active = cups_state == "active"

        lp_rec = self.runner.run(
            ["lpstat", "-p", "-d"],
            mutating=False,
            simulated_stdout=(
                "printer HP_LaserJet_M1136 is idle.  enabled since Mon 28 Dec 2026\n"
                "system default destination: HP_LaserJet_M1136"
            ),
            note="lpstat",
            record_to_log=False,
        )

        printers: list[str] = []
        default_printer: str | None = None
        if lp_rec.ok:
            for line in lp_rec.stdout.splitlines():
                stripped = line.strip()
                if stripped.startswith("printer "):
                    parts = stripped.split()
                    if len(parts) >= 2:
                        printers.append(stripped)
                elif stripped.startswith("system default destination:"):
                    default_printer = stripped.split(":", 1)[1].strip() or None

        usb_rec = self.runner.run(
            ["lsusb"],
            mutating=False,
            simulated_stdout=(
                "Bus 001 Device 004: ID 03f0:042a HP, Inc LaserJet M1136 MFP\n"
                "Bus 001 Device 002: ID 8087:0a2b Intel Corp. Bluetooth wireless interface"
            ),
            note="lsusb-printers",
            record_to_log=False,
        )
        usb_printers: list[str] = []
        if usb_rec.ok:
            for line in usb_rec.stdout.splitlines():
                low = line.lower()
                if any(
                    tok in low for tok in ("hp", "hewlett", "printer", "canon", "epson", "brother")
                ):
                    usb_printers.append(line.strip())

        issues: list[str] = []
        if not cups_active:
            issues.append("CUPS service is not active — run `sudo systemctl enable --now cups`.")
        if usb_printers and not printers:
            issues.append(
                "USB printer detected but no CUPS queue configured — run `hp-setup -i` (HPLIP)."
            )
        if not default_printer and printers:
            issues.append("No default printer set — use `lpoptions -d <printer>`.")

        return PrinterStatus(
            cups_active=cups_active,
            cups_state=cups_state,
            default_printer=default_printer,
            printers=printers,
            usb_printers=usb_printers,
            issues=issues,
        )

    def restart_cups(self) -> CommandRecord:
        """Restart the CUPS printing daemon."""
        rec = self.runner.run(
            ["sudo", "systemctl", "restart", "cups"],
            mutating=True,
            simulated_stdout="[dry-run] Restarted cups.service",
            note="cups-restart",
        )
        if rec.ok and self.runner.dry_run:
            self._sim_cups_active = True
        return rec

    def clear_print_queue(self) -> CommandRecord:
        """Cancel all stuck CUPS print jobs."""
        return self.runner.run(
            ["cancel", "-a"],
            mutating=True,
            simulated_stdout="[dry-run] Cleared all pending CUPS print jobs",
            note="cups-clear-queue",
        )

    def analyze_systemd(self) -> tuple[list[tuple[float, str]], list[SystemdFinding]]:
        """Analyze boot latency (`systemd-analyze blame`) and previous-boot shutdown hangs."""
        blame_rec = self.runner.run(
            ["systemd-analyze", "blame"],
            mutating=False,
            simulated_stdout=SIMULATED_BLAME,
            note="systemd-blame",
            record_to_log=False,
        )
        slow = parse_systemd_blame(blame_rec.stdout) if blame_rec.ok else []

        journal_rec = self.runner.run(
            ["journalctl", "-b", "-1", "-p", "err..warning", "--no-pager", "-n", "250"],
            mutating=False,
            simulated_stdout=SIMULATED_JOURNAL,
            note="journal-prev-boot",
            record_to_log=False,
        )
        findings = parse_shutdown_journal(journal_rec.stdout) if journal_rec.ok else []

        for secs, unit in slow:
            if secs >= 10.0:
                findings.append(
                    SystemdFinding(
                        severity="warn",
                        category="slow-boot",
                        unit=unit,
                        summary=f"Slow boot unit: {unit} took {secs:.1f}s",
                        evidence=f"systemd-analyze blame: {secs:.3f}s {unit}",
                        suggestion=(
                            f"Consider disabling `{unit}` if not required at boot "
                            f"(e.g. `sudo systemctl disable {unit}`)."
                        ),
                    )
                )

        return slow, findings

    def run_full_diagnosis(self) -> DoctorReport:
        """Run USB drive, CUPS printing, and systemd boot/shutdown diagnostics."""
        devices = self.list_block_devices(external_only=True)
        printer = self.inspect_printing()
        slow, findings = self.analyze_systemd()
        return DoctorReport(
            devices=devices,
            printer=printer,
            slow_services=slow,
            findings=findings,
        )
