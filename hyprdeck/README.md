# hyprdeck

**Arch Linux + Hyprland + Lenovo ThinkPad T480 TUI & CLI Control Center.**

Built with Python 3.12 and `Textual` for daily-driver workflows on a 256 GB NVMe ThinkPad T480 running Hyprland (Wayland), Fish, Kitty, Waybar, and Rofi.

## Features

1. **iPad Extended Display (`1 Display`)** — Create/remove a Hyprland `HEADLESS-IPAD` virtual display, move workspaces onto it, start/stop Weylus or Sunshine, surface the live LAN iPad URL (`http://<lan-ip>:1701`), and display Wayland portal/firewall checklists.
2. **YouTube & Wayland Recording Studio (`2 Recorder`)** — One-key `wf-recorder` + `slurp` presets (`youtube-1080p60`, `region-slurp`, `fullscreen-silent`, `lossless-mkv`), automatic PipeWire/Pulse audio sink detection, clean `SIGINT` shutdown so MP4 `moov` atoms finalize properly, and recent recording inventory.
3. **256 GB NVMe Guard & ThinkPad T480 Dual-Battery (`3 Storage & T480`)** — Partition usage alerts, cache size scanning (`pacman`, AUR `yay`/`paru`, Docker, `pip`, `npm`, Gradle, Ollama model inventory), targeted cleanup actions, and dual-battery (`BAT0` internal + `BAT1` external) health & TLP charge threshold presets (`desk-80`, `balanced-85`, `travel-100`).
4. **Systemd & Peripheral Doctor (`4 Doctor`)** — External USB drive inspector (`lsblk` + `udisksctl` mount/unmount + `ntfsfix` dirty-bit repair), CUPS/HPLIP USB printer diagnostics & queue recovery, and `systemd-analyze blame` / `journalctl -b -1` shutdown-hang root-cause analysis.
5. **Safe Dry-Run & Audit Log** — Every mutating command executes with `shell=False` and logs to a live Command Audit Log. Non-Hyprland environments automatically start in safe `DRY-RUN` mode so every action is inspectable without modifying the host.

## Usage

```bash
# Launch the interactive Textual TUI
hyprdeck
hyprdeck --dry-run

# Rich CLI commands
hyprdeck status
hyprdeck doctor
hyprdeck display status
hyprdeck display ipad-on
hyprdeck display move-ws 9
hyprdeck display ipad-off

hyprdeck record presets
hyprdeck record start youtube-1080p60
hyprdeck record stop
hyprdeck record list

hyprdeck storage scan
hyprdeck storage clean pacman
hyprdeck storage battery
hyprdeck storage battery desk-80

# Generate default TOML configuration
hyprdeck init-config
```

## TUI Keybindings

| Key | Action |
| --- | --- |
| `1` | Switch to **Display** tab |
| `2` | Switch to **Recorder** tab |
| `3` | Switch to **Storage & T480** tab |
| `4` | Switch to **Doctor** tab |
| `d` | Toggle **DRY-RUN** / **LIVE** execution mode |
| `r` | Refresh telemetry across all tabs |
| `l` | Toggle bottom **Command Audit Log** |
| `q` | Quit |

## Configuration

`hyprdeck` reads `~/.config/hyprdeck/config.toml` (generate via `hyprdeck init-config`):

```toml
[display]
virtual_monitor = "HEADLESS-IPAD"
resolution = "1920x1200@60"
position = "auto-right"
weylus_port = 1701
sunshine_service = "sunshine"
default_workspace = 9

[recorder]
output_dir = "~/Videos/hyprdeck"
audio_source = "auto"
default_preset = "youtube-1080p60"

[storage]
nvme_mount = "/"
warn_threshold_pct = 80
paccache_keep = 2

[battery]
internal_battery = "BAT0"
external_battery = "BAT1"
```

## Fish Shell Completions

```fish
mkdir -p ~/.config/fish/completions
cp completions/hyprdeck.fish ~/.config/fish/completions/hyprdeck.fish
```

## Arch Linux Dependencies

Core & optional system packages used by `hyprdeck`:

```bash
sudo pacman -S hyprland wf-recorder slurp pacman-contrib udisks2 ntfs-3g cups hplip tlp ffmpeg
# Optional iPad streaming backends (AUR):
yay -S weylus-bin sunshine
```

For ThinkPad T480 dual-battery thresholds on Arch, ensure `tlp.service` is enabled (`sudo systemctl enable --now tlp`) and `acpi_call` / `tp_smapi` (or native kernel `thinkpad_acpi` `charge_control_*_threshold` sysfs) is active.
