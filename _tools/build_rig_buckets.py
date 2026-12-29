"""Consolidate legacy `01_*`..`14_*` category JSONs into rig-family buckets (`static/data/rigs/*.json`).

Preserves all curated metadata (`curated`, `era`, `culture_region`, `armour_level`,
`sheet_note`, `source_cat`) and adds an explicit `entity_type` (`female` | `male` | `nonhuman`)
so the frontend can browse purely via the 4 primary dropdown filters without legacy bucket IDs.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DATA_DIR = ROOT / "static" / "data"
RIG_DIR = DATA_DIR / "rigs"
RIG_DIR.mkdir(parents=True, exist_ok=True)

RIG_MAP = {
    "humanoid": [
        "14_curated_classified",
        "01_female",
        "04_fantasy_humanoid",
        "05_northern_western_europe",
        "06_southern_mediterranean",
        "07_eastern_slavic",
        "08_middle_eastern_islamic",
        "09_east_asian",
        "10_mesoamerican",
        "11_other_shared",
    ],
    "mount": ["02_mounts"],
    "fantasy_nonhuman": ["03_fantasy_nonhuman"],
    "siege": ["12_siege_engines"],
    "weapons": ["13_weapons_shields"],
}


def _infer_entity_type(entry: dict, src_cat: str) -> str:
    labels = entry.get("labels") or []
    orig_cat = str(entry.get("source_cat") or src_cat)
    if orig_cat == "01_female" or src_cat == "01_female" or "female" in labels:
        return "female"
    if orig_cat in ("02_mounts", "03_fantasy_nonhuman") or src_cat in ("02_mounts", "03_fantasy_nonhuman"):
        return "nonhuman"
    return "male"


def main() -> None:
    manifest: list[dict] = []
    for rig_id, cats in RIG_MAP.items():
        merged: dict[tuple[str, str], dict] = {}
        for cid in cats:
            p = DATA_DIR / f"{cid}.json"
            if not p.is_file():
                continue
            items = json.loads(p.read_text(encoding="utf-8"))
            for it in items:
                sig = (str(it.get("msha") or ""), str(it.get("key") or ""))
                entry = dict(it)
                if "source_cat" not in entry:
                    entry["source_cat"] = cid
                entry["entity_type"] = _infer_entity_type(entry, cid)
                if sig not in merged:
                    merged[sig] = entry
                else:
                    # Prefer curated metadata if duplicate appears across 14_ and legacy bucket
                    prev = merged[sig]
                    if entry.get("curated") and not prev.get("curated"):
                        merged[sig] = entry
        out_list = list(merged.values())
        out_path = RIG_DIR / f"{rig_id}.json"
        out_txt = json.dumps(out_list, ensure_ascii=False, separators=(",", ":"))
        out_path.write_text(out_txt, encoding="utf-8")
        skins_cnt = sum(len(x.get("skins") or []) for x in out_list)
        curated_cnt = sum(1 for x in out_list if x.get("curated"))
        size_kb = max(1, round(len(out_txt.encode("utf-8")) / 1024))
        manifest.append(
            {
                "id": rig_id,
                "meshes": len(out_list),
                "skins": skins_cnt,
                "curated": curated_cnt,
                "size_kb": size_kb,
            }
        )
        print(f"rig/{rig_id:18s}: {len(out_list):5d} meshes | {skins_cnt:6d} skins | {curated_cnt:4d} curated | {size_kb:6d} KB")

    (RIG_DIR / "rigs_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print("Wrote static/data/rigs/rigs_manifest.json")


if __name__ == "__main__":
    main()
