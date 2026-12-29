#!/usr/bin/env python3
"""Render the missing alternate mode (`foot` or `mounted`) for dual-mode weapons.

For every weapon entry where `has_mode_toggle` is True in `weapon_item_types.json`:
  - If the existing 8-view render is `foot`, render `mounted` (`{m8}_mounted_{pose}_8view.webp`).
  - If the existing 8-view render is `mounted`, render `foot` (`{m8}_foot_{pose}_8view.webp`).

Also supports `--families-rep-only` to render ONLY the representative variant of
each family first for fast turnaround.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from PIL import Image

TOOLS_DIR = Path(__file__).resolve().parent
CATALOG_ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))
import render_weapon_mannequin_prototype as proto  # noqa: E402
import render_weapons_codex_8view as r8  # noqa: E402

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.cas_anim import parse_pack_anim_bytes  # noqa: E402
from m2tw_mesh.mesh import extract_mesh_geometry_bytes  # noqa: E402

WEAPONS_JSON = CATALOG_ROOT / "static" / "data" / "rigs" / "weapons.json"
ITEM_TYPES_JSON = CATALOG_ROOT / "static" / "data" / "weapon_item_types.json"
FAMILIES_JSON = CATALOG_ROOT / "static" / "data" / "weapon_families.json"
INDEX_JSON = CATALOG_ROOT / "static" / "data" / "weapons_8view_index.json"
OUT_DIR = CATALOG_ROOT / "static" / "images" / "weapons_8view"
OUT_DUAL_INDEX = CATALOG_ROOT / "static" / "data" / "weapons_dual_mode_index.json"


def pick_alt_archetype(item_type: str, target_mode: str) -> str:
    if target_mode == "mounted":
        if item_type in ("bow", "crossbow", "firearm"):
            return "mounted_ranged"
        if item_type == "shield":
            return "mounted_1h_shield"
        return "mounted_1h"
    if item_type in ("bow", "crossbow", "firearm"):
        return "foot_ranged"
    if item_type == "shield":
        return "foot_1h_shield"
    return "foot_1h"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--families-rep-only", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    weapons = {w["m8"]: w for w in json.loads(WEAPONS_JSON.read_text(encoding="utf-8"))}
    it_map = {e["m8"]: e for e in json.loads(ITEM_TYPES_JSON.read_text(encoding="utf-8"))["entries"]}
    idx_map = {e["m8"]: e for e in json.loads(INDEX_JSON.read_text(encoding="utf-8"))["entries"]}
    fam_doc = json.loads(FAMILIES_JSON.read_text(encoding="utf-8"))

    if args.families_rep_only:
        target_m8s = [f["variants"][0]["m8"] for f in fam_doc["families"] if f["has_mode_toggle"]]
    else:
        target_m8s = [m8 for m8, it in it_map.items() if it.get("has_mode_toggle")]
    if args.limit > 0:
        target_m8s = target_m8s[: args.limit]

    vr = proto.VaultReader(proto.DB_PATH)
    poses = ("idle", "ready", "hit")
    pose_cache: dict[tuple[str, str], tuple[list[dict], list[float], bool]] = {}
    for aid, cfg in r8.POSE_ARCHETYPES.items():
        for pname in poses:
            apath = cfg["anims"][pname]
            bones, quats = vr.load_pose("vanilla@m2tw", cfg["skel"], apath)
            if pname == "hit":
                anim = parse_pack_anim_bytes(vr.read_blob(vr.get_file_sha("vanilla@m2tw", apath)))
                if anim.get("valid") and anim.get("nframes", 0) > 1:
                    nb = anim["nbones"]
                    fidx = anim["nframes"] // 2
                    quats = anim["quats"][fidx * nb * 4 : (fidx + 1) * nb * 4]
            pose_cache[(aid, pname)] = (bones, quats, cfg["mounted"])

    h_sha = vr.get_file_sha("vanilla@m2tw", r8.HORSE_MESH_PATH)
    horse_geom = extract_mesh_geometry_bytes(vr.read_blob(h_sha))
    horse_pos = list(horse_geom["positions"])
    horse_nrm = list(horse_geom["normals"])

    mann_foot_geom, _, _ = vr.load_unit(*r8.MANNEQUIN_UNIT_FOOT)
    mann_mnt_geom, _, _ = vr.load_unit(*r8.MANNEQUIN_UNIT_MOUNTED)
    mann_posed_cache: dict[tuple[str, str], tuple[dict, list[float], list[float]]] = {}
    for key, (bones, quats, is_mounted) in pose_cache.items():
        mgeom = mann_mnt_geom if is_mounted else mann_foot_geom
        mpos, mnrm = proto.skin_positions(
            mgeom["positions"], mgeom["normals"], mgeom["bone_indices"], mgeom["bone_weights"],
            bones, quats,
            offset=proto.VANILLA_HORSE_RIDER_OFFSET if is_mounted else (0.0, 0.0, 0.0),
        )
        mann_posed_cache[key] = (mgeom, mpos, mnrm)

    unit_cache: dict[tuple[str, str], tuple[dict, Image.Image, Image.Image | None]] = {}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rendered = 0
    skipped = 0
    errors = 0
    alt_map: dict[str, dict] = {}
    t0 = time.time()

    for i, m8 in enumerate(target_m8s, 1):
        entry = weapons.get(m8)
        it = it_map.get(m8)
        base_idx = idx_map.get(m8)
        if not entry or not it or not base_idx:
            skipped += 1
            continue

        orig_mode = "mounted" if base_idx.get("mounted") else "foot"
        alt_mode = "foot" if orig_mode == "mounted" else "mounted"
        aid = pick_alt_archetype(it["item_type"], alt_mode)
        is_mounted = alt_mode == "mounted"

        mod_id = base_idx["source_mod"]
        unit_key = base_idx["source_unit"]
        sub_str = ((entry.get("skins") or [{}])[0].get("sub") or "").strip()
        variant_name = sub_str.split(":", 1)[1].strip().lower() if ":" in sub_str else (entry.get("key") or "").strip().lower()
        variant_names = {variant_name} if variant_name else None
        matched_lower = {m.lower() for m in (base_idx.get("matched_groups") or [])}

        pose_map: dict[str, str] = {}
        try:
            ck = (mod_id, unit_key)
            if ck not in unit_cache:
                if len(unit_cache) > 64:
                    unit_cache.clear()
                unit_cache[ck] = vr.load_unit(mod_id, unit_key)
            geom, im0, im1 = unit_cache[ck]

            for pname in poses:
                out_path = OUT_DIR / f"{m8}_{alt_mode}_{pname}_8view.webp"
                if args.resume and out_path.exists():
                    pose_map[pname] = f"/images/weapons_8view/{out_path.name}"
                    skipped += 1
                    continue
                bones, quats, _ = pose_cache[(aid, pname)]
                ppos, pnrm = proto.skin_positions(
                    geom["positions"], geom["normals"], geom["bone_indices"], geom["bone_weights"],
                    bones, quats,
                    offset=proto.VANILLA_HORSE_RIDER_OFFSET if is_mounted else (0.0, 0.0, 0.0),
                )
                pos, uv, nrm, idx, tslot = [], [], [], [], []
                mgeom, mpos, mnrm = mann_posed_cache[(aid, pname)]
                proto.append_geom(pos, uv, nrm, idx, tslot, mgeom, mpos, mnrm, lambda g: g.startswith(proto.BODY_PREFIXES), force_mannequin=True)
                proto.append_geom(pos, uv, nrm, idx, tslot, geom, ppos, pnrm, lambda g, ms=matched_lower: g in ms, force_mannequin=False, has_tex1=im1 is not None, variant_names=variant_names)
                if is_mounted:
                    proto.append_geom(pos, uv, nrm, idx, tslot, horse_geom, horse_pos, horse_nrm, lambda g: True, force_mannequin=True)
                r8.render_sheet(pos, uv, nrm, idx, tslot, im0, im1, out_path, pitch=8.0 if is_mounted else 6.0)
                pose_map[pname] = f"/images/weapons_8view/{out_path.name}"
                rendered += 1

            alt_map[m8] = {"alt_mode": alt_mode, "archetype_id": aid, "poses": pose_map}
        except Exception as exc:
            errors += 1
            print(f"[ERR {i}/{len(target_m8s)}] {m8} ({mod_id}/{unit_key}): {exc}", file=sys.stderr)

        if i % 50 == 0 or i == len(target_m8s):
            print(f"[{i}/{len(target_m8s)}] rendered={rendered} skipped={skipped} err={errors} elapsed={time.time()-t0:.1f}s")

    OUT_DUAL_INDEX.write_text(json.dumps({"schema_version": 1, "entries": alt_map}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_DUAL_INDEX} (entries={len(alt_map)}, rendered={rendered}, skipped={skipped}, err={errors})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
