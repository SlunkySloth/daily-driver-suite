# commute-brief

**A hybrid offline/cloud 7:30 AM 40-minute commute deep-understanding study pipeline** built for CS (AI & ML) students preparing for competitive programming, SWE internships, and systems/ML depth—not shallow AI news digests.

Every morning before your 7:30 AM bus, `commute-brief` composes a focused **~40-minute pack**:
- **~20 min — Book Chapter Deep-Dive** (your own dropped-in `.pdf`/`.epub`/`.md` chapters prioritized first, followed by built-in deep dives from *OSTEP*, *DDIA*, *Sutton & Barto RL*, *Build an LLM from Scratch*, and *Crafting Interpreters*)
- **~12 min — DSA & Competitive Programming Pattern** (intuition, invariant, complexity, worked dry-run, **Python 3 + C++17** templates, and 3 real LeetCode/Codeforces problems)
- **~8 min — SWE & AI/ML Interview Cracking Drill + Spaced-Repetition Recall** (pulling active-recall flashcards from units you studied 1, 3, 7, and 14 days ago)

Exports all three formats in one shot:
1. **Standalone Matte-Navy HTML Reader** (`YYYY-MM-DD-commute-brief.html` + `index.html` archive for GitHub Pages) — sticky reading-progress bar, interactive Python/C++ tab switcher, click-to-reveal flashcards, zero external dependencies.
2. **Valid EPUB 3 E-Book** (`YYYY-MM-DD-commute-brief.epub`) — ready for iPad Apple Books / KOReader with separate chapters and an Active Recall quiz chapter.
3. **Obsidian Markdown Note** (`YYYY-MM-DD-commute-brief.md`) — YAML frontmatter, wikilinks, fenced Python/C++ blocks, and collapsible `> [!question]-` flashcards.

---

## Quick Start

```bash
# 1. Generate today's 40-minute pack (100% offline works out of the box!)
commute-brief generate --out-dir ./output

# 2. Preview without advancing spaced-repetition state
commute-brief generate --dry-run --minutes 40

# 3. Inspect all tracks and completion progress
commute-brief list-tracks
commute-brief status

# 4. Run a quick active-recall quiz in your terminal
commute-brief quiz --limit 5
```

---

## Dropping In Your Own Books (PDF / EPUB / Markdown / TXT)

Drop any textbook chapter or full book into `books/` (or anywhere on disk) and ingest it:

```bash
# Try the included sample chapter first
commute-brief ingest books/sample_ostep_virtual_memory.md --book "OSTEP" --chunk-minutes 20

# Or ingest your own textbook PDF / EPUB (automatically split into ~20-min bus chunks!)
commute-brief ingest ~/Books/ddia_ch3.pdf --book "Designing Data-Intensive Applications" --chunk-minutes 20
commute-brief ingest ~/Books/crafting_interpreters.epub --book "Crafting Interpreters"
```

- Long chapters are split cleanly on heading and paragraph boundaries (~2,500–3,600 words per 20-minute chunk) so a 40-page chapter becomes a multi-day commute queue.
- User-ingested chunks are stored in `data/ingested_library.json` and automatically scheduled **ahead** of built-in book chapters.

---

## Hybrid Local Ollama vs. 100% Offline Mode

- **Offline Mode (`--mode offline`)**: Zero API keys, zero network calls. Built-in units are deeply authored; ingested chapters are cleanly structured with reading maps, extracted headings/bullets, and active-recall prompts.
- **Local Ollama (`--mode ollama` or `--mode auto`)**: If local Ollama is running (`http://localhost:11434`) with `qwen2.5-coder:7b`:
  ```bash
  ollama pull qwen2.5-coder:7b
  commute-brief generate --mode ollama
  ```
  Raw ingested book chunks are synthesized into crisp Intuition, ASCII Diagrams, Worked Examples, Common Pitfalls, and 3 Active-Recall Q&As—with automatic safe fallback to offline mode if Ollama is stopped or times out.
- **Optional Gemini API (`GEMINI_API_KEY`)**: Set `GEMINI_API_KEY` (locally or in GitHub Secrets) for cloud synthesis when Ollama isn't running.

---

## Arch Linux 6:45 AM Local `systemd --user` Timer

Ready in your Obsidian vault and EPUB output directory every morning at **6:45 AM** before your 7:30 AM bus:

```bash
mkdir -p ~/.config/systemd/user
cp systemd/commute-brief.service systemd/commute-brief.timer ~/.config/systemd/user/

# Edit COMMUTE_BRIEF_OBSIDIAN_DIR in ~/.config/systemd/user/commute-brief.service if desired
systemctl --user daemon-reload
systemctl --user enable --now commute-brief.timer

# Verify schedule & test a manual run
systemctl --user list-timers commute-brief.timer
systemctl --user start commute-brief.service
```

---

## GitHub Actions (6:45 AM IST) + GitHub Pages & EPUB Delivery

A ready-to-wire workflow template lives at [`workflows/commute-brief-daily.yml`](workflows/commute-brief-daily.yml):
- Fires daily at `15 1 * * *` UTC (**6:45 AM IST**) and supports manual `workflow_dispatch`.
- Publishes `output/index.html`, daily interactive HTML readers, `.epub`, and `.md` to **GitHub Pages** so you can open today's pack or download the EPUB directly on your iPad/phone.
- Runs 100% free without any API key (or uses `GEMINI_API_KEY` secret if configured).

---

## Development & Tests

```bash
PYTHONPATH=src ../.venv/bin/pytest
../.venv/bin/ruff check src tests
```
