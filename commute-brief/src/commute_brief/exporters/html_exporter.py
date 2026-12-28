"""Standalone matte-navy HTML reader and GitHub Pages archive generator.

Aesthetic:
- Matte navy/black surfaces (#0b101b, #121a2b, #182338)
- Electric blue (#38bdf8) & warm gold (#e5b84b) accents (no purple/violet)
- Zero external CSS/JS dependencies for 100% offline bus/iPad reading
- Sticky reading-progress bar, Python/C++ code tab switcher, click-to-reveal flashcards
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from commute_brief.models import QA, DailyPack, StudyUnit

KIND_META = {
    "book_chapter": ("BOOK CHAPTER DEEP-DIVE", "badge-book"),
    "dsa_pattern": ("DSA & CP PATTERN", "badge-dsa"),
    "interview_drill": ("INTERVIEW CRACKING DRILL", "badge-interview"),
}


def _esc(text: str) -> str:
    return html.escape(text, quote=True)


def _paragraphs_html(text: str) -> str:
    blocks = [b.strip() for b in text.strip().split("\n\n") if b.strip()]
    out: list[str] = []
    for block in blocks:
        lines = "<br/>".join(_esc(line) for line in block.splitlines())
        out.append(f"<p>{lines}</p>")
    return "\n".join(out)


def _render_flashcards(cards: list[QA], *, prefix: str, meta_labels: list[str] | None = None) -> str:
    items: list[str] = []
    for idx, qa in enumerate(cards, start=1):
        meta = ""
        if meta_labels and idx - 1 < len(meta_labels) and meta_labels[idx - 1]:
            meta = f'<div class="card-meta">{_esc(meta_labels[idx - 1])}</div>'
        hint_html = f'<div class="card-hint">Hint: {_esc(qa.hint)}</div>' if qa.hint else ""
        items.append(
            f"""
            <article class="recall-card" data-card="{_esc(prefix)}-{idx}">
              {meta}
              <button type="button" class="recall-toggle" aria-expanded="false">
                <span class="recall-q"><span class="q-num">Q{idx}.</span> {_esc(qa.question)}</span>
                <span class="recall-chevron">Reveal Answer</span>
              </button>
              <div class="recall-body" hidden>
                {hint_html}
                <div class="recall-a">{_esc(qa.answer)}</div>
              </div>
            </article>
            """
        )
    return "\n".join(items)


def _render_code_section(unit: StudyUnit, unit_idx: int) -> str:
    has_py = bool(unit.python_code.strip())
    has_cpp = bool(unit.cpp_code.strip())
    if not has_py and not has_cpp:
        return ""

    if has_py and has_cpp:
        return f"""
        <div class="code-tabs" data-tabs="unit-{unit_idx}">
          <div class="tab-bar" role="tablist" aria-label="Implementation language">
            <button type="button" class="tab-btn active" role="tab" aria-selected="true" data-lang="python">Python 3</button>
            <button type="button" class="tab-btn" role="tab" aria-selected="false" data-lang="cpp">C++17 (CP)</button>
            <span class="tab-spacer"></span>
            <button type="button" class="copy-btn" data-copy-target="unit-{unit_idx}">Copy</button>
          </div>
          <pre class="code-pane active" data-pane="python"><code>{_esc(unit.python_code)}</code></pre>
          <pre class="code-pane" data-pane="cpp" hidden><code>{_esc(unit.cpp_code)}</code></pre>
        </div>
        """

    lang_label = "Python 3" if has_py else "C++17"
    code = unit.python_code if has_py else unit.cpp_code
    return f"""
    <div class="code-tabs" data-tabs="unit-{unit_idx}">
      <div class="tab-bar">
        <span class="tab-btn active">{lang_label}</span>
        <span class="tab-spacer"></span>
        <button type="button" class="copy-btn" data-copy-target="unit-{unit_idx}">Copy</button>
      </div>
      <pre class="code-pane active" data-pane="single"><code>{_esc(code)}</code></pre>
    </div>
    """


def _render_unit(unit: StudyUnit, idx: int) -> str:
    label, badge_cls = KIND_META.get(unit.kind, ("STUDY UNIT", "badge-book"))
    concepts_li = "\n".join(f"<li>{_esc(c)}</li>" for c in unit.core_concepts)
    pitfalls_li = "\n".join(f"<li>{_esc(p)}</li>" for p in unit.common_pitfalls)
    problems_li = "\n".join(f"<li>{_esc(p)}</li>" for p in unit.practice_problems)
    tags_html = "".join(f'<span class="tag">#{_esc(t)}</span>' for t in unit.tags)

    invariant_block = ""
    if unit.invariant:
        invariant_block = f"""
        <div class="callout callout-gold">
          <div class="callout-title">Core Invariant</div>
          {_paragraphs_html(unit.invariant)}
        </div>
        """

    complexity_block = ""
    if unit.complexity:
        complexity_block = f'<div class="complexity-pill">Complexity: {_esc(unit.complexity)}</div>'

    diagram_block = ""
    if unit.ascii_diagram.strip():
        diagram_block = f"""
        <div class="sub-block">
          <h3>Mental Model &amp; Architecture</h3>
          <pre class="ascii-box">{_esc(unit.ascii_diagram)}</pre>
        </div>
        """

    worked_block = ""
    if unit.worked_example.strip():
        worked_block = f"""
        <div class="sub-block">
          <h3>Worked Dry-Run / Concrete Trace</h3>
          <div class="worked-box">{_paragraphs_html(unit.worked_example)}</div>
        </div>
        """

    code_block = _render_code_section(unit, idx)
    pitfalls_block = (
        f"""
        <div class="sub-block">
          <h3>Common Pitfalls &amp; Interview Traps</h3>
          <ul class="pitfall-list">{pitfalls_li}</ul>
        </div>
        """
        if pitfalls_li
        else ""
    )

    recall_block = (
        f"""
        <div class="sub-block">
          <h3>Active Recall Check</h3>
          <div class="recall-stack">{_render_flashcards(unit.active_recall, prefix=f"u{idx}")}</div>
        </div>
        """
        if unit.active_recall
        else ""
    )

    problems_block = (
        f"""
        <div class="sub-block">
          <h3>Practice &amp; Follow-Up</h3>
          <ul class="practice-list">{problems_li}</ul>
        </div>
        """
        if problems_li
        else ""
    )

    return f"""
    <section class="study-section" id="unit-{idx}">
      <header class="unit-header">
        <div class="unit-topline">
          <span class="badge {badge_cls}">{label}</span>
          <span class="time-chip">~{unit.estimated_minutes} min</span>
        </div>
        <h2>{_esc(unit.title)}</h2>
        <div class="unit-source">{_esc(unit.source_book)} &middot; {_esc(unit.track)}</div>
        {complexity_block}
      </header>

      <div class="callout callout-blue">
        <div class="callout-title">First-Principles Intuition</div>
        {_paragraphs_html(unit.intuition)}
      </div>

      {invariant_block}

      <div class="sub-block">
        <h3>Deep Concepts &amp; Mechanics</h3>
        <ul class="concept-list">{concepts_li}</ul>
      </div>

      {diagram_block}
      {worked_block}
      {code_block}
      {pitfalls_block}
      {recall_block}
      {problems_block}

      <footer class="tag-row">{tags_html}</footer>
    </section>
    """


_READER_CSS = """
:root {
  --bg: #0b101b;
  --surface: #121a2b;
  --surface-2: #172238;
  --border: #22314d;
  --text: #e6edf7;
  --muted: #93a4bd;
  --blue: #38bdf8;
  --blue-dim: rgba(56, 189, 248, 0.14);
  --gold: #e5b84b;
  --gold-dim: rgba(229, 184, 75, 0.14);
  --danger: #f87171;
  --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  --font-serif: "Iowan Old Style", "Charter", "Georgia", "Cambria", serif;
  --font-mono: "JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-sans);
  line-height: 1.72;
  font-size: 17px;
  -webkit-font-smoothing: antialiased;
}
.progress-bar-wrap {
  position: fixed;
  top: 0; left: 0; right: 0;
  z-index: 100;
  background: rgba(11, 16, 27, 0.92);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border);
}
.progress-track { height: 3px; background: #162033; width: 100%; }
.progress-fill { height: 100%; width: 0%; background: linear-gradient(90deg, var(--blue), var(--gold)); transition: width 0.12s ease-out; }
.top-nav {
  max-width: 860px;
  margin: 0 auto;
  padding: 10px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
}
.brand { color: var(--blue); font-weight: 700; letter-spacing: 0.04em; text-decoration: none; }
.nav-right { display: flex; align-items: center; gap: 10px; color: var(--muted); }
.eta-badge {
  background: var(--gold-dim);
  color: var(--gold);
  border: 1px solid rgba(229, 184, 75, 0.35);
  padding: 2px 10px;
  border-radius: 999px;
  font-weight: 600;
  font-size: 12px;
}
main { max-width: 820px; margin: 0 auto; padding: 78px 18px 80px; }
.hero {
  background: linear-gradient(180deg, var(--surface) 0%, #0e1524 100%);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 26px 24px;
  margin-bottom: 26px;
}
.hero-kicker { color: var(--gold); font-size: 12px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; }
.hero h1 { font-family: var(--font-serif); font-size: clamp(26px, 4vw, 34px); line-height: 1.24; margin: 8px 0 10px; color: #f8fafc; }
.hero-meta { display: flex; flex-wrap: wrap; gap: 10px; color: var(--muted); font-size: 13px; margin-bottom: 16px; }
.toc { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.toc a {
  text-decoration: none;
  color: var(--text);
  background: var(--surface-2);
  border: 1px solid var(--border);
  padding: 6px 12px;
  border-radius: 10px;
  font-size: 13px;
}
.toc a:hover { border-color: var(--blue); color: var(--blue); }
.study-section {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 26px 24px;
  margin-bottom: 26px;
}
.unit-topline { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; }
.badge { font-size: 11px; font-weight: 700; letter-spacing: 0.08em; padding: 4px 10px; border-radius: 999px; }
.badge-book { background: var(--blue-dim); color: var(--blue); border: 1px solid rgba(56, 189, 248, 0.35); }
.badge-dsa { background: var(--gold-dim); color: var(--gold); border: 1px solid rgba(229, 184, 75, 0.38); }
.badge-interview { background: rgba(45, 212, 191, 0.14); color: #5eead4; border: 1px solid rgba(45, 212, 191, 0.35); }
.time-chip { font-size: 12px; color: var(--muted); font-family: var(--font-mono); }
.study-section h2 { font-family: var(--font-serif); font-size: clamp(22px, 3vw, 27px); line-height: 1.28; margin: 4px 0 6px; color: #f8fafc; }
.unit-source { color: var(--muted); font-size: 14px; margin-bottom: 14px; }
.complexity-pill {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 12.5px;
  background: #0d1626;
  border: 1px solid var(--border);
  color: var(--blue);
  padding: 6px 12px;
  border-radius: 8px;
  margin-bottom: 14px;
}
.callout { border-radius: 12px; padding: 16px 18px; margin: 16px 0; font-family: var(--font-serif); font-size: 17.5px; }
.callout p { margin: 0 0 8px; }
.callout p:last-child { margin-bottom: 0; }
.callout-blue { background: var(--blue-dim); border-left: 4px solid var(--blue); }
.callout-gold { background: var(--gold-dim); border-left: 4px solid var(--gold); }
.callout-title { font-family: var(--font-sans); font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 6px; color: var(--text); }
.sub-block { margin-top: 22px; }
.sub-block h3 { font-size: 14px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--blue); margin: 0 0 10px; }
.concept-list, .pitfall-list, .practice-list { padding-left: 20px; margin: 0; }
.concept-list li, .pitfall-list li, .practice-list li { margin-bottom: 10px; }
.pitfall-list li::marker { color: var(--gold); }
.ascii-box {
  background: #080d16;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
  overflow-x: auto;
  font-family: var(--font-mono);
  font-size: 13px;
  line-height: 1.5;
  color: #bae6fd;
  margin: 0;
}
.worked-box {
  background: #0d1525;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px 18px;
  font-size: 15.5px;
}
.worked-box p { margin: 0 0 10px; }
.worked-box p:last-child { margin-bottom: 0; }
.code-tabs { margin-top: 20px; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; background: #080d16; }
.tab-bar { display: flex; align-items: center; gap: 4px; background: #10192b; padding: 8px 10px; border-bottom: 1px solid var(--border); }
.tab-btn {
  border: 1px solid transparent;
  background: transparent;
  color: var(--muted);
  font-family: var(--font-mono);
  font-size: 12.5px;
  padding: 5px 12px;
  border-radius: 7px;
  cursor: pointer;
}
.tab-btn.active { background: var(--blue-dim); color: var(--blue); border-color: rgba(56, 189, 248, 0.4); font-weight: 600; }
.tab-spacer { flex: 1; }
.copy-btn {
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
}
.copy-btn:hover { border-color: var(--gold); color: var(--gold); }
.code-pane { margin: 0; padding: 16px; overflow-x: auto; font-family: var(--font-mono); font-size: 13.5px; line-height: 1.58; color: #e2e8f0; }
.recall-stack { display: flex; flex-direction: column; gap: 10px; }
.recall-card { background: #0d1525; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
.card-meta { font-size: 11.5px; color: var(--gold); padding: 8px 14px 0; font-family: var(--font-mono); }
.recall-toggle {
  width: 100%;
  text-align: left;
  background: transparent;
  border: 0;
  color: var(--text);
  padding: 14px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  font-size: 15.5px;
  font-weight: 600;
  cursor: pointer;
}
.q-num { color: var(--gold); margin-right: 4px; }
.recall-chevron {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--blue);
  background: var(--blue-dim);
  padding: 3px 9px;
  border-radius: 999px;
}
.recall-body { padding: 0 16px 16px; border-top: 1px solid #1a2740; }
.card-hint { font-size: 13px; color: var(--gold); margin-top: 10px; font-style: italic; }
.recall-a { margin-top: 10px; color: #dbe7f7; font-family: var(--font-serif); font-size: 16.5px; }
.tag-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 20px; padding-top: 14px; border-top: 1px solid #1c2942; }
.tag { font-family: var(--font-mono); font-size: 12px; color: var(--muted); background: #0d1525; padding: 3px 8px; border-radius: 6px; }
.footer-note { text-align: center; color: var(--muted); font-size: 13px; margin-top: 32px; }
@media (max-width: 600px) {
  body { font-size: 16px; }
  .study-section, .hero { padding: 18px 15px; }
  .recall-toggle { flex-direction: column; align-items: flex-start; }
}
@media print {
  .progress-bar-wrap, .copy-btn, .recall-chevron { display: none !important; }
  .recall-body { display: block !important; }
  body { background: #fff; color: #111; }
  .study-section, .hero { border: 1px solid #ccc; background: #fff; }
}
"""

_READER_JS = """
(function () {
  var fill = document.getElementById('read-progress');
  var pctLabel = document.getElementById('read-pct');
  function onScroll() {
    var doc = document.documentElement;
    var max = doc.scrollHeight - doc.clientHeight;
    var pct = max > 0 ? Math.min(100, Math.round((window.scrollY / max) * 100)) : 100;
    if (fill) fill.style.width = pct + '%';
    if (pctLabel) pctLabel.textContent = pct + '%';
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  document.querySelectorAll('.recall-toggle').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var body = btn.nextElementSibling;
      var expanded = btn.getAttribute('aria-expanded') === 'true';
      btn.setAttribute('aria-expanded', String(!expanded));
      body.hidden = expanded;
      var chip = btn.querySelector('.recall-chevron');
      if (chip) chip.textContent = expanded ? 'Reveal Answer' : 'Hide Answer';
    });
  });

  document.querySelectorAll('.code-tabs').forEach(function (box) {
    var btns = box.querySelectorAll('.tab-btn[data-lang]');
    var panes = box.querySelectorAll('.code-pane');
    btns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var lang = btn.getAttribute('data-lang');
        btns.forEach(function (b) {
          var active = b === btn;
          b.classList.toggle('active', active);
          b.setAttribute('aria-selected', String(active));
        });
        panes.forEach(function (p) {
          var show = p.getAttribute('data-pane') === lang;
          p.classList.toggle('active', show);
          p.hidden = !show;
        });
      });
    });
    var copy = box.querySelector('.copy-btn');
    if (copy) {
      copy.addEventListener('click', function () {
        var activePane = box.querySelector('.code-pane.active');
        if (!activePane || !navigator.clipboard) return;
        navigator.clipboard.writeText(activePane.innerText).then(function () {
          copy.textContent = 'Copied!';
          setTimeout(function () { copy.textContent = 'Copy'; }, 1400);
        });
      });
    }
  });
})();
"""


def render_pack_html(pack: DailyPack) -> str:
    """Render a standalone zero-dependency HTML document for `pack`."""
    toc_links = []
    sections = []
    for idx, unit in enumerate(pack.units, start=1):
        toc_links.append(f'<a href="#unit-{idx}">{idx}. {_esc(unit.title[:48])}</a>')
        sections.append(_render_unit(unit, idx))

    spaced_section = ""
    if pack.spaced_recall:
        toc_links.append('<a href="#spaced-recall">Spaced Recall Review</a>')
        labels = [
            f"From {c.studied_on} ({c.interval_days}d interval) · {c.source_title}"
            for c in pack.spaced_recall
        ]
        spaced_cards_html = _render_flashcards(
            [c.qa for c in pack.spaced_recall],
            prefix="sr",
            meta_labels=labels,
        )
        spaced_section = f"""
        <section class="study-section" id="spaced-recall">
          <header class="unit-header">
            <div class="unit-topline">
              <span class="badge badge-dsa">SPACED REPETITION REVIEW</span>
              <span class="time-chip">~{min(5, len(pack.spaced_recall))} min</span>
            </div>
            <h2>Active Recall From Previous Commutes</h2>
            <div class="unit-source">Answer out loud or mentally before tapping to reveal.</div>
          </header>
          <div class="recall-stack">{spaced_cards_html}</div>
        </section>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_esc(pack.title)} ({_esc(pack.date)})</title>
  <style>{_READER_CSS}</style>
</head>
<body>
  <div class="progress-bar-wrap">
    <div class="progress-track"><div class="progress-fill" id="read-progress"></div></div>
    <nav class="top-nav">
      <a class="brand" href="index.html">COMMUTE BRIEF</a>
      <div class="nav-right">
        <span class="eta-badge">~{pack.estimated_minutes} min read</span>
        <span id="read-pct">0%</span>
      </div>
    </nav>
  </div>

  <main>
    <header class="hero">
      <div class="hero-kicker">7:30 AM Commute Deep-Understanding Pack &middot; #{pack.pack_number}</div>
      <h1>{_esc(pack.title)}</h1>
      <div class="hero-meta">
        <span>Date: {_esc(pack.date)}</span>
        <span>&middot;</span>
        <span>{len(pack.units)} Deep Units</span>
        <span>&middot;</span>
        <span>Mode: {_esc(pack.synthesis_mode)}</span>
      </div>
      <div class="toc">{"".join(toc_links)}</div>
    </header>

    {"".join(sections)}
    {spaced_section}

    <footer class="footer-note">
      Generated offline-ready by <strong>commute-brief</strong> &middot;
      <a href="{_esc(pack.date)}-commute-brief.epub" style="color:#38bdf8;">Download EPUB 3</a> &middot;
      <a href="{_esc(pack.date)}-commute-brief.md" style="color:#e5b84b;">Obsidian Markdown</a>
    </footer>
  </main>

  <script>{_READER_JS}</script>
</body>
</html>
"""


def export_html(pack: DailyPack, output_dir: Path) -> Path:
    """Write standalone daily HTML reader and refresh `index.html` archive."""
    output_dir.mkdir(parents=True, exist_ok=True)
    html_path = output_dir / f"{pack.date}-commute-brief.html"
    html_path.write_text(render_pack_html(pack), encoding="utf-8")
    update_archive_index(pack, output_dir)
    return html_path


def update_archive_index(pack: DailyPack, output_dir: Path) -> Path:
    """Maintain `manifest.json` and render a matte-navy GitHub Pages `index.html` archive."""
    manifest_path = output_dir / "manifest.json"
    entries: list[dict[str, object]] = []
    if manifest_path.exists():
        try:
            entries = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            entries = []

    record = {
        "date": pack.date,
        "pack_number": pack.pack_number,
        "title": pack.title,
        "estimated_minutes": pack.estimated_minutes,
        "units": [u.title for u in pack.units],
        "html_file": f"{pack.date}-commute-brief.html",
        "epub_file": f"{pack.date}-commute-brief.epub",
        "md_file": f"{pack.date}-commute-brief.md",
    }

    entries = [e for e in entries if e.get("date") != pack.date]
    entries.insert(0, record)
    entries.sort(key=lambda e: str(e.get("date", "")), reverse=True)
    manifest_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")

    cards_html: list[str] = []
    for item in entries:
        unit_list = "".join(f"<li>{_esc(str(u))}</li>" for u in item.get("units", []))
        cards_html.append(
            f"""
            <article class="study-section" style="padding:20px 22px; margin-bottom:18px;">
              <div class="unit-topline">
                <span class="badge badge-book">PACK #{_esc(str(item.get("pack_number", "")))}</span>
                <span class="time-chip">{_esc(str(item.get("date", "")))} &middot; ~{_esc(str(item.get("estimated_minutes", 40)))} min</span>
              </div>
              <h2 style="font-size:21px; margin:8px 0 10px;">
                <a href="{_esc(str(item["html_file"]))}" style="color:#f8fafc; text-decoration:none;">{_esc(str(item["title"]))}</a>
              </h2>
              <ul class="concept-list" style="font-size:14.5px; color:#cbd5e1; margin-bottom:14px;">{unit_list}</ul>
              <div class="toc">
                <a href="{_esc(str(item["html_file"]))}" style="border-color:#38bdf8; color:#38bdf8;">Open Web Reader</a>
                <a href="{_esc(str(item["epub_file"]))}" style="border-color:#e5b84b; color:#e5b84b;">Download EPUB 3 (iPad Books)</a>
                <a href="{_esc(str(item["md_file"]))}">Obsidian Markdown</a>
              </div>
            </article>
            """
        )

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Commute Brief Archive — 7:30 AM CS &amp; DSA Study Packs</title>
  <style>{_READER_CSS}</style>
</head>
<body>
  <main style="padding-top:36px;">
    <header class="hero">
      <div class="hero-kicker">40-Minute Morning Commute Study Archive</div>
      <h1>Commute Brief — Deep CS, DSA/CP &amp; Interview Packs</h1>
      <div class="hero-meta">
        <span>{len(entries)} Daily Packs Ready</span>
        <span>&middot;</span>
        <span>Offline HTML + Apple Books EPUB 3 + Obsidian Markdown</span>
      </div>
    </header>
    {"".join(cards_html)}
  </main>
</body>
</html>
"""
    index_path = output_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    return index_path
