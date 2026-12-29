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


def main() -> int:
    mounts = json.loads(MOUNT_JSON.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict]] = defaultdict(list)
    for m in mounts:
        base = normalize_mount_base(m.get("mp") or m.get("key") or "")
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
