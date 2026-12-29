#!/usr/bin/env python3
"""Group multi-variant weapon submeshes into clean human-readable weapon families.

Example:
  testw@2.02.2 / sadras_cavalry / shield0 (12 variants: s5..s9, 10, 17..22)
  -> ONE family card: `SHLD-001` with a 12-item variant dropdown inside.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEAPONS_JSON = ROOT / "static" / "data" / "rigs" / "weapons.json"
ITEM_TYPES_JSON = ROOT / "static" / "data" / "weapon_item_types.json"
OUT_JSON = ROOT / "static" / "data" / "weapon_families.json"

TYPE_PREFIX: dict[str, str] = {
    "shield": "SHLD",
    "sword_1h": "SWRD",
    "axe_1h": "AXE",
    "mace_1h": "MACE",
    "dagger": "DAGR",
    "spear": "SPR",
    "lance": "LNCE",
    "polearm": "POLE",
    "two_hand": "2HW",
    "bow": "BOW",
    "crossbow": "XBOW",
    "firearm": "GUN",
    "banner": "BANR",
    "ammo_quiver": "QUIV",
    "scabbard_holster": "SCAB",
    "stirrup_tack": "STRP",
    "artillery": "ARTL",
    "equipment": "EQP",
}


def main() -> int:
    weapons = json.loads(WEAPONS_JSON.read_text(encoding="utf-8"))
    it_doc = json.loads(ITEM_TYPES_JSON.read_text(encoding="utf-8"))
    it_map = {e["m8"]: e for e in it_doc["entries"]}

    grouped: dict[tuple[str, str, str, str], list[dict]] = defaultdict(list)
    for w in weapons:
        m8 = w["m8"]
        it = it_map.get(m8, {})
        item_type = it.get("item_type", "equipment")
        skin0 = (w.get("skins") or [{}])[0]
        mod_id = skin0.get("mod") or ""
        unit_key = w.get("mp") or ""
        sub = (skin0.get("sub") or "").strip()
        grp_name = sub.split(":", 1)[0].strip().lower() if ":" in sub else (w.get("kit_group") or "default")
        grouped[(item_type, mod_id, unit_key, grp_name)].append(w)

    counters: Counter[str] = Counter()
    families: list[dict] = []
    for (item_type, mod_id, unit_key, grp_name), items in sorted(grouped.items()):
        counters[item_type] += 1
        pfx = TYPE_PREFIX.get(item_type, "EQP")
        fam_id = f"{pfx}-{counters[item_type]:03d}"
        first_it = it_map.get(items[0]["m8"], {})
        variants = []
        for w in items:
            s0 = (w.get("skins") or [{}])[0]
            sub = (s0.get("sub") or "").strip()
            var_name = sub.split(":", 1)[1].strip() if ":" in sub else w.get("key") or w["m8"]
            variants.append({
                "m8": w["m8"],
                "key": w.get("key") or w["m8"],
                "variant": var_name,
                "code": s0.get("code") or "",
                "legacy_sub": sub,
            })
        display_name = f"{fam_id} · {unit_key} ({grp_name})" if unit_key else f"{fam_id} ({grp_name})"
        families.append({
            "family_id": fam_id,
            "display_name": display_name,
            "item_type": item_type,
            "source_mod": mod_id,
            "source_unit": unit_key,
            "group_name": grp_name,
            "usage_modes": first_it.get("usage_modes") or ["foot"],
            "has_mode_toggle": bool(first_it.get("has_mode_toggle", False)),
            "companion_slots": first_it.get("companion_slots") or [],
            "variant_count": len(variants),
            "variants": variants,
        })

    doc = {
        "schema_version": 1,
        "family_count": len(families),
        "variant_total": sum(f["variant_count"] for f in families),
        "families": families,
    }
    OUT_JSON.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    multi = sum(1 for f in families if f["variant_count"] > 1)
    print(f"Wrote {OUT_JSON}: {len(families)} families (collapsed from {doc['variant_total']} variants; {multi} multi-variant families)")
    for t, c in sorted(counters.items(), key=lambda x: -x[1]):
        print(f"  {TYPE_PREFIX.get(t,'EQP'):5s} ({t:16s}): {c:3d} families")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
