"""256 GB NVMe Storage Guard & Lenovo ThinkPad T480 Dual-Battery Manager."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from hyprdeck.config import BatteryConfig, BatteryPreset, StorageConfig
from hyprdeck.runner import CommandRecord, CommandRunner


def format_bytes(num_bytes: int) -> str:
    """Format byte counts into clean IEC human-readable units."""
    value = float(max(0, num_bytes))
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024.0 or unit == "TiB":
            return f"{int(value)} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{num_bytes} B"


def directory_size_bytes(path: Path) -> int:
    """Safely sum regular file sizes under `path` without following symlinks."""
    if not path.exists():
        return 0
    if path.is_file() and not path.is_symlink():
        try:
            return path.stat().st_size
        except OSError:
            return 0

    total = 0
    try:
        for root, _dirs, files in os.walk(path, followlinks=False):
            for filename in files:
                fp = Path(root) / filename
                try:
                    if not fp.is_symlink():
                        total += fp.stat().st_size
                except OSError:
                    continue
    except OSError:
        return total
    return total


@dataclass(frozen=True)
class DiskSummary:
    """NVMe partition usage summary."""

    mount: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    used_pct: float
    status: str  # "ok" | "warn" | "critical"


@dataclass(frozen=True)
class CacheTarget:
    """Reclaimable cache or model inventory target."""

    key: str
    label: str
    path: Path
    size_bytes: int
    exists: bool
    clean_command: list[str]
    description: str
    safe_auto_clean: bool = True

    @property
    def size_human(self) -> str:
        return format_bytes(self.size_bytes)


@dataclass(frozen=True)
class BatteryInfo:
    """ThinkPad T480 single battery telemetry (BAT0 internal or BAT1 external)."""

    name: str
    role: str
    present: bool
    status: str
    capacity_pct: int
    energy_now_uwh: int
    energy_full_uwh: int
    energy_full_design_uwh: int
    health_pct: float
    start_threshold: int | None
    end_threshold: int | None
    simulated: bool = False

    @property
    def energy_now_wh(self) -> float:
        return round(self.energy_now_uwh / 1_000_000.0, 2)

    @property
    def energy_full_wh(self) -> float:
        return round(self.energy_full_uwh / 1_000_000.0, 2)

    @property
    def energy_design_wh(self) -> float:
        return round(self.energy_full_design_uwh / 1_000_000.0, 2)


@dataclass(frozen=True)
class BatteryOverview:
    """Combined ThinkPad T480 dual-battery readout."""

    batteries: list[BatteryInfo]
    combined_capacity_pct: int
    overall_status: str
    active_preset: str | None
    simulated: bool


def _read_sysfs_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _read_sysfs_int(path: Path) -> int | None:
    raw = _read_sysfs_text(path)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def read_battery_sysfs(
    name: str,
    role: str,
    sysfs_root: Path,
) -> BatteryInfo | None:
    """Read a Linux power_supply battery directory; return None if absent."""
    bat_dir = sysfs_root / name
    if not bat_dir.is_dir():
        return None

    present_val = _read_sysfs_int(bat_dir / "present")
    present = True if present_val is None else bool(present_val)
    status = _read_sysfs_text(bat_dir / "status") or "Unknown"
    capacity = _read_sysfs_int(bat_dir / "capacity") or 0

    energy_now = _read_sysfs_int(bat_dir / "energy_now")
    energy_full = _read_sysfs_int(bat_dir / "energy_full")
    energy_design = _read_sysfs_int(bat_dir / "energy_full_design")

    # Some batteries report charge_* + voltage_now instead of energy_*
    if energy_now is None or energy_full is None or energy_design is None:
        voltage = _read_sysfs_int(bat_dir / "voltage_now") or 11_400_000
        charge_now = _read_sysfs_int(bat_dir / "charge_now") or 0
        charge_full = _read_sysfs_int(bat_dir / "charge_full") or 0
        charge_design = _read_sysfs_int(bat_dir / "charge_full_design") or 0
        energy_now = int((charge_now * voltage) / 1_000_000)
        energy_full = int((charge_full * voltage) / 1_000_000)
        energy_design = int((charge_design * voltage) / 1_000_000)

    if energy_design > 0 and energy_full > 0:
        health_pct = round(min(100.0, (energy_full / energy_design) * 100.0), 1)
    else:
        health_pct = 0.0

    start_thresh = _read_sysfs_int(bat_dir / "charge_control_start_threshold")
    end_thresh = _read_sysfs_int(bat_dir / "charge_control_end_threshold")

    return BatteryInfo(
        name=name,
        role=role,
        present=present,
        status=status,
        capacity_pct=max(0, min(100, capacity)),
        energy_now_uwh=energy_now,
        energy_full_uwh=energy_full,
        energy_full_design_uwh=energy_design,
        health_pct=health_pct,
        start_threshold=start_thresh,
        end_threshold=end_thresh,
        simulated=False,
    )


class StorageAndBatteryManager:
    """Guards the 256 GB NVMe SSD and manages ThinkPad T480 dual batteries."""

    def __init__(
        self,
        storage_config: StorageConfig,
        battery_config: BatteryConfig,
        runner: CommandRunner,
    ) -> None:
        self.storage_config = storage_config
        self.battery_config = battery_config
        self.runner = runner
        self._sim_thresholds: dict[str, tuple[int, int]] = {
            battery_config.internal_battery: (40, 80),
            battery_config.external_battery: (40, 80),
        }

    def get_disk_summary(self, mount: str | None = None) -> DiskSummary:
        """Read disk usage for the root/NVMe mount and classify alert level."""
        target = mount or self.storage_config.nvme_mount
        usage = shutil.disk_usage(target)
        used_pct = round((usage.used / usage.total) * 100.0, 1) if usage.total else 0.0
        if used_pct >= self.storage_config.critical_threshold_pct:
            status = "critical"
        elif used_pct >= self.storage_config.warn_threshold_pct:
            status = "warn"
        else:
            status = "ok"
        return DiskSummary(
            mount=target,
            total_bytes=usage.total,
            used_bytes=usage.used,
            free_bytes=usage.free,
            used_pct=used_pct,
            status=status,
        )

    def _build_cache_definitions(self, home: Path) -> list[CacheTarget]:
        keep = self.storage_config.paccache_keep
        yay_dir = home / ".cache" / "yay"
        paru_dir = home / ".cache" / "paru"
        aur_dir = paru_dir if paru_dir.exists() and not yay_dir.exists() else yay_dir
        aur_cmd = (
            ["paru", "-Sc", "--noconfirm"] if aur_dir == paru_dir else ["yay", "-Sc", "--noconfirm"]
        )

        defs: list[tuple[str, str, Path, list[str], str, bool]] = [
            (
                "pacman",
                "Pacman Package Cache",
                Path("/var/cache/pacman/pkg"),
                ["sudo", "paccache", f"-rk{keep}"],
                f"Trim Arch package cache, keeping last {keep} versions",
                True,
            ),
            (
                "aur",
                "AUR Cache (yay/paru)",
                aur_dir,
                aur_cmd,
                "Clean cached AUR build artifacts & sources",
                True,
            ),
            (
                "docker",
                "Docker Build & Image Cache",
                Path("/var/lib/docker"),
                ["docker", "system", "prune", "-f"],
                "Prune stopped containers, dangling images & build cache",
                True,
            ),
            (
                "pip",
                "Python pip Cache",
                home / ".cache" / "pip",
                ["pip", "cache", "purge"],
                "Purge downloaded Python wheels & HTTP cache",
                True,
            ),
            (
                "npm",
                "Node npm Cache",
                home / ".npm",
                ["npm", "cache", "clean", "--force"],
                "Clear Node.js npm package cache",
                True,
            ),
            (
                "gradle",
                "Gradle Build Cache",
                home / ".gradle" / "caches",
                [
                    "find",
                    str(home / ".gradle" / "caches"),
                    "-maxdepth",
                    "1",
                    "-name",
                    "build-cache-*",
                    "-exec",
                    "rm",
                    "-rf",
                    "{}",
                    "+",
                ],
                "Safely trim Gradle build-cache-* directories",
                True,
            ),
            (
                "ollama",
                "Ollama Local Models (Inventory)",
                home / ".ollama" / "models",
                ["ollama", "list"],
                "Inspect local LLM weights (non-destructive inventory)",
                False,
            ),
        ]

        allowed = set(self.storage_config.cleanup_targets)
        targets: list[CacheTarget] = []
        for key, label, path, cmd, desc, safe_auto in defs:
            if allowed and key not in allowed:
                continue
            exists = path.exists()
            size = directory_size_bytes(path) if exists else 0
            targets.append(
                CacheTarget(
                    key=key,
                    label=label,
                    path=path,
                    size_bytes=size,
                    exists=exists,
                    clean_command=cmd,
                    description=desc,
                    safe_auto_clean=safe_auto,
                )
            )
        return targets

    def scan_caches(self, home: Path | None = None) -> list[CacheTarget]:
        """Scan configured cache directories and return reclaimable byte estimates."""
        base_home = home or Path.home()
        return self._build_cache_definitions(base_home)

    def clean_cache(self, target_key: str, home: Path | None = None) -> CommandRecord:
        """Run targeted cleanup for a specific cache key."""
        targets = {t.key: t for t in self.scan_caches(home=home)}
        if target_key not in targets:
            available = ", ".join(sorted(targets))
            raise KeyError(f"Unknown cache target '{target_key}'. Available: {available}")

        target = targets[target_key]
        reclaim_hint = f" (est. {target.size_human})" if target.size_bytes > 0 else ""
        return self.runner.run(
            target.clean_command,
            timeout=120.0,
            mutating=target.safe_auto_clean,
            simulated_stdout=f"[dry-run] Cleaned {target.label}{reclaim_hint}",
            note=f"clean-{target.key}",
        )

    def _simulated_battery(self, name: str, role: str) -> BatteryInfo:
        start_t, end_t = self._sim_thresholds.get(name, (40, 80))
        if role == "Internal":
            design = 24_000_000
            full = 18_720_000  # 78.0% health
            now = 14_600_000
            cap = 78
            status = "Not charging"
        else:
            design = 48_000_000
            full = 40_320_000  # 84.0% health
            now = 32_256_000
            cap = 80
            status = "Not charging"
        return BatteryInfo(
            name=name,
            role=role,
            present=True,
            status=status,
            capacity_pct=cap,
            energy_now_uwh=now,
            energy_full_uwh=full,
            energy_full_design_uwh=design,
            health_pct=round((full / design) * 100.0, 1),
            start_threshold=start_t,
            end_threshold=end_t,
            simulated=True,
        )

    def get_battery_overview(self, sysfs_root: Path | None = None) -> BatteryOverview:
        """Read ThinkPad T480 BAT0 (internal) & BAT1 (external), falling back gracefully."""
        root = sysfs_root or Path(self.battery_config.sysfs_root)
        specs = [
            (self.battery_config.internal_battery, "Internal"),
            (self.battery_config.external_battery, "External"),
        ]

        batteries: list[BatteryInfo] = []
        any_real = False
        for bat_name, role in specs:
            info = read_battery_sysfs(bat_name, role, root)
            if info is not None:
                batteries.append(info)
                any_real = True

        simulated = False
        if not any_real:
            simulated = True
            batteries = [self._simulated_battery(bat_name, role) for bat_name, role in specs]

        total_full = sum(b.energy_full_uwh for b in batteries if b.present)
        total_now = sum(b.energy_now_uwh for b in batteries if b.present)
        if total_full > 0:
            combined_pct = int(round((total_now / total_full) * 100.0))
        elif batteries:
            combined_pct = int(round(sum(b.capacity_pct for b in batteries) / len(batteries)))
        else:
            combined_pct = 0

        statuses = {b.status for b in batteries if b.present}
        if "Discharging" in statuses:
            overall_status = "Discharging"
        elif "Charging" in statuses:
            overall_status = "Charging"
        elif "Full" in statuses:
            overall_status = "Full"
        elif statuses:
            overall_status = sorted(statuses)[0]
        else:
            overall_status = "Unknown"

        active_preset: str | None = None
        if batteries:
            s0 = batteries[0].start_threshold
            e0 = batteries[0].end_threshold
            for preset in self.battery_config.presets.values():
                if preset.start_threshold == s0 and preset.end_threshold == e0:
                    active_preset = preset.name
                    break

        return BatteryOverview(
            batteries=batteries,
            combined_capacity_pct=max(0, min(100, combined_pct)),
            overall_status=overall_status,
            active_preset=active_preset,
            simulated=simulated,
        )

    def build_battery_preset_commands(self, preset: BatteryPreset) -> list[list[str]]:
        """Build TLP or sysfs threshold commands for BAT0 and BAT1."""
        bats = [self.battery_config.internal_battery, self.battery_config.external_battery]
        use_tlp = self.runner.dry_run or self.runner.has_binary("tlp")
        commands: list[list[str]] = []
        if use_tlp:
            for bat in bats:
                commands.append(
                    [
                        "sudo",
                        "tlp",
                        "setcharge",
                        str(preset.start_threshold),
                        str(preset.end_threshold),
                        bat,
                    ]
                )
        else:
            root = Path(self.battery_config.sysfs_root)
            for bat in bats:
                start_file = root / bat / "charge_control_start_threshold"
                end_file = root / bat / "charge_control_end_threshold"
                commands.append(
                    [
                        "sudo",
                        "sh",
                        "-c",
                        f"echo {preset.start_threshold} > {start_file} "
                        f"&& echo {preset.end_threshold} > {end_file}",
                    ]
                )
        return commands

    def apply_battery_preset(self, preset_name: str) -> list[CommandRecord]:
        """Apply a ThinkPad T480 charge threshold preset to BAT0 and BAT1."""
        preset = self.battery_config.get_preset(preset_name)
        commands = self.build_battery_preset_commands(preset)
        records: list[CommandRecord] = []
        for idx, cmd in enumerate(commands):
            bat = (
                self.battery_config.internal_battery
                if idx == 0
                else self.battery_config.external_battery
            )
            rec = self.runner.run(
                cmd,
                mutating=True,
                simulated_stdout=(
                    f"[dry-run] Set {bat} thresholds to "
                    f"{preset.start_threshold}-{preset.end_threshold}% ({preset.name})"
                ),
                note=f"battery-{preset.name}-{bat}",
            )
            records.append(rec)
            if rec.ok and self.runner.dry_run:
                self._sim_thresholds[bat] = (preset.start_threshold, preset.end_threshold)
        return records
