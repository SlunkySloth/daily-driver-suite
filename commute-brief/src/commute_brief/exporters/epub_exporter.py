"""Pure-Python valid EPUB 3 generator for iPad Apple Books, KOReader, and Kindle.

Guarantees EPUB 3 spec compliance:
- `mimetype` is the FIRST ZIP entry, stored UNCOMPRESSED (`ZIP_STORED`), exact bytes `application/epub+zip`
- `META-INF/container.xml` points to `OEBPS/content.opf`
- Valid XML/XHTML 1.1 / EPUB 3 markup across every chapter file with strict XML escaping
"""

from __future__ import annotations

import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from commute_brief.models import DailyPack, StudyUnit

_EPUB_CSS = """
body {
  font-family: Georgia, "Iowan Old Style", serif;
  line-height: 1.65;
  color: #161d29;
  margin: 0.8em;
}
h1, h2, h3 {
  font-family: -apple-system, Helvetica, Arial, sans-serif;
  color: #0b101b;
  line-height: 1.25;
}
.kicker {
  font-family: -apple-system, Helvetica, Arial, sans-serif;
  font-size: 0.78em;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #0284c7;
  font-weight: bold;
}
.source {
  font-size: 0.9em;
  color: #475569;
  margin-bottom: 1em;
}
.callout {
  background-color: #f1f5f9;
  border-left: 4px solid #0284c7;
  padding: 0.75em 1em;
  margin: 1em 0;
}
.callout-gold {
  background-color: #fefce8;
  border-left: 4px solid #ca8a04;
  padding: 0.75em 1em;
  margin: 1em 0;
}
pre {
  background-color: #0b101b;
  color: #e6edf7;
  padding: 0.85em;
  border-radius: 6px;
  font-family: "Courier New", monospace;
  font-size: 0.82em;
  white-space: pre-wrap;
  word-break: break-word;
}
.qa-box {
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 0.7em 0.9em;
  margin-bottom: 0.9em;
}
.qa-q { font-weight: bold; margin-bottom: 0.4em; }
.qa-a { color: #1e293b; }
"""


def _xe(text: str) -> str:
    """Strict XML escaping for XHTML text nodes."""
    return xml_escape(text, {'"': "&quot;", "'": "&apos;"})


def _paragraphs_xhtml(text: str) -> str:
    blocks = [b.strip() for b in text.strip().split("\n\n") if b.strip()]
    rendered: list[str] = []
    for block in blocks:
        joined = "<br/>".join(_xe(line) for line in block.splitlines())
        rendered.append(f"<p>{joined}</p>")
    return "\n".join(rendered)


def _wrap_xhtml(title: str, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<!DOCTYPE html>\n"
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="en" xml:lang="en">\n'
        "<head>\n"
        f"  <title>{_xe(title)}</title>\n"
        '  <link rel="stylesheet" type="text/css" href="styles.css"/>\n'
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def _cover_chapter(pack: DailyPack, chapter_links: list[tuple[str, str]]) -> str:
    toc_items = "\n".join(
        f'<li><a href="{_xe(href)}">{_xe(label)}</a></li>' for href, label in chapter_links
    )
    body = f"""
    <div class="kicker">7:30 AM Commute Deep-Understanding Pack • #{pack.pack_number}</div>
    <h1>{_xe(pack.title)}</h1>
    <p class="source">Date: {_xe(pack.date)} • Estimated Reading Time: ~{pack.estimated_minutes} minutes • Mode: {_xe(pack.synthesis_mode)}</p>
    <div class="callout">
      <p><strong>How to read on the bus:</strong> Read the Intuition &amp; Mental Model first, trace the Worked Example mentally, and pause on the Active Recall chapter at the end to test retention without looking back.</p>
    </div>
    <h2>Inside Today&apos;s 40-Minute Pack</h2>
    <ol>
      {toc_items}
    </ol>
    """
    return _wrap_xhtml(pack.title, body)


def _unit_chapter(unit: StudyUnit) -> str:
    kind_label = {
        "book_chapter": "Book Chapter Deep-Dive",
        "dsa_pattern": "DSA & Competitive Programming Pattern",
        "interview_drill": "SWE / AI-ML Interview Cracking Drill",
    }.get(unit.kind, "Study Unit")

    parts: list[str] = [
        f'<div class="kicker">{_xe(kind_label)} • ~{unit.estimated_minutes} min</div>',
        f"<h1>{_xe(unit.title)}</h1>",
        f'<p class="source">{_xe(unit.source_book)} • {_xe(unit.track)}</p>',
    ]
    if unit.complexity:
        parts.append(f'<p><strong>Complexity:</strong> <code>{_xe(unit.complexity)}</code></p>')

    parts.append(f'<div class="callout"><strong>First-Principles Intuition</strong>{_paragraphs_xhtml(unit.intuition)}</div>')

    if unit.invariant:
        parts.append(f'<div class="callout-gold"><strong>Core Invariant</strong>{_paragraphs_xhtml(unit.invariant)}</div>')

    if unit.core_concepts:
        li = "\n".join(f"<li>{_xe(c)}</li>" for c in unit.core_concepts)
        parts.append(f"<h2>Deep Concepts &amp; Mechanics</h2><ul>{li}</ul>")

    if unit.ascii_diagram.strip():
        parts.append(f"<h2>Mental Model Diagram</h2><pre>{_xe(unit.ascii_diagram)}</pre>")

    if unit.worked_example.strip():
        parts.append(f"<h2>Worked Dry-Run</h2>{_paragraphs_xhtml(unit.worked_example)}")

    if unit.python_code.strip():
        parts.append(f"<h2>Python 3 Reference Template</h2><pre>{_xe(unit.python_code)}</pre>")

    if unit.cpp_code.strip():
        parts.append(f"<h2>C++17 Competitive Programming Template</h2><pre>{_xe(unit.cpp_code)}</pre>")

    if unit.common_pitfalls:
        li = "\n".join(f"<li>{_xe(p)}</li>" for p in unit.common_pitfalls)
        parts.append(f"<h2>Common Pitfalls</h2><ul>{li}</ul>")

    if unit.practice_problems:
        li = "\n".join(f"<li>{_xe(p)}</li>" for p in unit.practice_problems)
        parts.append(f"<h2>Practice Problems</h2><ul>{li}</ul>")

    return _wrap_xhtml(unit.title, "\n".join(parts))


def _recall_chapter(pack: DailyPack) -> str:
    parts: list[str] = [
        '<div class="kicker">Active Recall &amp; Spaced Repetition</div>',
        "<h1>Bus-Stop Active Recall Quiz</h1>",
        "<p class=\"source\">Test yourself before reading each answer block.</p>",
    ]

    q_num = 1
    for unit in pack.units:
        if not unit.active_recall:
            continue
        parts.append(f"<h2>{_xe(unit.title)}</h2>")
        for qa in unit.active_recall:
            hint_line = f"<p><em>Hint: {_xe(qa.hint)}</em></p>" if qa.hint else ""
            parts.append(
                f'<div class="qa-box">'
                f'<div class="qa-q">Q{q_num}. {_xe(qa.question)}</div>'
                f"{hint_line}"
                f'<div class="qa-a"><strong>Answer:</strong> {_xe(qa.answer)}</div>'
                f"</div>"
            )
            q_num += 1

    if pack.spaced_recall:
        parts.append("<h2>Spaced Repetition Cards (Previous Days)</h2>")
        for card in pack.spaced_recall:
            parts.append(
                f'<div class="qa-box">'
                f'<p class="source">From {_xe(card.studied_on)} ({card.interval_days}d interval) • {_xe(card.source_title)}</p>'
                f'<div class="qa-q">Q{q_num}. {_xe(card.qa.question)}</div>'
                f'<div class="qa-a"><strong>Answer:</strong> {_xe(card.qa.answer)}</div>'
                f"</div>"
            )
            q_num += 1

    return _wrap_xhtml("Active Recall Quiz", "\n".join(parts))


def _nav_xhtml(pack: DailyPack, chapters: list[tuple[str, str, str]]) -> str:
    nav_items = "\n".join(
        f'      <li><a href="{_xe(href)}">{_xe(title)}</a></li>' for _, href, title in chapters
    )
    body = f"""
    <nav epub:type="toc" id="toc">
      <h1>{_xe(pack.title)}</h1>
      <ol>
{nav_items}
      </ol>
    </nav>
    """
    return _wrap_xhtml("Table of Contents", body)


def _content_opf(pack: DailyPack, chapters: list[tuple[str, str, str]], book_uid: str) -> str:
    modified = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest_items = [
        '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '    <item id="css" href="styles.css" media-type="text/css"/>',
    ]
    spine_items: list[str] = []
    for item_id, href, _ in chapters:
        manifest_items.append(
            f'    <item id="{_xe(item_id)}" href="{_xe(href)}" media-type="application/xhtml+xml"/>'
        )
        spine_items.append(f'    <itemref idref="{_xe(item_id)}"/>')

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">\n'
        '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'    <dc:identifier id="bookid">urn:uuid:{_xe(book_uid)}</dc:identifier>\n'
        f"    <dc:title>{_xe(pack.title)} ({_xe(pack.date)})</dc:title>\n"
        "    <dc:language>en</dc:language>\n"
        "    <dc:creator>commute-brief</dc:creator>\n"
        f"    <dc:date>{_xe(pack.date)}</dc:date>\n"
        f'    <meta property="dcterms:modified">{modified}</meta>\n'
        "  </metadata>\n"
        "  <manifest>\n"
        + "\n".join(manifest_items)
        + "\n  </manifest>\n"
        "  <spine>\n"
        + "\n".join(spine_items)
        + "\n  </spine>\n"
        "</package>\n"
    )


def export_epub(pack: DailyPack, output_dir: Path) -> Path:
    """Build a valid EPUB 3 archive for `pack` and write it to `output_dir`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    epub_path = output_dir / f"{pack.date}-commute-brief.epub"
    book_uid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"commute-brief:{pack.date}:{pack.pack_number}"))

    # Build chapter list: (manifest_id, filename, display_title, xhtml_content)
    unit_chapters: list[tuple[str, str, str, str]] = []
    for idx, unit in enumerate(pack.units, start=1):
        fname = f"ch{idx:02d}_{unit.kind}.xhtml"
        unit_chapters.append((f"ch{idx:02d}", fname, unit.title, _unit_chapter(unit)))

    recall_fname = "ch99_active_recall.xhtml"
    recall_xhtml = _recall_chapter(pack)

    toc_entries = [(fname, title) for _, fname, title, _ in unit_chapters] + [
        (recall_fname, "Active Recall & Spaced Repetition Quiz")
    ]
    cover_xhtml = _cover_chapter(pack, toc_entries)

    all_chapters_meta: list[tuple[str, str, str]] = [
        ("cover", "ch00_overview.xhtml", "Overview"),
        *[(cid, fname, title) for cid, fname, title, _ in unit_chapters],
        ("recall", recall_fname, "Active Recall Quiz"),
    ]

    container_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        "  <rootfiles>\n"
        '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
        "  </rootfiles>\n"
        "</container>\n"
    )

    with zipfile.ZipFile(epub_path, "w") as zf:
        # EPUB 3 requirement: `mimetype` MUST be first and stored uncompressed
        mime_info = zipfile.ZipInfo("mimetype")
        mime_info.compress_type = zipfile.ZIP_STORED
        zf.writestr(mime_info, b"application/epub+zip")

        zf.writestr("META-INF/container.xml", container_xml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr(
            "OEBPS/content.opf",
            _content_opf(pack, all_chapters_meta, book_uid).encode("utf-8"),
            compress_type=zipfile.ZIP_DEFLATED,
        )
        zf.writestr(
            "OEBPS/nav.xhtml",
            _nav_xhtml(pack, all_chapters_meta).encode("utf-8"),
            compress_type=zipfile.ZIP_DEFLATED,
        )
        zf.writestr("OEBPS/styles.css", _EPUB_CSS.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/ch00_overview.xhtml", cover_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

        for _, fname, _, xhtml in unit_chapters:
            zf.writestr(f"OEBPS/{fname}", xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

        zf.writestr(f"OEBPS/{recall_fname}", recall_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

    return epub_path
