#!/usr/bin/env python3
"""Tag `humanoid.json` entries with `unit_role` (`soldier`, `general_officer`, `banner_bearer`)."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUMANOID_JSON = ROOT / "static" / "data" / "rigs" / "humanoid.json"

GEN_RE = re.compile(
    r"(?:^|[_-])(general|captain|officer|commander|king|tsar|knyaz|caesar|caliph|sultan|emperor|prince|heir|marshal|duke|lord|hero)(?:$|[_-]|\d)",
    re.I,
)
FLAG_RE = re.compile(
    r"(?:^|[_-])(flag|flagman|flagcarrier|banner|bannermen|standard)(?:$|[_-]|\d)",
    re.I,
)


def classify_role(entry: dict) -> str:
    mp = str(entry.get("mp", "")).lower()
    k = str(entry.get("key", "")).lower()
    if "_generals_and_captains" in mp or GEN_RE.search(k):
        return "general_officer"
    if FLAG_RE.search(k):
        return "banner_bearer"
    return "soldier"


def main() -> int:
    entries = json.loads(HUMANOID_JSON.read_text(encoding="utf-8"))
    counts = Counter()
    for e in entries:
        role = classify_role(e)
        e["unit_role"] = role
        labels = [lb for lb in (e.get("labels") or []) if not str(lb).startswith("role:")]
        labels.append(f"role:{role}")
        e["labels"] = labels
        counts[role] += 1
    HUMANOID_JSON.write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("unit_role counts:", dict(counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
