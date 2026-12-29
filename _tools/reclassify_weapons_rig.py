#!/usr/bin/env python3
"""Assign strict `kit_group` and `subcat` in `static/data/rigs/weapons.json`.

Strictly mirrors the split submesh binding groups defined in `weapon_kit_rules.cue`.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEAPONS_JSON = ROOT / "static" / "data" / "rigs" / "weapons.json"


def _strip_generic(skels: list[str]) -> list[str]:
    return [str(s).lower() for s in skels if str(s).lower() not in ("weapon", "shield", "")]


def classify_weapon_kit_group(entry: dict) -> str:
    groups = _strip_generic(entry.get("skels") or [])
    key_l = str(entry.get("key") or "").lower()
    check = groups + [key_l]

    def has_prefix(*prefs: str) -> bool:
        return any(tok.startswith(p) for tok in check for p in prefs)

    if has_prefix("shieldactive"):
        return "shield_active"
    if has_prefix("shieldpassive"):
        return "shield_passive"
    if has_prefix("shieldstrap", "shield_belt", "strap", "sling", "guige", "bandolier", "baldric", "remen", "riemen", "correa", "courroie", "cinghia"):
        return "shield_strap"
    if has_prefix("quiver", "bolts", "stquiver") or "qu" in groups:
        return "quiver_ammo"
    if has_prefix("scabbard", "sheath", "fodero", "nozh", "holster", "daoqiao", "sword_hilt"):
        return "scabbard_holster"
    if has_prefix("ramrod"):
        return "firearm_ramrod"
    if has_prefix("cannon", "ballista"):
        return "cannon_artillery"
    if has_prefix("banner", "flaga", "flag", "pole"):
        return "banner_pole"
    if has_prefix("primaryinactive"):
        return "primary_inactive"
    if has_prefix("secondaryinactive", "passivesword"):
        return "secondary_inactive"
    if has_prefix("primaryactive"):
        return "primary_active"
    if has_prefix("secondaryactive"):
        return "secondary_active"
    if has_prefix("equipment", "svertok", "sumka"):
        return "equipment"
    if has_prefix("shield", "buckler", "nadshield", "caimaforshield"):
        return "shield_base"
    if any(str(s).lower() == "shield" for s in (entry.get("skels") or [])):
        return "shield_base"
    return "other_weapon"


def main() -> int:
    entries = json.loads(WEAPONS_JSON.read_text(encoding="utf-8"))
    counts = Counter()
    for e in entries:
        kg = classify_weapon_kit_group(e)
        e["kit_group"] = kg
        e["subcat"] = kg
        counts[kg] += 1
    WEAPONS_JSON.write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("kit_group counts:", dict(counts.most_common()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
