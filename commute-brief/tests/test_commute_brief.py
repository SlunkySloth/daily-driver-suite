"""Comprehensive test suite for commute-brief."""

from __future__ import annotations

import io
import json
import urllib.error
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from commute_brief.cli import main as cli_main
from commute_brief.config import BriefConfig
from commute_brief.curriculum import (
    BOOK_CHAPTERS,
    DSA_PATTERNS,
    INTERVIEW_DRILLS,
    get_builtin_curriculum,
)
from commute_brief.exporters import export_epub, export_html, export_obsidian_markdown
from commute_brief.ingest import (
    extract_text,
    ingest_book_file,
    load_ingested_library,
    split_into_commute_chunks,
)
from commute_brief.scheduler import compose_daily_pack, load_state
from commute_brief.synthesizer import synthesize_unit


def _make_cfg(tmp_path: Path) -> BriefConfig:
    return BriefConfig(
        output_dir=tmp_path / "output",
        obsidian_vault_dir=tmp_path / "obsidian",
        state_file=tmp_path / "data" / "state.json",
        library_file=tmp_path / "data" / "ingested_library.json",
    )


# ---------------------------------------------------------------------------
# 1. Built-in Curriculum Integrity
# ---------------------------------------------------------------------------


def test_builtin_curriculum_rigor_and_completeness() -> None:
    assert len(BOOK_CHAPTERS) >= 6
    assert len(DSA_PATTERNS) >= 6
    assert len(INTERVIEW_DRILLS) >= 6

    all_units = get_builtin_curriculum()
    ids = [u.id for u in all_units]
    assert len(ids) == len(set(ids)), "Duplicate StudyUnit IDs found"

    for unit in all_units:
        assert unit.title.strip()
        assert unit.source_book.strip()
        assert len(unit.intuition) >= 80
        assert len(unit.core_concepts) >= 3
        assert unit.ascii_diagram.strip()
        assert unit.worked_example.strip()
        assert len(unit.common_pitfalls) >= 2
        assert len(unit.active_recall) >= 2
        for qa in unit.active_recall:
            assert qa.question.strip() and qa.answer.strip()

    for dsa in DSA_PATTERNS:
        assert dsa.invariant.strip(), f"Missing invariant on {dsa.id}"
        assert dsa.complexity.strip(), f"Missing complexity on {dsa.id}"
        assert "def " in dsa.python_code, f"Missing Python template on {dsa.id}"
        assert "#include" in dsa.cpp_code, f"Missing C++17 template on {dsa.id}"
        assert len(dsa.practice_problems) >= 3, f"Need >=3 practice problems on {dsa.id}"


# ---------------------------------------------------------------------------
# 2. Book Chapter Ingestion (.md, .txt, dynamically generated .epub, chunking)
# ---------------------------------------------------------------------------


def test_ingest_markdown_and_txt_with_chunk_splitting(tmp_path: Path) -> None:
    lib_file = tmp_path / "library.json"

    # Build a long synthetic markdown chapter (~1,600 words across 4 headings)
    para = " ".join(["paging", "virtual", "memory", "tlb", "frame", "table", "cache", "stride"] * 25)
    md_content = "\n\n".join(
        [
            f"# Section {i}: Paging Trade-offs Part {i}\n\n{para}\n\n- Key bullet {i}A\n- Key bullet {i}B"
            for i in range(1, 5)
        ]
    )
    md_file = tmp_path / "ostep_long.md"
    md_file.write_text(md_content, encoding="utf-8")

    chunks = split_into_commute_chunks(md_content, chunk_minutes=3, words_per_minute=150, min_chunk_words=200)
    assert len(chunks) >= 2
    assert all(c.total == len(chunks) for c in chunks)

    units = ingest_book_file(
        md_file,
        library_file=lib_file,
        book_title="OSTEP Extended",
        chunk_minutes=3,
        words_per_minute=150,
    )
    assert len(units) >= 2
    assert all(u.is_user_ingested for u in units)
    assert all(u.kind == "book_chapter" for u in units)

    # Also test plain text ingestion
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("Dynamic programming converts exponential recursion into polynomial table lookups.\n\n" * 40, encoding="utf-8")
    txt_units = ingest_book_file(txt_file, library_file=lib_file, book_title="DP Notes")
    assert len(txt_units) == 1

    persisted = load_ingested_library(lib_file)
    assert len(persisted) == len(units) + 1


def test_ingest_dynamically_generated_epub(tmp_path: Path) -> None:
    epub_path = tmp_path / "sample_book.epub"
    container = (
        '<?xml version="1.0"?>'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>"
    )
    opf = (
        '<?xml version="1.0"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        "<manifest>"
        '<item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/>'
        '<item id="c2" href="ch2.xhtml" media-type="application/xhtml+xml"/>'
        "</manifest>"
        '<spine><itemref idref="c1"/><itemref idref="c2"/></spine>'
        "</package>"
    )
    ch1 = (
        '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
        "<h1>LSM-Trees Internals</h1><p>MemTables flush sorted SSTables sequentially to NVMe.</p>"
        "</body></html>"
    )
    ch2 = (
        '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
        "<h1>Bloom Filters</h1><p>Bloom filters reject absent keys with zero false negatives.</p>"
        "</body></html>"
    )

    with zipfile.ZipFile(epub_path, "w") as zf:
        zf.writestr("mimetype", b"application/epub+zip")
        zf.writestr("META-INF/container.xml", container)
        zf.writestr("OEBPS/content.opf", opf)
        zf.writestr("OEBPS/ch1.xhtml", ch1)
        zf.writestr("OEBPS/ch2.xhtml", ch2)

    extracted = extract_text(epub_path)
    assert "LSM-Trees Internals" in extracted
    assert "Bloom filters reject absent keys" in extracted

    units = ingest_book_file(epub_path, library_file=tmp_path / "lib.json", book_title="DDIA Mini")
    assert len(units) == 1
    assert "DDIA Mini" in units[0].title


# ---------------------------------------------------------------------------
# 3. Scheduler (40-min budget, priority, dry-run, spaced repetition)
# ---------------------------------------------------------------------------


def test_scheduler_budget_priority_and_spaced_repetition(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)

    # Ingest a user book chapter so scheduler prioritizes it on Day 1
    sample_md = tmp_path / "custom_rl.md"
    sample_md.write_text("# Policy Gradients\n\nREINFORCE updates policy parameters via log-prob weighted returns.\n", encoding="utf-8")
    ingested = ingest_book_file(sample_md, library_file=cfg.library_file, book_title="Sutton Custom")

    day1 = date(2026, 3, 1)

    # Dry-run should not advance state
    dry_pack = compose_daily_pack(cfg, pack_date=day1, synthesis_mode="offline", dry_run=True)
    assert not cfg.state_file.exists()
    assert len(dry_pack.units) >= 3
    assert 35 <= dry_pack.estimated_minutes <= 46
    assert dry_pack.units[0].id == ingested[0].id  # user-ingested chapter prioritized first!

    # Real Day 1 run
    pack1 = compose_daily_pack(cfg, pack_date=day1, synthesis_mode="offline")
    assert 35 <= pack1.estimated_minutes <= 46
    assert {"book_chapter", "dsa_pattern", "interview_drill"}.issubset({u.kind for u in pack1.units})
    assert pack1.spaced_recall == []
    assert load_state(cfg.state_file).pack_count == 1

    # Day 2 (+1 day): should pick NEW units AND inject spaced-repetition cards from Day 1 (1d interval)!
    day2 = day1 + timedelta(days=1)
    pack2 = compose_daily_pack(cfg, pack_date=day2, synthesis_mode="offline")
    assert pack2.pack_number == 2
    assert {u.id for u in pack2.units}.isdisjoint({u.id for u in pack1.units})
    assert len(pack2.spaced_recall) >= 1
    assert all(card.studied_on == day1.isoformat() for card in pack2.spaced_recall)
    assert all(card.interval_days == 1 for card in pack2.spaced_recall)

    # Day 5 (+4 days from Day 1): Day 1 units advanced to stage 1 (3d interval) -> due again!
    day5 = day1 + timedelta(days=4)
    pack3 = compose_daily_pack(cfg, pack_date=day5, synthesis_mode="offline")
    assert len(pack3.spaced_recall) >= 1
    assert any(card.interval_days == 3 for card in pack3.spaced_recall)


# ---------------------------------------------------------------------------
# 4. Exporters: EPUB 3, Standalone HTML + Index, Obsidian Markdown
# ---------------------------------------------------------------------------


def test_epub3_spec_compliance_and_xml_validity(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    compose_daily_pack(cfg, pack_date=date(2026, 4, 9), synthesis_mode="offline")
    pack = compose_daily_pack(cfg, pack_date=date(2026, 4, 10), synthesis_mode="offline")
    assert len(pack.spaced_recall) >= 1
    epub_path = export_epub(pack, cfg.output_dir)

    assert epub_path.exists()
    with zipfile.ZipFile(epub_path, "r") as zf:
        infos = zf.infolist()
        # Spec: mimetype must be FIRST and stored UNCOMPRESSED
        assert infos[0].filename == "mimetype"
        assert infos[0].compress_type == zipfile.ZIP_STORED
        assert zf.read("mimetype") == b"application/epub+zip"

        names = set(zf.namelist())
        assert "META-INF/container.xml" in names
        assert "OEBPS/content.opf" in names
        assert "OEBPS/nav.xhtml" in names
        assert "OEBPS/styles.css" in names
        assert "OEBPS/ch00_overview.xhtml" in names
        assert "OEBPS/ch99_active_recall.xhtml" in names

        # Every single XML/OPF/XHTML document inside the EPUB MUST parse cleanly!
        for name in names:
            if name.endswith((".xml", ".opf", ".xhtml")):
                ET.fromstring(zf.read(name))


def test_html_reader_and_archive_index_generation(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    pack = compose_daily_pack(cfg, pack_date=date(2026, 4, 11), synthesis_mode="offline")
    html_path = export_html(pack, cfg.output_dir)

    html_text = html_path.read_text(encoding="utf-8")
    # Matte navy/black + electric blue + warm gold theme
    assert "#0b101b" in html_text
    assert "#38bdf8" in html_text
    assert "#e5b84b" in html_text
    # Interactive widgets
    assert 'id="read-progress"' in html_text
    assert 'data-lang="python"' in html_text
    assert 'data-lang="cpp"' in html_text
    assert 'class="recall-toggle"' in html_text

    # Archive index + manifest
    index_path = cfg.output_dir / "index.html"
    manifest_path = cfg.output_dir / "manifest.json"
    assert index_path.exists()
    assert manifest_path.exists()
    index_html = index_path.read_text(encoding="utf-8")
    assert "2026-04-11-commute-brief.html" in index_html
    assert "2026-04-11-commute-brief.epub" in index_html
    assert "2026-04-11-commute-brief.md" in index_html


def test_obsidian_markdown_exporter(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    pack = compose_daily_pack(cfg, pack_date=date(2026, 4, 12), synthesis_mode="offline")
    written = export_obsidian_markdown(
        pack,
        cfg.output_dir,
        obsidian_vault_dir=cfg.obsidian_vault_dir,
    )
    assert len(written) == 2
    assert all(p.exists() for p in written)

    md = written[0].read_text(encoding="utf-8")
    assert md.startswith("---\n")
    assert "date: 2026-04-12" in md
    assert "reading_minutes:" in md
    assert "status: unread" in md
    assert "tracks:" in md
    assert "tags:" in md
    assert "```python" in md
    assert "```cpp" in md
    assert "> [!question]- " in md
    assert "[[Commute Brief Index]]" in md


# ---------------------------------------------------------------------------
# 5. Synthesizer (Offline polish, mocked Ollama success, mocked Ollama fallback)
# ---------------------------------------------------------------------------


class _DummyResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._buf = io.BytesIO(payload)
        self.status = status

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self) -> _DummyResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_synthesizer_ollama_success_and_fallback(tmp_path: Path) -> None:
    cfg = _make_cfg(tmp_path)
    sample = tmp_path / "ch.md"
    sample.write_text("# B-Tree Splitting\n\nWhen a B-Tree leaf fills up, it splits into two half-full pages.\n", encoding="utf-8")
    unit = ingest_book_file(sample, library_file=cfg.library_file, book_title="DDIA")[0]

    # 1. Mocked Ollama success
    llm_json = {
        "intuition": "B-Trees stay balanced by splitting full leaf pages and promoting the median key upward.",
        "core_concepts": ["Fixed 4-16 KiB pages", "WAL protects partial page splits"],
        "ascii_diagram": "[Root] -> [Leaf A | Leaf B]",
        "worked_example": "Splitting a 4-key leaf promotes key #3 to parent.",
        "common_pitfalls": ["Forgetting crash safety during multi-page splits"],
        "active_recall": [
            {"question": "Why do B-Trees still need a WAL?", "answer": "To recover safely if power fails mid-page-split.", "hint": "Crash atomicity"}
        ],
    }
    ollama_envelope = json.dumps({"response": json.dumps(llm_json)}).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=_DummyResponse(ollama_envelope)):
        synth, mode = synthesize_unit(unit, cfg, mode="ollama")
    assert mode.startswith("ollama:")
    assert "promoting the median key" in synth.intuition
    assert synth.ascii_diagram == "[Root] -> [Leaf A | Leaf B]"
    assert len(synth.active_recall) == 1

    # 2. Mocked Ollama unreachable -> safe fallback to offline mode
    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("Connection refused")):
        fallback_unit, fb_mode = synthesize_unit(unit, cfg, mode="ollama")
    assert fb_mode == "offline-fallback"
    assert fallback_unit.title == unit.title
    assert "Chapter Study Map" in fallback_unit.ascii_diagram


# ---------------------------------------------------------------------------
# 6. End-to-End CLI Commands
# ---------------------------------------------------------------------------


def test_cli_end_to_end_commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out_dir = tmp_path / "out"
    obs_dir = tmp_path / "vault"
    state_file = tmp_path / "state.json"
    lib_file = tmp_path / "lib.json"

    sample_book = Path(__file__).resolve().parent.parent / "books" / "sample_ostep_virtual_memory.md"
    assert sample_book.exists()

    assert (
        cli_main(
            [
                "ingest",
                str(sample_book),
                "--book",
                "OSTEP Sample",
                "--chunk-minutes",
                "20",
                "--library-file",
                str(lib_file),
            ]
        )
        == 0
    )

    assert (
        cli_main(
            [
                "generate",
                "--date",
                "2026-05-01",
                "--out-dir",
                str(out_dir),
                "--obsidian-dir",
                str(obs_dir),
                "--mode",
                "offline",
                "--minutes",
                "40",
                "--state-file",
                str(state_file),
                "--library-file",
                str(lib_file),
            ]
        )
        == 0
    )

    assert (out_dir / "2026-05-01-commute-brief.html").exists()
    assert (out_dir / "2026-05-01-commute-brief.epub").exists()
    assert (out_dir / "2026-05-01-commute-brief.md").exists()
    assert (out_dir / "index.html").exists()
    assert (obs_dir / "2026-05-01-commute-brief.md").exists()

    assert cli_main(["list-tracks", "--state-file", str(state_file), "--library-file", str(lib_file)]) == 0
    assert cli_main(["status", "--state-file", str(state_file), "--library-file", str(lib_file)]) == 0

    # Test interactive quiz with mocked input
    inputs = iter(["", "q"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    assert cli_main(["quiz", "--limit", "3", "--state-file", str(state_file), "--library-file", str(lib_file)]) == 0
