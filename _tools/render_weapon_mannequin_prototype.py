#!/usr/bin/env python3
"""Prototype renderer for neutral translucent gray mannequin idle previews in the Weapons Codex.

Follows `default_weapon_preview_spec` in
`M2EX-Mod-Factory/schema/engines/m2ex/weapon_kit_rules.cue`:
  - Base humanoid mannequin: SK-01 (#9aa0a6, opacity 0.45)
  - Mounted mannequin: SK-MNT horse (#9aa0a6, opacity 0.45)
  - Secondary/accessory views keep the primary hand empty.
"""

from __future__ import annotations

import io
import json
import sqlite3
import struct
import subprocess
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.cas_anim import parse_pack_anim_bytes, parse_skeleton_hierarchy_bytes
from m2tw_mesh.mesh import extract_mesh_geometry_bytes

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
RENDER_BIN = "/home/kiwi/M2TW_Dev/unit_model_catalog/_tools/tpose_render_alpha"
OUT_DIR = Path("/home/kiwi/M2TW_Dev/unit_model_catalog/static/images/_weapon_proto")

MANNEQUIN_RGB = (154.0, 160.0, 166.0)  # #9aa0a6
MANNEQUIN_ALPHA = 0.45
# Exact engine rider_offset from vanilla@m2tw/data/descr_mount.txt (all horses: barded/heavy/armoured/mailed/pony).
VANILLA_HORSE_RIDER_OFFSET = (0.0, 0.38, 0.70)

BODY_PREFIXES = ("body", "head", "arms", "legs", "hands", "torso", "attachments", "neck", "hair", "beard")


def q_to_mat3(qx: float, qy: float, qz: float, qw: float) -> list[list[float]]:
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return [
        [1 - 2 * (yy + zz), 2 * (xy - wz), 2 * (xz + wy)],
        [2 * (xy + wz), 1 - 2 * (xx + zz), 2 * (yz - wx)],
        [2 * (xz - wy), 2 * (yz + wx), 1 - 2 * (xx + yy)],
    ]


def mat3_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat3_vec(m: list[list[float]], v: list[float]) -> list[float]:
    return [
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    ]


def skin_positions(
    pos: list[float],
    nrm: list[float],
    bone_idx: list[int],
    bone_wt: list[float],
    hier_bones: list[dict],
    frame_quats: list[float],
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[list[float], list[float]]:
    nb = len(hier_bones)
    world_rot: list[list[list[float]] | None] = [None] * nb
    world_pos: list[list[float] | None] = [None] * nb
    for b in range(nb):
        if (b + 1) * 4 <= len(frame_quats):
            qx, qy, qz, qw = frame_quats[b * 4 : b * 4 + 4]
            lrot = q_to_mat3(qx, qy, qz, qw)
        else:
            lrot = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
        lpos = hier_bones[b]["local_pos"]
        p = hier_bones[b]["parent"]
        if p < 0 or p >= b:
            world_rot[b] = lrot
            world_pos[b] = list(lpos)
        else:
            pr = world_rot[p]
            pp = world_pos[p]
            world_rot[b] = mat3_mul(pr, lrot)
            rp = mat3_vec(pr, lpos)
            world_pos[b] = [pp[0] + rp[0], pp[1] + rp[1], pp[2] + rp[2]]

    skin_m = []
    for b in range(nb):
        ib = hier_bones[b]["inv_bind"]
        ib_rot = [[ib[0], ib[1], ib[2]], [ib[4], ib[5], ib[6]], [ib[8], ib[9], ib[10]]]
        ib_t = [ib[3], ib[7], ib[11]]
        r = mat3_mul(world_rot[b], ib_rot)
        rt = mat3_vec(world_rot[b], ib_t)
        wp = world_pos[b]
        t = [wp[0] + rt[0] + offset[0], wp[1] + rt[1] + offset[1], wp[2] + rt[2] + offset[2]]
        skin_m.append((r, t))

    vcount = len(pos) // 3
    out_pos = [0.0] * len(pos)
    out_nrm = [0.0] * len(nrm)
    for v in range(vcount):
        vx, vy, vz = pos[v * 3], pos[v * 3 + 1], pos[v * 3 + 2]
        nx, ny, nz = nrm[v * 3], nrm[v * 3 + 1], nrm[v * 3 + 2]
        b0, b1 = bone_idx[v * 2], bone_idx[v * 2 + 1]
        w0, w1 = bone_wt[v * 2], bone_wt[v * 2 + 1]
        # M2TW .mesh quirks:
        # 1) Rigid attachment vertices often store (b0, b0, 0.0, 0.0) meaning weight 1.0 on b0.
        # 2) Rigid single-bone vertices often pack (b0=4, b1=real_bone, w0=1.0, w1=0.0).
        if w0 <= 1e-4 and w1 <= 1e-4 and 0 <= b0 < nb:
            pairs = ((b0, 1.0),)
        elif w1 <= 1e-4 and w0 >= 0.99 and 0 <= b1 < nb and b1 != b0:
            pairs = ((b1, w0),)
        else:
            pairs = ((b0, w0), (b1, w1))
        px = py = pz = 0.0
        onx = ony = onz = 0.0
        for b, w in pairs:
            if w <= 0.0 or b < 0 or b >= nb:
                continue
            r, t = skin_m[b]
            px += w * (r[0][0] * vx + r[0][1] * vy + r[0][2] * vz + t[0])
            py += w * (r[1][0] * vx + r[1][1] * vy + r[1][2] * vz + t[1])
            pz += w * (r[2][0] * vx + r[2][1] * vy + r[2][2] * vz + t[2])
            onx += w * (r[0][0] * nx + r[0][1] * ny + r[0][2] * nz)
            ony += w * (r[1][0] * nx + r[1][1] * ny + r[1][2] * nz)
            onz += w * (r[2][0] * nx + r[2][1] * ny + r[2][2] * nz)
        out_pos[v * 3], out_pos[v * 3 + 1], out_pos[v * 3 + 2] = px, py, pz
        out_nrm[v * 3], out_nrm[v * 3 + 1], out_nrm[v * 3 + 2] = onx, ony, onz
    return out_pos, out_nrm


class VaultReader:
    def __init__(self, db_path: str) -> None:
        self.conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        self.cur = self.conn.cursor()

    def read_blob(self, sha: str) -> bytes:
        row = self.cur.execute("SELECT vault FROM blobs WHERE sha256=?", (sha,)).fetchone()
        if not row:
            raise FileNotFoundError(f"Blob not found: {sha}")
        root = "/home/kiwi/M2TW_Dev/asset-vault/objects" if row[0] == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
        return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()

    def get_file_sha(self, mod_id: str, rel_path: str) -> str:
        p = rel_path.replace("\\", "/").lower()
        row = self.cur.execute(
            "SELECT sha256 FROM files WHERE mod_id=? AND (lower(rel_path)=? OR lower(rel_path)=?) LIMIT 1",
            (mod_id, p, "data/" + p),
        ).fetchone()
        if not row and mod_id != "vanilla@m2tw":
            row = self.cur.execute(
                "SELECT sha256 FROM files WHERE mod_id='vanilla@m2tw' AND (lower(rel_path)=? OR lower(rel_path)=?) LIMIT 1",
                (p, "data/" + p),
            ).fetchone()
        if not row:
            row = self.cur.execute(
                "SELECT sha256 FROM files WHERE lower(rel_path)=? OR lower(rel_path)=? LIMIT 1",
                (p, "data/" + p),
            ).fetchone()
        if not row:
            raise FileNotFoundError(f"File not found: {mod_id}:{rel_path}")
        return row[0]

    def load_texture(self, mod_id: str, rel_path: str) -> Image.Image:
        raw = self.read_blob(self.get_file_sha(mod_id, rel_path))
        idx = raw.find(b"DDS ")
        if idx < 0:
            raise ValueError(f"No DDS header in {mod_id}:{rel_path}")
        return Image.open(io.BytesIO(raw[idx:])).convert("RGBA")

    def load_unit(self, mod_id: str, record_key: str) -> tuple[dict, Image.Image, Image.Image | None]:
        row = self.cur.execute(
            "SELECT c.doc_json FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256 "
            "WHERE m.mod_id=? AND m.kind='modeldb' AND m.record_key=?",
            (mod_id, record_key),
        ).fetchone()
        if not row:
            raise FileNotFoundError(f"Unit not found: {mod_id}/{record_key}")
        doc = json.loads(row[0])
        mp = doc["meshes"][0]
        geom = extract_mesh_geometry_bytes(self.read_blob(self.get_file_sha(mod_id, mp)))
        im0 = self.load_texture(mod_id, doc["faction_textures"][0]["diffuse_path"])
        im1 = None
        if doc.get("att_textures"):
            try:
                im1 = self.load_texture(mod_id, doc["att_textures"][0])
            except (FileNotFoundError, ValueError):
                im1 = None
        return geom, im0, im1

    def load_pose(self, mod_id: str, skel_path: str, anim_path: str | None) -> tuple[list[dict], list[float]]:
        hier = parse_skeleton_hierarchy_bytes(self.read_blob(self.get_file_sha(mod_id, skel_path)))
        if anim_path:
            anim = parse_pack_anim_bytes(self.read_blob(self.get_file_sha(mod_id, anim_path)))
            if anim.get("valid") and anim.get("nframes", 0) > 0:
                nb = anim["nbones"]
                return hier["bones"], anim["quats"][: nb * 4]
        return hier["bones"], []


def append_geom(
    out_pos: list[float],
    out_uv: list[float],
    out_nrm: list[float],
    out_idx: list[int],
    out_slot: list[int],
    geom: dict,
    posed_pos: list[float],
    posed_nrm: list[float],
    group_filter: callable,
    force_mannequin: bool = False,
    has_tex1: bool = False,
    variant_names: set[str] | None = None,
) -> int:
    v_offset = len(out_pos) // 3
    uv = list(geom["uvs"])
    scaled: set[int] = set()
    added_tris = 0

    kept_groups = []
    for grp, items in geom["groups"].items():
        if not items or not group_filter(grp.lower()):
            continue
        selected = None
        if variant_names:
            for it in items:
                if (it.get("name") or "").strip().lower() in variant_names:
                    selected = it
                    break
        if selected is None:
            selected = items[0]
        idxs = selected["indices"]
        kept_groups.append((grp.lower(), idxs))

    if not kept_groups:
        return 0

    out_pos.extend(posed_pos)
    out_nrm.extend(posed_nrm)
    for grp_l, idxs in kept_groups:
        if force_mannequin or grp_l.startswith(BODY_PREFIXES):
            slot = 2
        else:
            u_min = min(uv[i * 2] for i in idxs)
            u_max = max(uv[i * 2] for i in idxs)
            slot = 0
            if has_tex1 and u_min >= 0.49:
                slot = 1
                for i in set(idxs):
                    if i not in scaled:
                        uv[i * 2] = (uv[i * 2] - 0.5) * 2.0
                        scaled.add(i)
            elif has_tex1 and u_max <= 0.51:
                for i in set(idxs):
                    if i not in scaled:
                        uv[i * 2] *= 2.0
                        scaled.add(i)
        out_idx.extend(i + v_offset for i in idxs)
        out_slot.extend([slot] * (len(idxs) // 3))
        added_tris += len(idxs) // 3

    out_uv.extend(uv)
    return added_tris


def render_scene(
    pos: list[float],
    uv: list[float],
    nrm: list[float],
    idx: list[int],
    tslot: list[int],
    im0: Image.Image,
    im1: Image.Image | None,
    out_path: Path,
    yaw_deg: float = 26.0,
    pitch_deg: float = 8.0,
    size: int = 512,
    out_size: int = 384,
) -> None:
    payload = bytearray()
    vcount = len(pos) // 3
    payload.extend(struct.pack("<I", vcount))
    payload.extend(struct.pack(f"<{len(pos)}f", *pos))
    payload.extend(struct.pack(f"<{len(uv)}f", *uv))
    payload.extend(struct.pack(f"<{len(nrm)}f", *nrm))
    payload.extend(struct.pack("<I", len(idx)))
    payload.extend(struct.pack(f"<{len(idx)}I", *idx))
    payload.extend(bytes(tslot))
    payload.extend(struct.pack("<II", *im0.size))
    payload.extend(im0.tobytes())
    if im1 is not None:
        payload.extend(struct.pack("<II", *im1.size))
        payload.extend(im1.tobytes())
    else:
        payload.extend(struct.pack("<II", 0, 0))
    payload.extend(struct.pack("<IIffffff", size, size, yaw_deg, pitch_deg, *MANNEQUIN_RGB, MANNEQUIN_ALPHA))

    proc = subprocess.run([RENDER_BIN], input=bytes(payload), capture_output=True, check=True)
    img = Image.frombytes("RGBA", (size, size), proc.stdout)
    if out_size != size:
        img = img.resize((out_size, out_size), Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="WEBP", quality=88)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    vr = VaultReader(DB_PATH)
    manifest: list[dict] = []

    cases = [
        {
            "id": "proto_spear_primary_idle",
            "title": "Primary Active — Spear (SK-01 stand_a_idle)",
            "mod": "vanilla@m2tw",
            "unit": "spear_militia",
            "skel": "data/animations/_skeletons/mtw2_spear.cas",
            "anim": "data/animations/mtw2_spear/mtw2_spear_stand_a_idle.cas",
            "keep": lambda g: g.startswith(BODY_PREFIXES) or g.startswith(("primaryactive", "shield")),
            "mounted": False,
            "yaw": 26.0,
            "pitch": 8.0,
            "state": "primary_active",
        },
        {
            "id": "proto_bow_primary_quiver_idle",
            "title": "Primary Active + Companion Quiver — Longbow (SK-01 stand_a_idle)",
            "mod": "vanilla@m2tw",
            "unit": "longbowmen",
            "skel": "data/animations/_skeletons/mtw2_bowman.cas",
            "anim": "data/animations/mtw2_bowman/mtw2_bowman_stand_a_idle.cas",
            "keep": lambda g: g.startswith(BODY_PREFIXES) or g.startswith(("primaryactive", "equipment")),
            "mounted": False,
            "yaw": 34.0,
            "pitch": 8.0,
            "state": "primary_active",
        },
        {
            "id": "proto_bowman_secondary_only_idle",
            "title": "Secondary Active (Primary Empty) — Sidearm Mace (SK-01 stand_a_idle)",
            "mod": "vanilla@m2tw",
            "unit": "longbowmen",
            "skel": "data/animations/_skeletons/mtw2_mace.cas",
            "anim": "data/animations/mtw2_mace/mtw2_mace_stand_a_idle.cas",
            "keep": lambda g: g.startswith(BODY_PREFIXES) or g.startswith("secondaryactive"),
            "mounted": False,
            "yaw": -28.0,
            "pitch": 8.0,
            "state": "secondary_active",
        },
        {
            "id": "proto_cavalry_mounted_lance_idle",
            "title": "Mounted Kit — Feudal Knight Lance + Shield (SK-01 + SK-MNT)",
            "mod": "vanilla@m2tw",
            "unit": "feudal_knights",
            "skel": "data/animations/_skeletons/mtw2_hr_lance.cas",
            "anim": "data/animations/hr_lance/hr_lance_horse_req/hr_lance_fs_horse_stand_a_idle.cas",
            "keep": lambda g: g.startswith(BODY_PREFIXES) or g.startswith(("primaryactive", "shield")),
            "mounted": True,
            "yaw": 58.0,
            "pitch": 10.0,
            "state": "mounted",
        },
    ]

    horse_geom = None
    horse_bones = None
    horse_quats = None
    if any(c["mounted"] for c in cases):
        h_sha = vr.get_file_sha("vanilla@m2tw", "data/unit_models/mounts/medium_horse/medium_horse_lod0.mesh")
        horse_geom = extract_mesh_geometry_bytes(vr.read_blob(h_sha))
        horse_bones, horse_quats = vr.load_pose(
            "vanilla@m2tw",
            "data/animations/_skeletons/fs_horse.cas",
            "data/animations/fs_horse/fs_horse_stand_a_idle.cas",
        )

    for c in cases:
        geom, im0, im1 = vr.load_unit(c["mod"], c["unit"])
        bones, quats = vr.load_pose(c["mod"], c["skel"], c["anim"])
        if quats:
            ppos, pnrm = skin_positions(
                geom["positions"], geom["normals"], geom["bone_indices"], geom["bone_weights"], bones, quats,
                offset=VANILLA_HORSE_RIDER_OFFSET if c["mounted"] else (0.0, 0.0, 0.0),
            )
        else:
            if c["mounted"]:
                ox, oy, oz = VANILLA_HORSE_RIDER_OFFSET
                ppos = [
                    geom["positions"][i] + (ox if i % 3 == 0 else oy if i % 3 == 1 else oz)
                    for i in range(len(geom["positions"]))
                ]
            else:
                ppos = list(geom["positions"])
            pnrm = list(geom["normals"])

        pos: list[float] = []
        uv: list[float] = []
        nrm: list[float] = []
        idx: list[int] = []
        tslot: list[int] = []

        tris = append_geom(pos, uv, nrm, idx, tslot, geom, ppos, pnrm, c["keep"], force_mannequin=False, has_tex1=im1 is not None)
        if c["mounted"] and horse_geom is not None:
            vcount_h = len(horse_geom["positions"]) // 3
            if len(horse_geom["bone_indices"]) >= vcount_h * 2 and len(horse_geom["bone_weights"]) >= vcount_h * 2 and horse_quats:
                hp, hn = skin_positions(
                    horse_geom["positions"], horse_geom["normals"],
                    horse_geom["bone_indices"], horse_geom["bone_weights"],
                    horse_bones, horse_quats,
                )
            else:
                hp, hn = list(horse_geom["positions"]), list(horse_geom["normals"])
            tris += append_geom(pos, uv, nrm, idx, tslot, horse_geom, hp, hn, lambda g: True, force_mannequin=True)

        out_path = OUT_DIR / f"{c['id']}.webp"
        render_scene(pos, uv, nrm, idx, tslot, im0, im1, out_path, yaw_deg=c["yaw"], pitch_deg=c["pitch"])
        print(f"Rendered {out_path.name} ({tris} tris)")
        manifest.append({
            "id": c["id"],
            "title": c["title"],
            "source_mod": c["mod"],
            "source_unit": c["unit"],
            "state": c["state"],
            "mannequin_rig": "SK-01+SK-MNT" if c["mounted"] else "SK-01",
            "mannequin_tint_hex": "#9aa0a6",
            "mannequin_opacity": MANNEQUIN_ALPHA,
            "empty_primary": c["state"] == "secondary_active",
            "image": f"/images/_weapon_proto/{out_path.name}",
            "triangles": tris,
        })

    out_json = Path("/home/kiwi/M2TW_Dev/unit_model_catalog/static/data/weapon_preview_prototype.json")
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_json} ({len(manifest)} items)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
