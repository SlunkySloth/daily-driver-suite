# Daily-Driver Suite

A cohesive, local-first suite of three daily tools engineered for an **Arch Linux + Hyprland + Lenovo ThinkPad T480** workflow, a **40-minute 7:30 AM commute study routine**, and an **induction + air-fryer body-recomposition meal plan**.

Built with a unified matte-navy/black, electric-blue, and gold aesthetic across terminal, e-reader, and web PWA.

---

## What's Inside

| Tool | Stack | Purpose |
| :--- | :--- | :--- |
| **[`hyprdeck/`](./hyprdeck)** | Python 3.12 · `Textual` · Fish | ThinkPad T480 & Hyprland control center TUI + CLI — iPad extended display (Weylus/Sunshine), `wf-recorder`/`slurp` YouTube studio presets, 256 GB NVMe cache guard + dual-battery (`BAT0`/`BAT1`) thresholds, and systemd/USB/CUPS peripheral doctor. |
| **[`commute-brief/`](./commute-brief)** | Python 3.12 · Ollama / Offline · EPUB 3 · GitHub Actions | 7:30 AM 40-minute commute deep-study generator — digests **book chapters** (drop in `.pdf`/`.epub`/`.md` or use built-in OSTEP, DDIA, Sutton & Barto, LLM-from-Scratch, Crafting Interpreters tracks), **DSA & Competitive Programming patterns** (Python + C++17 templates), and **SWE/AI-ML interview drills** with spaced-repetition active recall. Exports standalone iPad HTML, valid EPUB 3, and Obsidian Markdown. |
| **[`recomp-planner/`](./recomp-planner)** | React · TypeScript · Vite PWA · Python `SciPy` HiGHS | Offline-first macro meal optimizer for ~1,957 kcal / ≥100g protein with induction stove + air-fryer constraints, Wed/Sun chicken rotation, +250 kcal 10K run-day carb refuels, 7-day ₹ INR grocery lists, and adherence tracking. Includes a companion SciPy LP CLI (`recomp-lp`). |

---

## Quickstart (Arch Linux / Linux)

```bash
git clone https://github.com/SlunkySloth/daily-driver-suite.git
cd daily-driver-suite

# Installs Python venv, links hyprdeck / commute-brief / recomp-lp into ~/.local/bin,
# installs Fish completions, and builds the recomp-planner PWA:
./install.sh

# Add --enable-timer to also enable the daily 06:45 AM commute-brief systemd user timer:
./install.sh --enable-timer
```

Ensure `~/.local/bin` is on your `PATH` (in Fish: `fish_add_path ~/.local/bin`).

---

## Usage Cheat Sheet

### 1. `hyprdeck` — ThinkPad T480 + Hyprland Control Center
```bash
hyprdeck --dry-run          # Launch TUI safely in dry-run preview mode (inspect exact commands)
hyprdeck                    # Launch live TUI (keys: 1-4 tabs, d dry-run, r refresh, l command log, q quit)
hyprdeck status             # Quick Rich telemetry summary (NVMe, BAT0/BAT1, monitors, CUPS)
hyprdeck doctor             # Diagnose external drives, CUPS printers, and systemd shutdown hangs
hyprdeck display ipad-on    # Spin up headless Hyprland display + Weylus/Sunshine for iPad
hyprdeck record start youtube-1080p60
hyprdeck storage battery desk-80
```

### 2. `commute-brief` — 40-Minute Commute Book / DSA / Interview Reader
```bash
# Generate today's 40-minute study pack (HTML + EPUB 3 + Obsidian Markdown):
commute-brief generate --out-dir ~/commute-reads --obsidian-dir ~/Vault/Commute

# Drop any textbook chapter (PDF, EPUB, or Markdown) into your commute queue:
commute-brief ingest ~/Books/ostep-paging.pdf --book "OSTEP" --chunk-minutes 20

# Inspect curriculum progress or run a terminal active-recall quiz:
commute-brief list-tracks
commute-brief status
commute-brief quiz
```

**Cloud + Local Hybrid Automation:**
- **Local (Arch):** `./install.sh --enable-timer` schedules `commute-brief.timer` at **06:45 AM** daily (uses local Ollama `qwen2.5-coder:7b` if running, otherwise falls back cleanly to 100% offline deep dives).
- **Cloud (GitHub Actions):** `.github/workflows/commute-brief-daily.yml` runs daily at **06:45 AM IST (`15 1 * * *` UTC)**, generates your daily pack, uploads `.epub`/`.md` artifacts, and publishes a mobile/iPad archive to GitHub Pages (enable Pages → Source: *GitHub Actions* in repo settings).

### 3. `recomp-planner` — Induction + Air-Fryer Macro Optimizer
```bash
# Run offline PWA locally:
cd recomp-planner && npm run dev

# Or run the exact SciPy HiGHS LP solver from your terminal:
recomp-lp --day wednesday                  # Wed/Sun Chicken rotation
recomp-lp --day tuesday --run-day          # +250 kcal 10K training refuel
recomp-lp --weekly-groceries               # 7-day aggregated INR grocery list
```

---

## Development & Testing

```bash
make test       # Runs pytest (hyprdeck, commute-brief, recomp-lp) + vitest (recomp-planner)
make lint       # Runs ruff + oxlint
make build-pwa  # Production Vite build
```

## License

MIT — see [LICENSE](./LICENSE).
