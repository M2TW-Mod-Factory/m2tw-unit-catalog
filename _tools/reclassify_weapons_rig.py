#!/usr/bin/env python3
"""Reclassify `static/data/rigs/weapons.json` subcategories to match `weapon_kit_rules.cue`."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEAPONS_JSON = ROOT / "static" / "data" / "rigs" / "weapons.json"


def classify_weapon_subcat(entry: dict) -> str:
    tokens = " ".join([str(entry.get("key", "")), " ".join(entry.get("skels") or [])]).lower()
    skels_lower = {str(s).lower() for s in (entry.get("skels") or [])}
    if any(k in tokens for k in ("quiver", "bolts", "stquiver")) or "qu" in skels_lower:
        return "quiver_ammo"
    if any(k in tokens for k in ("scabbard", "sheath", "fodero", "nozh", "holster", "passivesword")):
        return "scabbard_holster"
    if any(k in tokens for k in ("strap", "sling", "guige", "bandolier", "baldric", "remen", "riemen", "correa", "courroie", "cinghia")):
        return "strap_sling"
    if any(k in tokens for k in ("banner", "flaga", "flag")):
        return "banner_flag"
    if any(k in tokens for k in ("shield", "buckler", "nadshield", "caimaforshield")):
        return "shield"
    if any(k in tokens for k in ("crossbow", "xbow", "bow", "musket", "arquebus", "gun", "pistol", "rifle")):
        return "ranged"
    cur = str(entry.get("subcat") or "melee")
    if cur == "quiver_equip":
        return "equipment"
    return cur


def main() -> int:
    entries = json.loads(WEAPONS_JSON.read_text(encoding="utf-8"))
    before = Counter(e.get("subcat") for e in entries)
    for e in entries:
        e["subcat"] = classify_weapon_subcat(e)
    after = Counter(e.get("subcat") for e in entries)
    WEAPONS_JSON.write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("before:", dict(before))
    print("after:", dict(after))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
