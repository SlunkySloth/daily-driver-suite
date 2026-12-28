"""Book chapter ingestion engine for Markdown, plain text, EPUB, and PDF files.

Splits long textbook chapters on heading/paragraph boundaries into ~20-minute
commute chunks (default ~3,600 words at 180 WPM, clamped to comfortable reading
bounds) and persists them to the local ingested library JSON so the scheduler
automatically weaves them into daily packs.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from commute_brief.models import QA, StudyUnit

try:
    from pypdf import PdfReader  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - optional dependency
    PdfReader = None  # type: ignore[assignment]


class _HTMLTextExtractor(HTMLParser):
    """Lightweight stdlib HTML/XHTML to readable text/markdown converter."""

    BLOCK_TAGS = {"p", "div", "section", "article", "li", "tr", "br", "pre", "blockquote"}
    HEADING_TAGS = {"h1", "h2", "h3", "h4"}
    SKIP_TAGS = {"script", "style", "nav", "head"}

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0
        self._heading_level: int | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t in self.HEADING_TAGS:
            self._heading_level = int(t[1])
            self._parts.append("\n\n" + "#" * self._heading_level + " ")
        elif t == "li":
            self._parts.append("\n- ")
        elif t in self.BLOCK_TAGS:
            self._parts.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if t in self.HEADING_TAGS:
            self._heading_level = None
            self._parts.append("\n\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        text = html.unescape(data)
        if text.strip():
            self._parts.append(text)

    def get_text(self) -> str:
        raw = "".join(self._parts)
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def _strip_html(content: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(content)
    parser.close()
    return parser.get_text()


def extract_text_from_epub(path: Path) -> str:
    """Extract ordered readable chapter text from an EPUB 2/3 archive using stdlib only."""
    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        spine_paths: list[str] = []

        # 1. Discover OPF package path via META-INF/container.xml
        opf_path: str | None = None
        if "META-INF/container.xml" in names:
            try:
                container_root = ET.fromstring(zf.read("META-INF/container.xml"))
                for elem in container_root.iter():
                    if elem.tag.endswith("rootfile") and "full-path" in elem.attrib:
                        opf_path = elem.attrib["full-path"]
                        break
            except ET.ParseError:
                opf_path = None

        # 2. Follow OPF manifest + spine ordering when available
        if opf_path and opf_path in names:
            opf_dir = str(Path(opf_path).parent)
            opf_prefix = "" if opf_dir in ("", ".") else opf_dir.rstrip("/") + "/"
            try:
                opf_root = ET.fromstring(zf.read(opf_path))
                manifest: dict[str, str] = {}
                for item in opf_root.iter():
                    if item.tag.endswith("item") and "id" in item.attrib and "href" in item.attrib:
                        media = item.attrib.get("media-type", "")
                        if "html" in media or item.attrib["href"].endswith((".xhtml", ".html", ".htm")):
                            manifest[item.attrib["id"]] = opf_prefix + item.attrib["href"]
                for itemref in opf_root.iter():
                    if itemref.tag.endswith("itemref") and "idref" in itemref.attrib:
                        href = manifest.get(itemref.attrib["idref"])
                        if href and href in names:
                            spine_paths.append(href)
            except ET.ParseError:
                spine_paths = []

        # Fallback: sorted XHTML/HTML entries
        if not spine_paths:
            spine_paths = sorted(
                n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")) and "nav" not in n.lower()
            )

        sections: list[str] = []
        for entry in spine_paths:
            raw_html = zf.read(entry).decode("utf-8", errors="replace")
            extracted = _strip_html(raw_html)
            if extracted:
                sections.append(extracted)
        return "\n\n".join(sections).strip()


def extract_text_from_pdf(path: Path) -> str:
    """Extract text from a PDF file using optional `pypdf`."""
    if PdfReader is None:
        raise RuntimeError(
            "PDF ingestion requires `pypdf`. Install with `pip install pypdf` or use .md/.txt/.epub."
        )
    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        cleaned = re.sub(r"\n{3,}", "\n\n", text.strip())
        if cleaned:
            pages.append(cleaned)
    return "\n\n".join(pages).strip()


def extract_text(path: Path) -> str:
    """Extract clean text from `.md`, `.txt`, `.epub`, or `.pdf`."""
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt"}:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    if suffix == ".epub":
        return extract_text_from_epub(path)
    if suffix == ".pdf":
        return extract_text_from_pdf(path)
    raise ValueError(f"Unsupported book format '{suffix}'. Supported: .md, .txt, .epub, .pdf")


@dataclass
class TextChunk:
    """A heading/paragraph-aligned reading chunk."""

    index: int
    total: int
    heading: str
    text: str
    word_count: int


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def split_into_commute_chunks(
    text: str,
    *,
    chunk_minutes: int = 20,
    words_per_minute: int = 180,
    min_chunk_words: int = 300,
) -> list[TextChunk]:
    """Split a long book/chapter on heading & paragraph boundaries into ~20-min commute chunks."""
    target_words = max(min_chunk_words, chunk_minutes * words_per_minute)
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    if not blocks:
        return []

    raw_chunks: list[tuple[str, list[str], int]] = []
    cur_blocks: list[str] = []
    cur_words = 0
    cur_heading = ""
    last_seen_heading = ""

    for block in blocks:
        is_heading = bool(re.match(r"^#{1,4}\s+\S", block))
        block_words = _word_count(block)

        if is_heading:
            heading_clean = re.sub(r"^#{1,4}\s+", "", block.splitlines()[0]).strip()
            # Prefer breaking right before a new major heading once we're >= 65% of target size
            if cur_blocks and cur_words >= int(target_words * 0.65):
                raw_chunks.append((cur_heading or last_seen_heading, cur_blocks, cur_words))
                cur_blocks = []
                cur_words = 0
                cur_heading = heading_clean
            elif not cur_heading:
                cur_heading = heading_clean
            last_seen_heading = heading_clean

        # Hard paragraph boundary split if adding this block significantly exceeds target
        if cur_blocks and (cur_words + block_words) > target_words and cur_words >= int(target_words * 0.5):
            raw_chunks.append((cur_heading or last_seen_heading, cur_blocks, cur_words))
            cur_blocks = []
            cur_words = 0
            cur_heading = last_seen_heading

        # Handle unusually giant single paragraphs by sentence/word slicing
        if block_words > int(target_words * 1.4):
            words = block.split()
            for start in range(0, len(words), target_words):
                piece = " ".join(words[start : start + target_words])
                piece_wc = len(piece.split())
                if cur_blocks:
                    raw_chunks.append((cur_heading or last_seen_heading, cur_blocks, cur_words))
                    cur_blocks = []
                    cur_words = 0
                raw_chunks.append((cur_heading or last_seen_heading, [piece], piece_wc))
            continue

        cur_blocks.append(block)
        cur_words += block_words

    if cur_blocks:
        raw_chunks.append((cur_heading or last_seen_heading, cur_blocks, cur_words))

    total = len(raw_chunks)
    result: list[TextChunk] = []
    for idx, (heading, c_blocks, wc) in enumerate(raw_chunks, start=1):
        result.append(
            TextChunk(
                index=idx,
                total=total,
                heading=heading or f"Part {idx}",
                text="\n\n".join(c_blocks),
                word_count=wc,
            )
        )
    return result


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:48] or "chapter"


def _extract_headings_and_bullets(text: str) -> tuple[list[str], list[str]]:
    headings: list[str] = []
    bullets: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"^#{1,4}\s+\S", s):
            headings.append(re.sub(r"^#{1,4}\s+", "", s))
        elif re.match(r"^[-*•]\s+\S", s):
            bullets.append(re.sub(r"^[-*•]\s+", "", s))
    return headings, bullets


def _first_meaningful_paragraphs(text: str, max_chars: int = 650) -> str:
    paras = [
        p.strip()
        for p in re.split(r"\n\s*\n", text)
        if p.strip() and not p.strip().startswith("#") and not p.strip().startswith("```")
    ]
    out: list[str] = []
    total = 0
    for p in paras:
        clean = re.sub(r"\s+", " ", p)
        if total + len(clean) > max_chars and out:
            break
        out.append(clean)
        total += len(clean)
    return " ".join(out) if out else text[:max_chars].strip()


def chunk_to_study_unit(
    chunk: TextChunk,
    *,
    book_title: str,
    source_path: Path,
    words_per_minute: int = 180,
) -> StudyUnit:
    """Convert an ingested book chunk into a structured offline-ready StudyUnit."""
    digest = hashlib.sha1(f"{source_path.name}:{chunk.index}:{chunk.word_count}".encode()).hexdigest()[:6]
    unit_id = f"ingested-{_slugify(book_title)}-p{chunk.index:02d}-{digest}"
    est_minutes = max(8, min(25, round(chunk.word_count / max(100, words_per_minute))))

    headings, bullets = _extract_headings_and_bullets(chunk.text)
    lead = _first_meaningful_paragraphs(chunk.text)

    core_concepts: list[str] = []
    for h in headings[:5]:
        core_concepts.append(f"Section Focus — {h}")
    for b in bullets[:6]:
        if len(core_concepts) < 7:
            core_concepts.append(b)
    if not core_concepts:
        # Derive sentence highlights from paragraphs
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", lead) if len(s.strip()) > 35]
        core_concepts = sentences[:4] or ["Core reading excerpt prepared from your uploaded book chapter."]

    title = (
        f"{book_title}: {chunk.heading} (Part {chunk.index}/{chunk.total})"
        if chunk.total > 1
        else f"{book_title}: {chunk.heading}"
    )

    recall = [
        QA(
            question=f"In your own words, what problem does '{chunk.heading}' in {book_title} solve?",
            answer=lead[:320] + ("..." if len(lead) > 320 else ""),
            hint="Reconstruct the mechanism before flipping back to the chapter.",
        ),
        QA(
            question=f"Name two key mechanisms or trade-offs covered in '{chunk.heading}'.",
            answer=" | ".join(core_concepts[:3]),
        ),
    ]

    return StudyUnit(
        id=unit_id,
        track="My Books (Ingested)",
        kind="book_chapter",
        title=title,
        source_book=f"{book_title} ({source_path.name})",
        estimated_minutes=est_minutes,
        intuition=lead,
        core_concepts=core_concepts,
        ascii_diagram="",
        worked_example=chunk.text[:2400],
        common_pitfalls=[
            "Reading passively without stopping at each heading to predict the next trade-off.",
            "Skipping worked numbers or edge-case derivations—mentally verify one concrete example on the bus.",
        ],
        active_recall=recall,
        practice_problems=[
            f"Close the reader and sketch the architecture/flow of '{chunk.heading}' from memory.",
            f"Write a 5-line Obsidian summary note linking '{book_title}' to a project you've built.",
        ],
        tags=["ingested", "book", _slugify(book_title)],
        is_user_ingested=True,
        raw_text=chunk.text,
    )


def load_ingested_library(library_file: Path) -> list[StudyUnit]:
    """Load persisted user-ingested StudyUnits from JSON."""
    if not library_file.exists():
        return []
    raw = json.loads(library_file.read_text(encoding="utf-8"))
    return [StudyUnit.from_dict(item) for item in raw.get("units", [])]


def save_ingested_library(library_file: Path, units: list[StudyUnit]) -> None:
    """Persist user-ingested StudyUnits to JSON."""
    library_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "units": [u.to_dict() for u in units]}
    library_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def ingest_book_file(
    path: Path,
    *,
    library_file: Path,
    book_title: str | None = None,
    chunk_minutes: int = 20,
    words_per_minute: int = 180,
) -> list[StudyUnit]:
    """Ingest a book/chapter file, chunk it for commute reading, and append to library JSON."""
    resolved = path.expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Book file not found: {resolved}")

    text = extract_text(resolved)
    if not text:
        raise ValueError(f"No readable text could be extracted from {resolved}")

    inferred_title = book_title or resolved.stem.replace("_", " ").replace("-", " ").title()
    chunks = split_into_commute_chunks(
        text,
        chunk_minutes=chunk_minutes,
        words_per_minute=words_per_minute,
    )
    new_units = [
        chunk_to_study_unit(
            c,
            book_title=inferred_title,
            source_path=resolved,
            words_per_minute=words_per_minute,
        )
        for c in chunks
    ]

    existing = load_ingested_library(library_file)
    existing_ids = {u.id for u in existing}
    merged = list(existing)
    for unit in new_units:
        if unit.id in existing_ids:
            merged = [unit if u.id == unit.id else u for u in merged]
        else:
            merged.append(unit)
    save_ingested_library(library_file, merged)
    return new_units
