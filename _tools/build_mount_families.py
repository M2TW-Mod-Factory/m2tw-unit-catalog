#!/usr/bin/env python3
"""Group same-body mount meshes that only differ by animation set/skeleton name.

Mirrors the SK-01 humanoid unification: all horse skeletons (fs_horse,
fs_fast_horse, fs_heavy_horse, fs_horse_marka, fs_heavy_horse_marka_brawler,
fs_heavy_horse_marka_charger) unify under `SK-MNT` with anim_sets recorded as
metadata. Zero textures or mesh blobs are deleted.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOUNT_JSON = ROOT / "static" / "data" / "rigs" / "mount.json"
OUT_JSON = ROOT / "static" / "data" / "mount_families.json"


def normalize_mount_base(mp: str) -> str:
    fname = mp.replace("\\", "/").lower().split("/")[-1]
    base = re.sub(r"_(lod\d+|brawler|charger|skirmish|heavy|light|fast)", "", fname)
    return base


def unified_rig_for(skels: list[str]) -> str:
    s = " ".join(x.lower() for x in skels)
    if "horse" in s:
        return "SK-MNT"
    if "elephant" in s:
        return "SK-ELE"
    if "camel" in s:
        return "SK-CML"
    if "chariot" in s:
        return "SK-CHR"
    return "SK-NON"


# Verified manual geometry-audited merge groups (same body/base submeshes across mods).
MANUAL_MOUNT_GROUPS: dict[str, str] = {
    # G1: byzantium_royal_horse = ere_mount_full_kat (body 2181 vs 2184)
    "c6b4dc4c792bd0cf0739392240bbddf64290912ed3fa115b2ed5dbf6d3a93447": "ere_mount_full_kat.mesh",
    "f0ebee2150b99fe39b2c5bf312bbe904ab92759a15e753968e5ad277a499e45a": "ere_mount_full_kat.mesh",
    # G2: mengma = mon_xiongjia (body 1048 exact)
    "c0e34face1ba6d63bbea7a76db7a8fd113e8a11fab8654adca3f6ee9f3da81ad": "mengma_horse.mesh",
    "5c385786f31bd4c061b24422ab9895857f61bebbda2a8332a8b3cbbcc03d513c": "mengma_horse.mesh",
    # G3+G4: european_armoured = gothic_armoured = gothic2 = gothic3 (body 1466, sella 328, att 40/104/74 exact)
    "11bf1e62766a2743087a6724ad3f5543ac2227f8af5edb6de657c464bec14996": "european_gothic_armoured_horse.mesh",
    "1c67a8c81d76856044b301855d5a2cbc7946c769dc0d4fa7a654f2935acdb00d": "european_gothic_armoured_horse.mesh",
    "ed312e20e58a24a9f257943ee491428f6225613cb52792e997795c587cc75536": "european_gothic_armoured_horse.mesh",
    "c352e207fff5d5d02b1d460ad0e6db1ec9fe657767a6f72cd0e50995f653fdc6": "european_gothic_armoured_horse.mesh",
    # G5: comtur_mailed_horse = hospital_knights_horse (primaryactive0 260 exact)
    "85fb3d276c358c583b5f2a9cca3ca78a029e9bfb63eea9073ef2a2477c9e89b6": "order_hospital_comtur_horse.mesh",
    "6b7c077e8fe010ff5bc5f4f0de6628186fe52dbd4bcf0012460e97d0fbaf9a59": "order_hospital_comtur_horse.mesh",
    # G6: nazgul horses (body 1355, arms 434, plates 620 exact)
    "72ca7632756492aa87a8fa53dc57a032dae1eced572e878ebaab87f7df267981": "nazgul_elven_horse.mesh",
    "95ffbf3b3b23432ca82d7d7d8cd8a3ed44e622b99409b63fd4e68edc3e6c6b32": "nazgul_elven_horse.mesh",
    "8d26f01da045917804e7b23a03a0238a4baeb9660b883eca07b7a759c8d3fb23": "nazgul_elven_horse.mesh",
}


def main() -> int:
    mounts = json.loads(MOUNT_JSON.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict]] = defaultdict(list)
    for m in mounts:
        msha = m.get("msha") or ""
        base = MANUAL_MOUNT_GROUPS.get(msha) or normalize_mount_base(m.get("mp") or m.get("key") or "")
        grouped[base].append(m)

    families: list[dict] = []
    for idx, (base, items) in enumerate(sorted(grouped.items()), 1):
        anim_sets = sorted({s for m in items for s in (m.get("skels") or [])})
        rig = unified_rig_for(anim_sets)
        variants = [
            {
                "msha": m["msha"],
                "key": m.get("key") or "",
                "source_mod": (m.get("skins") or [{}])[0].get("mod") or "",
                "skels": m.get("skels") or [],
                "skin_count": len(m.get("skins") or []),
            }
            for m in items
        ]
        families.append({
            "family_id": f"MNT-{idx:03d}",
            "base_mesh_name": base,
            "unified_rig": rig,
            "anim_sets": anim_sets,
            "variant_count": len(variants),
            "total_skins": sum(v["skin_count"] for v in variants),
            "variants": variants,
        })

    doc = {
        "schema_version": 1,
        "family_count": len(families),
        "mesh_total": len(mounts),
        "collapsed_diff": len(mounts) - len(families),
        "families": families,
    }
    OUT_JSON.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    multi = sum(1 for f in families if f["variant_count"] > 1)
    print(f"Wrote {OUT_JSON}: {len(families)} families (collapsed {doc['collapsed_diff']} dupes from {len(mounts)}; {multi} multi-variant groups)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
