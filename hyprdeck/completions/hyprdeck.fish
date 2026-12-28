# Fish shell completions for hyprdeck
# Install: cp completions/hyprdeck.fish ~/.config/fish/completions/hyprdeck.fish

complete -c hyprdeck -f

# Global flags
complete -c hyprdeck -l dry-run -d "Force safe simulation mode (no host mutations)"
complete -c hyprdeck -l live -d "Force live execution mode"
complete -c hyprdeck -l config -r -F -d "Path to custom TOML configuration"
complete -c hyprdeck -l version -d "Show hyprdeck version"
complete -c hyprdeck -s h -l help -d "Show help message"

# Top-level subcommands
set -l __hyprdeck_cmds status doctor display record storage init-config

complete -c hyprdeck -n "not __fish_seen_subcommand_from $__hyprdeck_cmds" -a status -d "Rich telemetry summary (NVMe, T480 batteries, monitors, CUPS)"
complete -c hyprdeck -n "not __fish_seen_subcommand_from $__hyprdeck_cmds" -a doctor -d "Run USB drive, CUPS printing & systemd hang diagnostics"
complete -c hyprdeck -n "not __fish_seen_subcommand_from $__hyprdeck_cmds" -a display -d "Control Hyprland headless iPad display & Weylus/Sunshine"
complete -c hyprdeck -n "not __fish_seen_subcommand_from $__hyprdeck_cmds" -a record -d "Control wf-recorder + slurp recording studio"
complete -c hyprdeck -n "not __fish_seen_subcommand_from $__hyprdeck_cmds" -a storage -d "256 GB NVMe guard & ThinkPad T480 battery thresholds"
complete -c hyprdeck -n "not __fish_seen_subcommand_from $__hyprdeck_cmds" -a init-config -d "Write default ~/.config/hyprdeck/config.toml"

# display subcommands
set -l __hyprdeck_display_cmds status ipad-on ipad-off start-weylus stop-weylus start-sunshine stop-sunshine move-ws
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a status -d "Show Hyprland monitors & iPad URL"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a ipad-on -d "Create HEADLESS-IPAD output"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a ipad-off -d "Remove HEADLESS-IPAD output"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a start-weylus -d "Start Weylus server"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a stop-weylus -d "Stop Weylus server"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a start-sunshine -d "Start Sunshine user service"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a stop-sunshine -d "Stop Sunshine user service"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and not __fish_seen_subcommand_from $__hyprdeck_display_cmds" -a move-ws -d "Move workspace number to iPad display"
complete -c hyprdeck -n "__fish_seen_subcommand_from display; and __fish_seen_subcommand_from move-ws" -a "1 2 3 4 5 6 7 8 9 10" -d "Workspace number"

# record subcommands
set -l __hyprdeck_record_cmds presets start stop list
complete -c hyprdeck -n "__fish_seen_subcommand_from record; and not __fish_seen_subcommand_from $__hyprdeck_record_cmds" -a presets -d "List recording presets"
complete -c hyprdeck -n "__fish_seen_subcommand_from record; and not __fish_seen_subcommand_from $__hyprdeck_record_cmds" -a start -d "Start recording with a preset"
complete -c hyprdeck -n "__fish_seen_subcommand_from record; and not __fish_seen_subcommand_from $__hyprdeck_record_cmds" -a stop -d "Stop active recording cleanly (SIGINT)"
complete -c hyprdeck -n "__fish_seen_subcommand_from record; and not __fish_seen_subcommand_from $__hyprdeck_record_cmds" -a list -d "List recent recordings"
complete -c hyprdeck -n "__fish_seen_subcommand_from record; and __fish_seen_subcommand_from start" -a "youtube-1080p60 region-slurp fullscreen-silent lossless-mkv" -d "Recording preset"
complete -c hyprdeck -n "__fish_seen_subcommand_from record; and __fish_seen_subcommand_from start" -l geometry -r -d "Explicit slurp geometry (e.g. 160,90 1600x900)"

# storage subcommands
set -l __hyprdeck_storage_cmds scan clean battery
complete -c hyprdeck -n "__fish_seen_subcommand_from storage; and not __fish_seen_subcommand_from $__hyprdeck_storage_cmds" -a scan -d "Scan NVMe usage & cache directories"
complete -c hyprdeck -n "__fish_seen_subcommand_from storage; and not __fish_seen_subcommand_from $__hyprdeck_storage_cmds" -a clean -d "Clean a specific cache target"
complete -c hyprdeck -n "__fish_seen_subcommand_from storage; and not __fish_seen_subcommand_from $__hyprdeck_storage_cmds" -a battery -d "Inspect or apply T480 battery charge thresholds"
complete -c hyprdeck -n "__fish_seen_subcommand_from storage; and __fish_seen_subcommand_from clean" -a "pacman aur docker pip npm gradle ollama" -d "Cache target"
complete -c hyprdeck -n "__fish_seen_subcommand_from storage; and __fish_seen_subcommand_from battery" -a "status desk-80 balanced-85 travel-100" -d "Battery preset"

# init-config flags
complete -c hyprdeck -n "__fish_seen_subcommand_from init-config" -l force -d "Overwrite existing config.toml"
