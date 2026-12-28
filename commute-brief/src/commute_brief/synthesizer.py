"""Hybrid Offline + Local Ollama + Gemini API study synthesizer.

Transforms raw ingested book chapters into deeply structured mental models,
ASCII diagrams, common pitfalls, and active-recall Q&A cards. Always falls back
cleanly to deterministic offline formatting when no LLM is reachable or when
running in GitHub Actions without API keys.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import replace
from typing import Any, Literal

from commute_brief.config import BriefConfig
from commute_brief.models import QA, StudyUnit

SynthesisMode = Literal["auto", "offline", "ollama", "gemini"]

_PROMPT_TEMPLATE = """You are a rigorous Computer Science & AI/ML tutor preparing a 20-minute deep-understanding morning commute chapter brief for a 3rd-year B.Tech CS student.

Transform the following raw book chapter excerpt into a structured JSON object with NO markdown fences and NO extra prose outside the JSON:
{{
  "intuition": "2-4 sharp sentences explaining the core problem, mental model, and WHY the mechanism exists.",
  "core_concepts": ["4 to 6 crisp, technically rigorous bullet takeaways with exact terminology and trade-offs"],
  "ascii_diagram": "A clean plain-text ASCII diagram (max 74 chars wide, 6-12 lines) illustrating the mechanism or data flow.",
  "worked_example": "A concrete step-by-step numerical or trace walkthrough grounded in the excerpt.",
  "common_pitfalls": ["2 to 4 subtle misconceptions or interview traps"],
  "active_recall": [
    {{"question": "...", "answer": "...", "hint": "..."}},
    {{"question": "...", "answer": "...", "hint": "..."}},
    {{"question": "...", "answer": "...", "hint": "..."}}
  ]
}}

BOOK: {source_book}
CHAPTER: {title}

EXCERPT:
{excerpt}
"""


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Robustly parse a JSON object even if the model wraps it in markdown fences."""
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _apply_llm_payload(unit: StudyUnit, payload: dict[str, Any]) -> StudyUnit:
    """Merge validated LLM fields into a copy of `unit`, preserving safe fallbacks."""
    intuition = str(payload.get("intuition") or unit.intuition).strip()
    raw_concepts = payload.get("core_concepts")
    concepts = (
        [str(c).strip() for c in raw_concepts if str(c).strip()]
        if isinstance(raw_concepts, list) and raw_concepts
        else unit.core_concepts
    )
    ascii_diagram = str(payload.get("ascii_diagram") or unit.ascii_diagram).strip()
    worked_example = str(payload.get("worked_example") or unit.worked_example).strip()

    raw_pitfalls = payload.get("common_pitfalls")
    pitfalls = (
        [str(p).strip() for p in raw_pitfalls if str(p).strip()]
        if isinstance(raw_pitfalls, list) and raw_pitfalls
        else unit.common_pitfalls
    )

    raw_qa = payload.get("active_recall")
    recall: list[QA] = []
    if isinstance(raw_qa, list):
        for item in raw_qa:
            if isinstance(item, dict) and item.get("question") and item.get("answer"):
                recall.append(
                    QA(
                        question=str(item["question"]).strip(),
                        answer=str(item["answer"]).strip(),
                        hint=str(item.get("hint", "")).strip(),
                    )
                )
    if not recall:
        recall = unit.active_recall

    return replace(
        unit,
        intuition=intuition,
        core_concepts=concepts,
        ascii_diagram=ascii_diagram,
        worked_example=worked_example,
        common_pitfalls=pitfalls,
        active_recall=recall,
    )


def _offline_polish(unit: StudyUnit) -> StudyUnit:
    """Deterministically polish raw ingested units when running 100% offline."""
    if not unit.is_user_ingested or not unit.raw_text:
        return unit

    text = unit.raw_text
    headings = [
        re.sub(r"^#{1,4}\s+", "", ln.strip())
        for ln in text.splitlines()
        if re.match(r"^#{1,4}\s+\S", ln.strip())
    ]
    code_blocks = re.findall(r"```(?:\w+)?\n(.*?)```", text, flags=re.DOTALL)
    word_count = len(re.findall(r"\S+", text))

    # Build a clean reading map diagram if none exists
    diagram = unit.ascii_diagram
    if not diagram and headings:
        lines = [f"Chapter Study Map ({word_count} words, ~{unit.estimated_minutes} min)"]
        for idx, h in enumerate(headings[:6], start=1):
            connector = "└──" if idx == min(len(headings), 6) else "├──"
            lines.append(f"  {connector} {idx}. {h[:64]}")
        diagram = "\n".join(lines)

    python_code = unit.python_code
    if not python_code and code_blocks:
        python_code = code_blocks[0].strip()

    return replace(unit, ascii_diagram=diagram, python_code=python_code)


def is_ollama_available(host: str, timeout: float = 1.5) -> bool:
    """Check whether local Ollama daemon is responding."""
    url = host.rstrip("/") + "/api/tags"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _call_ollama(unit: StudyUnit, cfg: BriefConfig) -> dict[str, Any] | None:
    prompt = _PROMPT_TEMPLATE.format(
        source_book=unit.source_book,
        title=unit.title,
        excerpt=(unit.raw_text or unit.worked_example)[:10000],
    )
    body = json.dumps(
        {
            "model": cfg.ollama_model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.2},
        }
    ).encode("utf-8")
    url = cfg.ollama_host.rstrip("/") + "/api/generate"
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=cfg.ollama_timeout_seconds) as resp:
            envelope = json.loads(resp.read().decode("utf-8", errors="replace"))
            return _extract_json_object(str(envelope.get("response", "")))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None


def _call_gemini(unit: StudyUnit, cfg: BriefConfig) -> dict[str, Any] | None:
    if not cfg.gemini_api_key:
        return None
    prompt = _PROMPT_TEMPLATE.format(
        source_book=unit.source_book,
        title=unit.title,
        excerpt=(unit.raw_text or unit.worked_example)[:12000],
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{cfg.gemini_model}:generateContent?key={cfg.gemini_api_key}"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            envelope = json.loads(resp.read().decode("utf-8", errors="replace"))
            text = (
                envelope.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            return _extract_json_object(str(text))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, IndexError, KeyError):
        return None


def resolve_synthesis_mode(requested: SynthesisMode, cfg: BriefConfig) -> str:
    """Resolve `auto` into the active backend (`ollama`, `gemini`, or `offline`)."""
    if requested == "offline":
        return "offline"
    if requested == "ollama":
        return "ollama" if is_ollama_available(cfg.ollama_host) else "offline"
    if requested == "gemini":
        return "gemini" if cfg.gemini_api_key else "offline"
    # auto
    if is_ollama_available(cfg.ollama_host):
        return "ollama"
    if cfg.gemini_api_key:
        return "gemini"
    return "offline"


def synthesize_unit(
    unit: StudyUnit,
    cfg: BriefConfig,
    *,
    mode: SynthesisMode = "auto",
) -> tuple[StudyUnit, str]:
    """Synthesize a StudyUnit using Ollama, Gemini, or offline fallback.

    Built-in handcrafted units are already deeply authored and returned directly
    unless an explicit LLM mode is used on user-ingested raw book chapters.
    Returns `(resulting_unit, effective_mode_used)`.
    """
    if not unit.is_user_ingested:
        return unit, "offline-curated"

    if mode == "offline":
        return _offline_polish(unit), "offline"

    if mode in ("ollama", "auto"):
        payload = _call_ollama(unit, cfg)
        if payload:
            return _apply_llm_payload(unit, payload), f"ollama:{cfg.ollama_model}"
        if mode == "ollama":
            return _offline_polish(unit), "offline-fallback"

    if mode in ("gemini", "auto") and cfg.gemini_api_key:
        payload = _call_gemini(unit, cfg)
        if payload:
            return _apply_llm_payload(unit, payload), f"gemini:{cfg.gemini_model}"
        if mode == "gemini":
            return _offline_polish(unit), "offline-fallback"

    return _offline_polish(unit), "offline"
