#!/usr/bin/env python3
"""Classify all 1,491 weapons.json entries by actual human-facing item_type.

Replaces raw M2TW slot grouping (`primaryactive`/`secondaryactive`) with real
weapon/equipment families (`sword_1h`, `axe_1h`, `mace_1h`, `dagger`, `spear`,
`lance`, `polearm`, `two_hand`, `bow`, `crossbow`, `firearm`, `shield`,
`banner`, `ammo_quiver`, `scabbard_holster`, `stirrup_tack`, `artillery`,
`equipment`).
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEAPONS_JSON = ROOT / "static" / "data" / "rigs" / "weapons.json"
OUT_JSON = ROOT / "static" / "data" / "weapon_item_types.json"
DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"

KEYWORD_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("stirrup_tack", ("stirrup", "buegel", "madeng", "saddle", "reins", "bridle", "harness", "barding", "caparison")),
    ("artillery", ("cannon", "bombard", "culverin", "ballista", "catapult", "trebuchet", "mortar", "serpentine", "rocket")),
    ("ammo_quiver", ("quiver", "stquiver", "bolt", "arrow", "ammo", "ammunition", "cartridge", "flask", "pouch", "sumka", "svertok", "bandolier", "powder", "shot")),
    ("scabbard_holster", ("scabbard", "scabard", "sheath", "fodero", "holster", "nozhn", "nozny", "daoqiao", "bow_case", "bowcase", "case")),
    ("banner", ("banner", "flag", "flaga", "standard", "pennon", "vexillum", "guidon", "qizi")),
    ("shield", (
        "shield", "buckler", "pavise", "pavis", "kite", "targe", "round", "heater", "oval",
        "adarga", "adarge", "almond", "aspis", "hoplon", "pelta", "scutum", "rotella", "rondache",
        "shieldstrap", "shield_belt", "lacci", "sangle", "courroie", "cinghia", "guige", "nadshield", "caimaforshield",
        "turkish_sh", "norman_sh", "wooden_sh", "iron_sh", "kalkan", "dhal", "parry", "shield_", "sh_",
    )),
    ("crossbow", ("crossbow", "xbow", "arbalest", "arbalet", "balestra", "armbrust", "ballesta", "nu_")),
    ("firearm", (
        "musket", "arquebus", "arquebuis", "archibugio", "hookedgun", "hand gun", "handgun",
        "pistol", "rifle", "firelock", "matchlock", "flintlock", "gun", "huoqiang", "ramrod",
        "petronel", "caliver", "blunderbuss", "carbine", "dragoon", "hackbut", "harquebus",
    )),
    ("bow", ("bow", "longbow", "shortbow", "recurve", "composite", "gong", "arco", "arc_")),
    ("lance", ("lance", "couch", "joust", "lancia")),
    ("polearm", (
        "halberd", "pike", "glaive", "bill", "bardiche", "fauchard", "guisarme", "voulge",
        "partisan", "partizan", "naginata", "poleaxe", "polearm", "qiang", "atgeir", "corseque",
        "spetum", "ranseur", "ahlspiess", "berdish", "berdych", "lochaber", "scythe", "trident",
        "pole", "staff", "pika", "alabarda", "hellebarde", "hallebarde",
    )),
    ("two_hand", (
        "2h", "twohand", "two_hand", "zweihander", "zwei", "greatsword", "great_sword", "claymore",
        "bidenhander", "flamberge", "great axe", "greataxe", "great_axe", "dane axe", "daneaxe",
        "longaxe", "long_axe", "nodachi", "odachi", "spadone", "montante", "warscythe", "greatmace",
    )),
    ("spear", (
        "spear", "javelin", "javeline", "jav_", "pilum", "kontos", "assegai", "dory", "sarissa",
        "lancea", "hasta", "pila", "kopye", "kopie", "lanca", "gavelot", "dart", "throwing_spear",
    )),
    ("dagger", (
        "dagger", "knife", "stiletto", "baselard", "rondel", "dirk", "poignard", "khanjar",
        "katar", "kris", "tanto", "wakizashi", "pugio", "seax", "saxe", "misericorde", "cinquedea",
        "machete", "khyber", "kindjal", "shashka_d", "daga", "dolch", "noz", "kinjal",
    )),
    ("axe_1h", (
        "axe", "hatchet", "tomahawk", "tabar", "bearded", "francisca", "balta", "ascia", "hache",
        "axt", "beil", "topor", "labrys", "skegg", "battleaxe", "waraxe", "sagaris", "chisel",
    )),
    ("mace_1h", (
        "mace", "hammer", "warhammer", "flail", "morningstar", "club", "cudgel", "pernach",
        "shestoper", "pick", "maul", "nadziak", "buzdygan", "mazza", "masse", "kolben", "streitkolben",
        "bulava", "kanabo", "kist", "crow", "beak", "bec_de", "war_pick", "gurz", "topuz",
    )),
    ("sword_1h", (
        "sword", "blade", "sabre", "saber", "scimitar", "falchion", "katzbalger", "rapier",
        "shamshir", "kilij", "dao", "gladius", "spatha", "longsword", "arming", "broadsword",
        "cutlass", "estoc", "tuck", "messer", "schiavona", "yataghan", "tulwar", "talwar", "khanda",
        "katana", "tachi", "jian", "spada", "epee", "schwert", "espada", "mech", "sablya", "szabla",
        "saif", "kaskara", "kopis", "xiphos", "falx", "rhomphaia", "khopesh", "claybeg", "backsword",
    )),
]

ALWAYS_DUAL_MODE_TYPES = {"sword_1h", "axe_1h", "mace_1h", "dagger", "shield", "bow", "crossbow", "firearm", "spear"}
MOUNTED_ONLY_TYPES = {"lance", "stirrup_tack"}
FOOT_ONLY_TYPES = {"polearm", "two_hand", "artillery"}

COMPANION_SLOTS_BY_TYPE: dict[str, list[str]] = {
    "sword_1h": ["scabbard_empty", "stowed_sword_in_scabbard"],
    "axe_1h": ["holster_ring", "stowed_axe"],
    "mace_1h": ["holster_ring", "stowed_mace"],
    "dagger": ["sheath_empty", "stowed_dagger_in_sheath"],
    "bow": ["quiver_ammo", "stowed_bow_in_case"],
    "crossbow": ["bolts_ammo", "stowed_crossbow"],
    "firearm": ["ramrod", "powder_flask_pouch", "holster"],
    "shield": ["shield_back_stowed", "shield_strap"],
    "spear": ["shield_companion"],
    "lance": ["shield_companion", "secondary_sidearm"],
    "polearm": ["secondary_sidearm"],
    "two_hand": ["secondary_sidearm"],
    "banner": ["pole"],
    "stirrup_tack": ["mount_horse_skeleton"],
    "ammo_quiver": ["ranged_weapon_anchor"],
    "scabbard_holster": ["blade_anchor"],
    "artillery": ["ramrod_or_ammo"],
    "equipment": [],
}


def classify_by_keyword(key_l: str, sub_l: str) -> str | None:
    for item_type, kws in KEYWORD_RULES:
        if any(kw in key_l for kw in kws):
            return item_type
    for item_type, kws in KEYWORD_RULES:
        if any(kw in sub_l for kw in kws):
            return item_type
    return None


def classify_by_kit_group(kg: str) -> str | None:
    mapping = {
        "shield_active": "shield",
        "shield_passive": "shield",
        "shield_base": "shield",
        "shield_strap": "shield",
        "quiver_ammo": "ammo_quiver",
        "scabbard_holster": "scabbard_holster",
        "banner_pole": "banner",
        "cannon_artillery": "artillery",
        "firearm_ramrod": "firearm",
    }
    return mapping.get(kg)


def classify_by_unit_skeleton(skels: list[str], kg: str) -> str | None:
    s = " ".join(x.lower() for x in skels)
    if kg == "secondary_active":
        if "mace" in s:
            return "mace_1h"
        if "axe" in s:
            return "axe_1h"
        if "knife" in s or "dagger" in s:
            return "dagger"
        return "sword_1h"
    if "hr_lance" in s:
        return "lance"
    if "crossbow" in s:
        return "crossbow"
    if "bow" in s:
        return "bow"
    if "arquebus" in s or "musket" in s or "pistol" in s or "gun" in s:
        return "firearm"
    if "halberd" in s or "pike" in s:
        return "polearm"
    if "2hswordsman" in s or "2h_axe" in s:
        return "two_hand"
    if "spear" in s:
        return "spear"
    if "mace" in s:
        return "mace_1h"
    if "knifeman" in s:
        return "dagger"
    if "sword" in s:
        return "sword_1h"
    return None


def compute_usage_modes(item_type: str, skels: list[str], key_l: str) -> list[str]:
    if item_type in MOUNTED_ONLY_TYPES:
        return ["mounted"]
    if item_type in FOOT_ONLY_TYPES:
        return ["foot"]
    if item_type in ALWAYS_DUAL_MODE_TYPES:
        return ["foot", "mounted"]
    s = " ".join(x.lower() for x in skels)
    is_mnt = "hr_" in s or "horse" in s or any(k in key_l for k in ("stirrup", "buegel", "madeng"))
    return ["mounted"] if is_mnt else ["foot"]


def main() -> int:
    weapons = json.loads(WEAPONS_JSON.read_text(encoding="utf-8"))
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = con.cursor()

    skel_cache: dict[tuple[str, str], list[str]] = {}
    entries_out: list[dict] = []
    counts: Counter[str] = Counter()
    by_method: Counter[str] = Counter()

    for w in weapons:
        m8 = w["m8"]
        key = w.get("key") or ""
        key_l = key.lower()
        kg = (w.get("kit_group") or "").lower()
        skin0 = (w.get("skins") or [{}])[0]
        mod_id = skin0.get("mod") or ""
        unit_key = w.get("mp") or ""
        sub_l = (skin0.get("sub") or "").lower()

        ck = (mod_id, unit_key)
        if ck not in skel_cache:
            row = cur.execute(
                "SELECT c.doc_json FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256 "
                "WHERE m.mod_id=? AND m.kind='modeldb' AND m.record_key=?",
                (mod_id, unit_key),
            ).fetchone()
            sk = json.loads(row[0]).get("skeletons") or [] if row else []
            skel_cache[ck] = sk
        skels = skel_cache[ck]

        item_type = classify_by_keyword(key_l, sub_l)
        method = "keyword"
        if not item_type:
            item_type = classify_by_kit_group(kg)
            method = "kit_group"
        if not item_type:
            item_type = classify_by_unit_skeleton(skels, kg)
            method = "unit_skeleton"
        if not item_type:
            item_type = "equipment"
            method = "fallback_equipment"

        usage_modes = compute_usage_modes(item_type, skels, key_l)
        counts[item_type] += 1
        by_method[method] += 1
        entries_out.append({
            "m8": m8,
            "key": key,
            "item_type": item_type,
            "classified_by": method,
            "usage_modes": usage_modes,
            "has_mode_toggle": len(usage_modes) > 1,
            "companion_slots": COMPANION_SLOTS_BY_TYPE.get(item_type, []),
            "source_mod": mod_id,
            "source_unit": unit_key,
            "legacy_kit_group": kg or "other_weapon",
        })

    con.close()

    doc = {
        "schema_version": 1,
        "total_count": len(entries_out),
        "unclassified_count": 0,
        "counts_by_type": dict(counts.most_common()),
        "entries": entries_out,
    }
    OUT_JSON.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_JSON} ({len(entries_out)} items)")
    print("By method:", dict(by_method))
    print("By item_type:")
    for k, v in counts.most_common():
        print(f"  {k:20s}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
