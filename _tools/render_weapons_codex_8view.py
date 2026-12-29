#!/usr/bin/env python3
"""Batch renderer for 8-angle neutral translucent mannequin weapon previews.

Reads `static/data/rigs/weapons.json`, maps each entry to one of the 8 canonical
M2TW pose archetypes (`default_weapon_pose_archetypes`), and renders 4x2
labeled 8-angle contact sheets (0/45/90/135/180/225/270/315 deg) for the 3
standard poses ONLY: `idle`, `ready`, `hit` (no derivative variants).

Uses:
  - Universal clean SK-01 translucent gray mannequin (spear_militia / feudal_knights,
    #9aa0a6, opacity 0.45)
  - Bare unbarded medium_horse_lod0.mesh mannequin + exact vanilla rider_offset
    (0.0, 0.38, 0.70) from descr_mount.txt when mounted
  - Opaque full-color target weapon/shield/accessory submesh(es)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw

TOOLS_DIR = Path(__file__).resolve().parent
CATALOG_ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))
import render_weapon_mannequin_prototype as proto  # noqa: E402

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import extract_mesh_geometry_bytes  # noqa: E402

WEAPONS_JSON = CATALOG_ROOT / "static" / "data" / "rigs" / "weapons.json"
OUT_DIR = CATALOG_ROOT / "static" / "images" / "weapons_8view"
OUT_INDEX = CATALOG_ROOT / "static" / "data" / "weapons_8view_index.json"

ANGLES = [
    ("F 0°", 0.0),
    ("FR 45°", 45.0),
    ("R 90°", 90.0),
    ("BR 135°", 135.0),
    ("B 180°", 180.0),
    ("BL 225°", 225.0),
    ("L 270°", 270.0),
    ("FL 315°", 315.0),
]

POSE_ARCHETYPES: dict[str, dict] = {
    "foot_1h": {
        "mounted": False,
        "skel": "data/animations/_skeletons/mtw2_mace.cas",
        "anims": {
            "idle": "data/animations/mtw2_mace/mtw2_mace_stand_a_idle.cas",
            "ready": "data/animations/mtw2_mace/mtw2_mace_ready_15_cw.cas",
            "hit": "data/animations/mtw2_mace/mtw2_mace_charge_attack.cas",
        },
    },
    "foot_1h_shield": {
        "mounted": False,
        "skel": "data/animations/_skeletons/mtw2_spear.cas",
        "anims": {
            "idle": "data/animations/mtw2_spear/mtw2_spear_stand_a_idle.cas",
            "ready": "data/animations/mtw2_spear/mtw2_spear_ready_idle.cas",
            "hit": "data/animations/mtw2_spear/mtw2_spear_attack_centre_low_success.cas",
        },
    },
    "foot_2h": {
        "mounted": False,
        "skel": "data/animations/_skeletons/mtw2_2hswordsman.cas",
        "anims": {
            "idle": "data/animations/mtw2_2hswordsman/mtw2_2hswordsman_stand_a_idle.cas",
            "ready": "data/animations/mtw2_2hswordsman/mtw2_2hswordsman_ready.cas",
            "hit": "data/animations/mtw2_2hswordsman/mtw2_2hswordsman_charge_attack.cas",
        },
    },
    "foot_ranged": {
        "mounted": False,
        "skel": "data/animations/_skeletons/mtw2_bowman.cas",
        "anims": {
            "idle": "data/animations/mtw2_bowman/mtw2_bowman_stand_a_idle.cas",
            "ready": "data/animations/mtw2_bowman/mtw2_bowman_attack_missile_ready.cas",
            "hit": "data/animations/mtw2_bowman/mtw2_bowman_attack_missile_release.cas",
        },
    },
    "mounted_lance": {
        "mounted": True,
        "skel": "data/animations/_skeletons/mtw2_hr_lance.cas",
        "anims": {
            "idle": "data/animations/hr_lance/hr_lance_horse_req/hr_lance_fs_horse_stand_a_idle.cas",
            "ready": "data/animations/hr_lance/hr_lance_ready.cas",
            "hit": "data/animations/hr_lance/hr_lance_attack_stab_centre_success.cas",
        },
    },
    "mounted_ranged": {
        "mounted": True,
        "skel": "data/animations/_skeletons/mtw2_hr_bow.cas",
        "anims": {
            "idle": "data/animations/hr_bow/hr_bow_horse_req/hr_bow_fs_horse_stand_a_idle.cas",
            "ready": "data/animations/hr_bow/hr_bow_attack_missile_ready.cas",
            "hit": "data/animations/hr_bow/hr_bow_attack_missile_release.cas",
        },
    },
    "mounted_1h": {
        "mounted": True,
        "skel": "data/animations/_skeletons/mtw2_hr_sword.cas",
        "anims": {
            "idle": "data/animations/hr_sword/hr_sword_horse_req/hr_sword_fs_horse_stand_a_idle.cas",
            "ready": "data/animations/hr_sword/hr_sword_ready.cas",
            "hit": "data/animations/hr_sword/hr_sword_attack_hi_c_slash_right_success.cas",
        },
    },
    "mounted_1h_shield": {
        "mounted": True,
        "skel": "data/animations/_skeletons/mtw2_hr_sword.cas",
        "anims": {
            "idle": "data/animations/hr_sword/hr_sword_horse_req/hr_sword_fs_horse_stand_a_idle.cas",
            "ready": "data/animations/hr_sword/hr_sword_ready.cas",
            "hit": "data/animations/hr_sword/hr_sword_attack_hi_c_slash_right_success.cas",
        },
    },
}

HORSE_MESH_PATH = "data/unit_models/mounts/medium_horse/medium_horse_lod0.mesh"
MANNEQUIN_UNIT_FOOT = ("vanilla@m2tw", "spear_militia")
MANNEQUIN_UNIT_MOUNTED = ("vanilla@m2tw", "feudal_knights")
MOUNTED_KEYWORDS = ("stirrup", "buegel", "madeng", "lance", "saddle", "reins", "bridle")
RANGED_KEYWORDS = ("bow", "crossbow", "xbow", "arbalest", "musket", "arquebus", "gun", "pistol", "quiver", "bolt", "arrow", "ramrod", "sling")
TWO_HAND_KEYWORDS = ("2h", "halberd", "pike", "glaive", "bill", "zweihander", "bardiche", "fauchard", "pole", "banner", "flag", "spear")


def select_archetype(entry: dict, unit_skels: list[str]) -> str:
    key_l = (entry.get("key") or "").lower()
    kit_group = entry.get("kit_group") or ""
    sub_l = ((entry.get("skins") or [{}])[0].get("sub") or "").lower()
    sk_str = " ".join(s.lower() for s in unit_skels)
    is_mounted = (
        any(k in key_l or k in sub_l for k in MOUNTED_KEYWORDS)
        or "hr_" in sk_str
        or "horse" in sk_str
    )
    has_shield = "shield" in kit_group or "shield" in key_l or "shield" in sub_l
    is_ranged = any(k in key_l or k in sub_l for k in RANGED_KEYWORDS) or kit_group in ("quiver_ammo", "firearm_ramrod")
    is_2h = any(k in key_l for k in TWO_HAND_KEYWORDS)

    if is_mounted:
        if "lance" in key_l or "hr_lance" in sk_str:
            return "mounted_lance"
        if is_ranged or "hr_bow" in sk_str or "hr_crossbow" in sk_str or "hr_pistol" in sk_str:
            return "mounted_ranged"
        if has_shield:
            return "mounted_1h_shield"
        return "mounted_1h"

    if is_ranged:
        return "foot_ranged"
    if has_shield:
        return "foot_1h_shield"
    if is_2h and kit_group == "primary_active":
        return "foot_2h"
    return "foot_1h"


def parse_target_group(entry: dict) -> tuple[str | None, str]:
    skin = (entry.get("skins") or [{}])[0]
    sub = (skin.get("sub") or "").strip()
    if ":" in sub:
        grp = sub.split(":", 1)[0].strip().lower()
        return grp, (entry.get("kit_group") or "").lower()
    return None, (entry.get("kit_group") or "").lower()


def match_weapon_groups(geom_groups: dict, target_grp: str | None, kit_group: str) -> list[str]:
    names = list(geom_groups.keys())
    if target_grp:
        exact = [n for n in names if n.lower() == target_grp]
        if exact:
            return exact
        pref = [n for n in names if n.lower().startswith(target_grp.rstrip("0123456789"))]
        if pref:
            return pref
    prefix_map = {
        "primary_active": ("primaryactive",),
        "primary_inactive": ("primaryinactive",),
        "secondary_active": ("secondaryactive",),
        "secondary_inactive": ("secondaryinactive",),
        "shield_active": ("shieldactive", "shield"),
        "shield_passive": ("shieldpassive", "shield"),
        "shield_strap": ("shieldstrap", "shield_belt", "courroie", "sangle", "lacci"),
        "shield_base": ("shield", "buckler", "pavise", "kite"),
        "quiver_ammo": ("quiver", "bolts", "arrows", "equipment"),
        "scabbard_holster": ("scabbard", "sheath", "fodero", "holster", "nozhn", "daoqiao", "bow_case"),
        "firearm_ramrod": ("ramrod",),
        "cannon_artillery": ("cannon", "ballista"),
        "banner_pole": ("banner", "pole", "flag"),
        "equipment": ("equipment", "flask", "sumka", "bag"),
    }
    prefixes = prefix_map.get(kit_group, ("primaryactive", "secondaryactive", "shield"))
    return [n for n in names if n.lower().startswith(prefixes)]


def render_sheet(
    pos: list[float],
    uv: list[float],
    nrm: list[float],
    idx: list[int],
    tslot: list[int],
    im0: Image.Image,
    im1: Image.Image | None,
    out_path: Path,
    pitch: float = 8.0,
    tile: int = 180,
) -> None:
    sheet = Image.new("RGBA", (tile * 4, tile * 2), (24, 28, 36, 255))
    draw = ImageDraw.Draw(sheet)
    tmp = out_path.parent / f"_tmp_{out_path.stem}.webp"
    try:
        for k, (label, yaw) in enumerate(ANGLES):
            proto.render_scene(pos, uv, nrm, idx, tslot, im0, im1, tmp, yaw_deg=yaw, pitch_deg=pitch, size=288, out_size=tile)
            im = Image.open(tmp).convert("RGBA")
            cx = (k % 4) * tile
            cy = (k // 4) * tile
            sheet.paste(im, (cx, cy))
            draw.rectangle([cx + 3, cy + 3, cx + 56, cy + 19], fill=(0, 0, 0, 160))
            draw.text((cx + 7, cy + 6), label, fill=(240, 244, 248, 255))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out_path, format="WEBP", quality=80)
    finally:
        tmp.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="Max entries to render (0 = all)")
    parser.add_argument("--poses", type=str, default="idle,ready,hit", help="Comma-separated poses from idle,ready,hit")
    parser.add_argument("--resume", action="store_true", help="Skip already rendered webp files")
    args = parser.parse_args()

    selected_poses = [p.strip() for p in args.poses.split(",") if p.strip() in ("idle", "ready", "hit")]
    if not selected_poses:
        raise ValueError("No valid poses selected; use idle,ready,hit")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    weapons = json.loads(WEAPONS_JSON.read_text(encoding="utf-8"))
    vr = proto.VaultReader(proto.DB_PATH)

    # Cache skeletons & animations (take middle frame for `hit`, first frame for `idle`/`ready`)
    pose_cache: dict[tuple[str, str], tuple[list[dict], list[float], bool]] = {}
    for aid, cfg in POSE_ARCHETYPES.items():
        for pname in selected_poses:
            apath = cfg["anims"][pname]
            bones, quats = vr.load_pose("vanilla@m2tw", cfg["skel"], apath)
            if pname == "hit":
                # Load mid-swing frame for expressive attack silhouette
                from m2tw_mesh.cas_anim import parse_pack_anim_bytes  # noqa: E402
                anim = parse_pack_anim_bytes(vr.read_blob(vr.get_file_sha("vanilla@m2tw", apath)))
                if anim.get("valid") and anim.get("nframes", 0) > 1:
                    nb = anim["nbones"]
                    fidx = anim["nframes"] // 2
                    quats = anim["quats"][fidx * nb * 4 : (fidx + 1) * nb * 4]
            pose_cache[(aid, pname)] = (bones, quats, cfg["mounted"])

    h_sha = vr.get_file_sha("vanilla@m2tw", HORSE_MESH_PATH)
    horse_geom = extract_mesh_geometry_bytes(vr.read_blob(h_sha))
    horse_pos = list(horse_geom["positions"])
    horse_nrm = list(horse_geom["normals"])

    # Standard neutral translucent mannequins (loaded & posed once)
    mann_foot_geom, _, _ = vr.load_unit(*MANNEQUIN_UNIT_FOOT)
    mann_mnt_geom, _, _ = vr.load_unit(*MANNEQUIN_UNIT_MOUNTED)
    mann_posed_cache: dict[tuple[str, str], tuple[dict, list[float], list[float]]] = {}
    for key, (bones, quats, is_mounted) in pose_cache.items():
        mgeom = mann_mnt_geom if is_mounted else mann_foot_geom
        mpos, mnrm = proto.skin_positions(
            mgeom["positions"], mgeom["normals"], mgeom["bone_indices"], mgeom["bone_weights"],
            bones, quats,
            offset=proto.VANILLA_HORSE_RIDER_OFFSET if is_mounted else (0.0, 0.0, 0.0),
        )
        mann_posed_cache[key] = (mgeom, mpos, mnrm)

    unit_cache: dict[tuple[str, str], tuple[dict, Image.Image, Image.Image | None, list[str]]] = {}

    entries_out: list[dict] = []
    rendered = 0
    skipped = 0
    errors = 0
    t0 = time.time()

    targets = weapons[: args.limit] if args.limit > 0 else weapons
    for i, entry in enumerate(targets, 1):
        m8 = entry["m8"]
        skins = entry.get("skins") or []
        if not skins:
            skipped += 1
            continue
        mod_id = skins[0]["mod"]
        unit_key = entry.get("mp") or ""

        cache_key = (mod_id, unit_key)
        try:
            if cache_key not in unit_cache:
                if len(unit_cache) > 64:
                    unit_cache.clear()
                row = vr.cur.execute(
                    "SELECT c.doc_json FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256 "
                    "WHERE m.mod_id=? AND m.kind='modeldb' AND m.record_key=?",
                    (mod_id, unit_key),
                ).fetchone()
                if not row:
                    raise FileNotFoundError(f"Unit not found: {mod_id}/{unit_key}")
                doc = json.loads(row[0])
                geom, im0, im1 = vr.load_unit(mod_id, unit_key)
                unit_cache[cache_key] = (geom, im0, im1, doc.get("skeletons") or [])
            geom, im0, im1, unit_skels = unit_cache[cache_key]

            target_grp, kit_group = parse_target_group(entry)
            matched = match_weapon_groups(geom["groups"], target_grp, kit_group)
            if not matched:
                skipped += 1
                continue

            sub_str = ((entry.get("skins") or [{}])[0].get("sub") or "").strip()
            variant_name = sub_str.split(":", 1)[1].strip().lower() if ":" in sub_str else (entry.get("key") or "").strip().lower()
            variant_names = {variant_name} if variant_name else None

            def _pick_variant_tris(items: list[dict], vset: set[str] | None) -> int:
                if not items:
                    return 0
                if vset:
                    for it in items:
                        if (it.get("name") or "").strip().lower() in vset:
                            return len(it["indices"]) // 3
                return len(items[0]["indices"]) // 3

            aid = select_archetype(entry, unit_skels)
            is_mounted = POSE_ARCHETYPES[aid]["mounted"]
            matched_lower = {m.lower() for m in matched}
            w_tris = sum(_pick_variant_tris(geom["groups"][g], variant_names) for g in matched if geom["groups"][g])

            pose_map: dict[str, str] = {}
            for pname in selected_poses:
                out_path = OUT_DIR / f"{m8}_{pname}_8view.webp"
                if args.resume and out_path.exists():
                    pose_map[pname] = f"/images/weapons_8view/{out_path.name}"
                    skipped += 1
                    continue

                bones, quats, _ = pose_cache[(aid, pname)]
                ppos, pnrm = proto.skin_positions(
                    geom["positions"],
                    geom["normals"],
                    geom["bone_indices"],
                    geom["bone_weights"],
                    bones,
                    quats,
                    offset=proto.VANILLA_HORSE_RIDER_OFFSET if is_mounted else (0.0, 0.0, 0.0),
                )

                pos: list[float] = []
                uv: list[float] = []
                nrm: list[float] = []
                idx: list[int] = []
                tslot: list[int] = []

                mgeom, mpos, mnrm = mann_posed_cache[(aid, pname)]
                proto.append_geom(
                    pos, uv, nrm, idx, tslot, mgeom, mpos, mnrm,
                    lambda g: g.startswith(proto.BODY_PREFIXES),
                    force_mannequin=True,
                )
                proto.append_geom(
                    pos, uv, nrm, idx, tslot, geom, ppos, pnrm,
                    lambda g, ms=matched_lower: g in ms,
                    force_mannequin=False,
                    has_tex1=im1 is not None,
                    variant_names=variant_names,
                )
                if is_mounted:
                    proto.append_geom(
                        pos, uv, nrm, idx, tslot, horse_geom, horse_pos, horse_nrm,
                        lambda g: True,
                        force_mannequin=True,
                    )

                render_sheet(pos, uv, nrm, idx, tslot, im0, im1, out_path, pitch=8.0 if is_mounted else 6.0)
                pose_map[pname] = f"/images/weapons_8view/{out_path.name}"
                rendered += 1

            entries_out.append({
                "m8": m8,
                "key": entry["key"],
                "kit_group": entry.get("kit_group") or "other_weapon",
                "source_mod": mod_id,
                "source_unit": unit_key,
                "archetype_id": aid,
                "mounted": is_mounted,
                "mannequin_rig": "SK-01+SK-MNT" if is_mounted else "SK-01",
                "empty_primary": kit_group not in ("primary_active",),
                "poses": pose_map,
                "matched_groups": matched,
                "weapon_triangles": w_tris,
            })
        except Exception as exc:  # surface explicitly, never swallow silently
            errors += 1
            print(f"[ERR {i}/{len(targets)}] {m8} ({mod_id}/{unit_key}): {exc}", file=sys.stderr)

        if i % 50 == 0 or i == len(targets):
            elapsed = time.time() - t0
            print(f"[{i}/{len(targets)}] rendered={rendered} skipped={skipped} err={errors} elapsed={elapsed:.1f}s")

    index_doc = {
        "schema_version": 2,
        "turntable_angles_deg": [0, 45, 90, 135, 180, 225, 270, 315],
        "standard_poses": selected_poses,
        "mannequin_tint_hex": "#9aa0a6",
        "mannequin_opacity": 0.45,
        "mounted_mannequin_mesh": HORSE_MESH_PATH,
        "mounted_rider_offset": list(proto.VANILLA_HORSE_RIDER_OFFSET),
        "rendered_count": rendered,
        "skipped_count": skipped,
        "error_count": errors,
        "entries": entries_out,
    }
    OUT_INDEX.write_text(json.dumps(index_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_INDEX} (entries={len(entries_out)}, rendered={rendered}, skipped={skipped}, err={errors})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
