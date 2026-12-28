#!/usr/bin/env python3
"""Export built-in commute-brief curriculum units to JSON for the offline mobile app."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from commute_brief.curriculum import get_builtin_curriculum  # noqa: E402


def main() -> int:
    out_path = Path(__file__).resolve().parents[1] / "src" / "data" / "curriculum.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [unit.to_dict() for unit in get_builtin_curriculum()]
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Exported {len(payload)} study units to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
