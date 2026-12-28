"""Configuration dataclasses and TOML loader for hyprdeck."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class DisplayConfig:
    """iPad extended display settings for Hyprland + Weylus/Sunshine."""

    virtual_monitor: str = "HEADLESS-IPAD"
    resolution: str = "1920x1200@60"
    position: str = "auto-right"
    scale: float = 1.0
    weylus_port: int = 1701
    sunshine_service: str = "sunshine"
    default_workspace: int = 9
    backend: str = "weylus"


@dataclass(frozen=True)
class RecordingPreset:
    """wf-recorder encoding preset."""

    name: str
    description: str
    extension: str
    codec: str = "libx264"
    pixel_format: str | None = "yuv420p"
    framerate: int | None = 60
    audio: bool = True
    use_slurp: bool = False
    extra_args: tuple[str, ...] = ()


def default_recording_presets() -> dict[str, RecordingPreset]:
    """Return built-in wf-recorder presets tuned for YouTube & DaVinci Resolve."""
    return {
        "youtube-1080p60": RecordingPreset(
            name="youtube-1080p60",
            description="MP4 H.264/yuv420p 60fps + audio (YouTube & DaVinci-ready)",
            extension="mp4",
            codec="libx264",
            pixel_format="yuv420p",
            framerate=60,
            audio=True,
            use_slurp=False,
            extra_args=("-p", "preset=veryfast", "-p", "crf=18"),
        ),
        "region-slurp": RecordingPreset(
            name="region-slurp",
            description="Interactive slurp region capture + audio (clean MP4)",
            extension="mp4",
            codec="libx264",
            pixel_format="yuv420p",
            framerate=60,
            audio=True,
            use_slurp=True,
            extra_args=("-p", "preset=veryfast", "-p", "crf=18"),
        ),
        "fullscreen-silent": RecordingPreset(
            name="fullscreen-silent",
            description="Crisp silent terminal/code fullscreen capture (MP4)",
            extension="mp4",
            codec="libx264",
            pixel_format="yuv420p",
            framerate=60,
            audio=False,
            use_slurp=False,
            extra_args=("-p", "preset=veryfast", "-p", "crf=16"),
        ),
        "lossless-mkv": RecordingPreset(
            name="lossless-mkv",
            description="Near-lossless MKV for DaVinci / Manim post-processing",
            extension="mkv",
            codec="libx264",
            pixel_format="yuv420p",
            framerate=60,
            audio=True,
            use_slurp=False,
            extra_args=("-p", "preset=ultrafast", "-p", "crf=0"),
        ),
    }


PRESET_ALIASES: dict[str, str] = {
    "region-clean": "region-slurp",
    "davinci-mkv": "lossless-mkv",
}


@dataclass
class RecorderConfig:
    """Screen recording settings for wf-recorder + slurp."""

    output_dir: str = "~/Videos/hyprdeck"
    audio_source: str = "auto"
    default_preset: str = "youtube-1080p60"
    presets: dict[str, RecordingPreset] = field(default_factory=default_recording_presets)

    def resolved_output_dir(self) -> Path:
        return Path(self.output_dir).expanduser()

    def get_preset(self, name: str) -> RecordingPreset:
        canonical = PRESET_ALIASES.get(name, name)
        if canonical not in self.presets:
            available = ", ".join(sorted(self.presets))
            raise KeyError(f"Unknown recording preset '{name}'. Available: {available}")
        return self.presets[canonical]


@dataclass
class StorageConfig:
    """256 GB NVMe disk guard and cache cleanup defaults."""

    nvme_mount: str = "/"
    warn_threshold_pct: int = 80
    critical_threshold_pct: int = 90
    paccache_keep: int = 2
    cleanup_targets: list[str] = field(
        default_factory=lambda: [
            "pacman",
            "aur",
            "docker",
            "pip",
            "npm",
            "gradle",
            "ollama",
        ]
    )


@dataclass(frozen=True)
class BatteryPreset:
    """ThinkPad T480 charge threshold preset."""

    name: str
    start_threshold: int
    end_threshold: int
    description: str


def default_battery_presets() -> dict[str, BatteryPreset]:
    """Return built-in ThinkPad T480 charge threshold presets."""
    return {
        "desk-80": BatteryPreset(
            name="desk-80",
            start_threshold=40,
            end_threshold=80,
            description="Desk / AC plugged-in longevity (40-80%)",
        ),
        "balanced-85": BatteryPreset(
            name="balanced-85",
            start_threshold=50,
            end_threshold=85,
            description="Balanced daily portability (50-85%)",
        ),
        "travel-100": BatteryPreset(
            name="travel-100",
            start_threshold=95,
            end_threshold=100,
            description="Full charge before travel (95-100%)",
        ),
    }


@dataclass
class BatteryConfig:
    """ThinkPad T480 dual-battery settings."""

    internal_battery: str = "BAT0"
    external_battery: str = "BAT1"
    sysfs_root: str = "/sys/class/power_supply"
    presets: dict[str, BatteryPreset] = field(default_factory=default_battery_presets)

    def get_preset(self, name: str) -> BatteryPreset:
        if name not in self.presets:
            available = ", ".join(sorted(self.presets))
            raise KeyError(f"Unknown battery preset '{name}'. Available: {available}")
        return self.presets[name]


@dataclass
class HyprdeckConfig:
    """Top-level configuration aggregate for hyprdeck."""

    display: DisplayConfig = field(default_factory=DisplayConfig)
    recorder: RecorderConfig = field(default_factory=RecorderConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    battery: BatteryConfig = field(default_factory=BatteryConfig)
    config_path: Path | None = None


def default_config_path() -> Path:
    """Return the XDG default config file path (~/.config/hyprdeck/config.toml)."""
    return Path.home() / ".config" / "hyprdeck" / "config.toml"


def _merge_display(raw: dict[str, Any]) -> DisplayConfig:
    cfg = DisplayConfig()
    if "virtual_monitor" in raw:
        cfg.virtual_monitor = str(raw["virtual_monitor"])
    if "resolution" in raw:
        cfg.resolution = str(raw["resolution"])
    if "position" in raw:
        cfg.position = str(raw["position"])
    if "scale" in raw:
        cfg.scale = float(raw["scale"])
    if "weylus_port" in raw:
        cfg.weylus_port = int(raw["weylus_port"])
    if "sunshine_service" in raw:
        cfg.sunshine_service = str(raw["sunshine_service"])
    if "default_workspace" in raw:
        cfg.default_workspace = int(raw["default_workspace"])
    if "backend" in raw:
        cfg.backend = str(raw["backend"])
    return cfg


def _merge_recorder(raw: dict[str, Any]) -> RecorderConfig:
    cfg = RecorderConfig()
    if "output_dir" in raw:
        cfg.output_dir = str(raw["output_dir"])
    if "audio_source" in raw:
        cfg.audio_source = str(raw["audio_source"])
    if "default_preset" in raw:
        cfg.default_preset = str(raw["default_preset"])
    custom_presets = raw.get("presets")
    if isinstance(custom_presets, dict):
        for name, item in custom_presets.items():
            if not isinstance(item, dict):
                continue
            cfg.presets[name] = RecordingPreset(
                name=name,
                description=str(item.get("description", f"Custom preset {name}")),
                extension=str(item.get("extension", "mp4")),
                codec=str(item.get("codec", "libx264")),
                pixel_format=item.get("pixel_format", "yuv420p"),
                framerate=int(item["framerate"]) if item.get("framerate") is not None else 60,
                audio=bool(item.get("audio", True)),
                use_slurp=bool(item.get("use_slurp", False)),
                extra_args=tuple(str(x) for x in item.get("extra_args", ())),
            )
    return cfg


def _merge_storage(raw: dict[str, Any]) -> StorageConfig:
    cfg = StorageConfig()
    if "nvme_mount" in raw:
        cfg.nvme_mount = str(raw["nvme_mount"])
    if "warn_threshold_pct" in raw:
        cfg.warn_threshold_pct = int(raw["warn_threshold_pct"])
    if "critical_threshold_pct" in raw:
        cfg.critical_threshold_pct = int(raw["critical_threshold_pct"])
    if "paccache_keep" in raw:
        cfg.paccache_keep = int(raw["paccache_keep"])
    if "cleanup_targets" in raw and isinstance(raw["cleanup_targets"], list):
        cfg.cleanup_targets = [str(x) for x in raw["cleanup_targets"]]
    return cfg


def _merge_battery(raw: dict[str, Any]) -> BatteryConfig:
    cfg = BatteryConfig()
    if "internal_battery" in raw:
        cfg.internal_battery = str(raw["internal_battery"])
    if "external_battery" in raw:
        cfg.external_battery = str(raw["external_battery"])
    if "sysfs_root" in raw:
        cfg.sysfs_root = str(raw["sysfs_root"])
    custom_presets = raw.get("presets")
    if isinstance(custom_presets, dict):
        for name, item in custom_presets.items():
            if not isinstance(item, dict):
                continue
            cfg.presets[name] = BatteryPreset(
                name=name,
                start_threshold=int(item.get("start_threshold", 40)),
                end_threshold=int(item.get("end_threshold", 80)),
                description=str(item.get("description", f"Custom threshold {name}")),
            )
    return cfg


def load_config(path: Path | None = None) -> HyprdeckConfig:
    """Load hyprdeck configuration from TOML, falling back cleanly to defaults."""
    target = path.expanduser() if path is not None else default_config_path()
    if not target.exists():
        return HyprdeckConfig(config_path=target)

    with target.open("rb") as fh:
        data = tomllib.load(fh)

    return HyprdeckConfig(
        display=_merge_display(data.get("display", {})),
        recorder=_merge_recorder(data.get("recorder", {})),
        storage=_merge_storage(data.get("storage", {})),
        battery=_merge_battery(data.get("battery", {})),
        config_path=target,
    )


def render_default_toml(config: HyprdeckConfig | None = None) -> str:
    """Render a clean, documented default TOML configuration string."""
    cfg = config or HyprdeckConfig()
    targets_toml = ", ".join(f'"{t}"' for t in cfg.storage.cleanup_targets)
    return f'''# hyprdeck configuration (~/.config/hyprdeck/config.toml)
# Tailored for Arch Linux + Hyprland + Lenovo ThinkPad T480

[display]
virtual_monitor = "{cfg.display.virtual_monitor}"
resolution = "{cfg.display.resolution}"
position = "{cfg.display.position}"
scale = {cfg.display.scale}
weylus_port = {cfg.display.weylus_port}
sunshine_service = "{cfg.display.sunshine_service}"
default_workspace = {cfg.display.default_workspace}
backend = "{cfg.display.backend}"  # "weylus" or "sunshine"

[recorder]
output_dir = "{cfg.recorder.output_dir}"
audio_source = "{cfg.recorder.audio_source}"  # "auto" detects PipeWire/Pulse default sink monitor
# Presets: youtube-1080p60 | region-slurp | fullscreen-silent | lossless-mkv
default_preset = "{cfg.recorder.default_preset}"

[storage]
nvme_mount = "{cfg.storage.nvme_mount}"
warn_threshold_pct = {cfg.storage.warn_threshold_pct}
critical_threshold_pct = {cfg.storage.critical_threshold_pct}
paccache_keep = {cfg.storage.paccache_keep}
cleanup_targets = [{targets_toml}]

[battery]
internal_battery = "{cfg.battery.internal_battery}"
external_battery = "{cfg.battery.external_battery}"
sysfs_root = "{cfg.battery.sysfs_root}"

[battery.presets.desk-80]
start_threshold = 40
end_threshold = 80
description = "Desk / AC plugged-in longevity (40-80%)"

[battery.presets.balanced-85]
start_threshold = 50
end_threshold = 85
description = "Balanced daily portability (50-85%)"

[battery.presets.travel-100]
start_threshold = 95
end_threshold = 100
description = "Full charge before travel (95-100%)"
'''


def save_default_config(path: Path | None = None, overwrite: bool = False) -> Path:
    """Write the default TOML config file to disk and return its path."""
    target = path.expanduser() if path is not None else default_config_path()
    if target.exists() and not overwrite:
        raise FileExistsError(f"Config already exists at {target}. Pass overwrite=True to replace.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_default_toml(), encoding="utf-8")
    return target
