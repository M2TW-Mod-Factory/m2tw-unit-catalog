import hashlib
import io
import json
import re
import sqlite3
import struct
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.cas_anim import parse_pack_anim_bytes, parse_skeleton_hierarchy_bytes
from m2tw_mesh.mesh import extract_mesh_geometry_bytes

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
RENDER_BIN = "/home/kiwi/M2TW_Dev/unit_model_catalog/_tools/tpose_render"
ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
IMG_DIR = ROOT / "static" / "images"
DATA_DIR = ROOT / "static" / "data"


def m4mul(a, b):
    out = [0.0] * 16
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4))
    return out


def q2m4(qx, qy, qz, qw, tx, ty, tz):
    x2, y2, z2 = qx + qx, qy + qy, qz + qz
    xx, xy, xz, yy, yz, zz = qx * x2, qx * y2, qx * z2, qy * y2, qy * z2, qz * z2
    wx, wy, wz = qw * x2, qw * y2, qw * z2
    return [
        1 - (yy + zz), xy + wz, xz - wy, 0,
        xy - wz, 1 - (xx + zz), yz + wx, 0,
        xz + wy, yz - wx, 1 - (xx + yy), 0,
        tx, ty, tz, 1,
    ]


def ib2m4(ib):
    return [ib[0], ib[4], ib[8], 0, ib[1], ib[5], ib[9], 0, ib[2], ib[6], ib[10], 0, ib[3], ib[7], ib[11], 1]


def decode_tex(raw: bytes) -> Image.Image:
    idx = raw.find(b"DDS ")
    if idx != -1 and idx <= 128:
        return Image.open(io.BytesIO(raw[idx:])).convert("RGBA")
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    def read_blob(sha: str) -> bytes:
        v = cur.execute("SELECT vault FROM blobs WHERE sha256=?", (sha,)).fetchone()[0]
        root = "/home/kiwi/M2TW_Dev/asset-vault/objects" if v == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
        return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()

    file_map = {}
    for mod_id, rel_path, sha in cur.execute("SELECT mod_id, rel_path, sha256 FROM files"):
        norm = rel_path.replace("\\", "/").lower()
        nodata = norm[5:] if norm.startswith("data/") else norm
        file_map[(mod_id, norm)] = sha
        file_map[(mod_id, nodata)] = sha

    # Build global rel_path -> sha for _skeletons/*.cas and animations/*.cas
    global_cas = {}
    for rel_path, sha in cur.execute("SELECT rel_path, sha256 FROM files WHERE lower(rel_path) LIKE '%.cas'"):
        norm = rel_path.replace("\\", "/").lower()
        global_cas[norm] = sha
        global_cas[Path(norm).name] = sha

    # Load a clean representative humanoid model (dismounted_feudal_knights) and horse (mount_barded_horse)
    def load_rep_model(mod_id, key):
        dj = cur.execute(
            "SELECT c.doc_json FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256 WHERE m.mod_id=? AND m.kind='modeldb' AND m.record_key=? LIMIT 1",
            (mod_id, key),
        ).fetchone()[0]
        d = json.loads(dj)
        mp = d["meshes"][0].replace("\\", "/").lower()
        tp = d["faction_textures"][0]["diffuse_path"].replace("\\", "/").lower()
        ap = d["att_textures"][0].replace("\\", "/").lower() if d.get("att_textures") else ""
        g = extract_mesh_geometry_bytes(read_blob(file_map[(mod_id, mp)]))
        im0 = decode_tex(read_blob(file_map[(mod_id, tp)]))
        im1 = decode_tex(read_blob(file_map[(mod_id, ap)])) if ap and (mod_id, ap) in file_map else None
        return g, im0, im1

    rep_human = load_rep_model("vanilla@m2tw", "dismounted_feudal_knights")
    rep_mount = load_rep_model("vanilla@m2tw", "mount_barded_horse")

    # Gather all skeleton records
    skel_records = {}
    for mod_id, key, dj in cur.execute("""
        SELECT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256
        WHERE m.kind = 'skeleton'
    """):
        sd = json.loads(dj)
        kl = key.lower()
        if kl not in skel_records:
            skel_records[kl] = {"name": key, "slots": sd.get("slots", {}), "mods": set()}
        skel_records[kl]["mods"].add(mod_id)
        if len(sd.get("slots", {})) > len(skel_records[kl]["slots"]):
            skel_records[kl]["slots"] = sd.get("slots", {})

    # Classify each animation set into Rig Family & Primary vs Secondary
    def classify_anim(sk_low: str):
        if "primary" in sk_low or "shield" in sk_low:
            return "weapons", "attachment"
        if sk_low.startswith("fs_") and not any(k in sk_low for k in ("warwagon", "dragon", "ganon", "dekutree", "dodongo", "vaati", "sulkaris")):
            return "mount", "primary"
        if any(k in sk_low for k in ("catapult", "trebuchet", "ballista", "bombard", "mortar", "serpentine", "basilisk", "cannon", "warwagon", "steamtank", "ram", "tower", "ladder")):
            return "siege", "primary"
        if any(k in sk_low for k in ("mtw2_hr_", "mtw2_cr_")):
            role = "secondary" if any(k in sk_low for k in ("sword", "mace", "knife")) else "primary"
            return "humanoid", role
        if any(k in sk_low for k in ("swordsman", "spear", "pike", "mace", "axe", "halberd", "knifeman", "2h_", "two_handed", "bowman", "crossbow", "musket", "javelin", "arquebus", "handgun", "sling", "crew", "peasant", "princess", "witch")):
            role = "secondary" if any(k in sk_low for k in ("knifeman", "swordsman", "mace")) and "2h" not in sk_low and "two_handed" not in sk_low else "primary"
            return "humanoid", role
        return "fantasy_nonhuman", "primary"

    def pick_key_slots(slots: dict):
        picked = []
        want = [
            ("Idle", ["stand_a_idle", "stand_c_idle", "stand", "idle", "default"]),
            ("Ready", ["attack_missile_ready", "ready"]),
            ("Hit", ["at_overhead", "at_mid", "attack_missile_release", "attack", "charge_jump_attack", "charge"]),
        ]
        used_cas = set()
        for label, cands in want:
            found = None
            for c in cands:
                for k, v in slots.items():
                    vp = str(v).replace("\\", "/").lower()
                    if c in k.lower() and vp.endswith(".cas") and vp not in used_cas:
                        found = (label, k, vp)
                        used_cas.add(vp)
                        break
                if found:
                    break
            if found:
                picked.append(found)
        return picked

    def render_posed_tile(rep_model, hier, anim, yaw=26.0, pitch=10.0, w=160, h=160):
        g, im0, im1 = rep_model
        bones = hier["bones"]
        nb = min(len(bones), anim["nbones"])
        f = anim["nframes"] // 2
        qb = f * anim["nbones"] * 4
        wm = [None] * nb
        sm = [None] * 26
        for i in range(nb):
            qx, qy, qz, qw = anim["quats"][qb + i * 4 : qb + i * 4 + 4]
            lp = bones[i]["local_pos"]
            lm = q2m4(qx, qy, qz, qw, lp[0], lp[1], lp[2])
            p = bones[i]["parent"]
            wm[i] = m4mul(wm[p], lm) if (0 <= p < nb) else lm
            sm[i] = m4mul(wm[i], ib2m4(bones[i]["inv_bind"]))
        for k in range(nb, 26):
            sm[k] = sm[min(12, nb - 1)]

        pos = list(g["positions"])
        nrm = list(g["normals"])
        bi, bw = g["bone_indices"], g["bone_weights"]
        for v in range(g["vertex_count"]):
            vx, vy, vz = pos[v * 3], pos[v * 3 + 1], pos[v * 3 + 2]
            bPrim, bSec = bi[v * 2 + 1], bi[v * 2]
            wPrim, wSec = bw[v * 2], bw[v * 2 + 1]
            if bPrim >= 26:
                bPrim = 0; wPrim = 1.0; wSec = 0.0
            if bSec >= 26:
                bSec = bPrim; wSec = 0.0
            m0 = sm[bPrim]; m1 = sm[bSec]
            sx0 = m0[0] * vx + m0[4] * vy + m0[8] * vz + m0[12]
            sy0 = m0[1] * vx + m0[5] * vy + m0[9] * vz + m0[13]
            sz0 = m0[2] * vx + m0[6] * vy + m0[10] * vz + m0[14]
            if wSec > 0.001:
                sx1 = m1[0] * vx + m1[4] * vy + m1[8] * vz + m1[12]
                sy1 = m1[1] * vx + m1[5] * vy + m1[9] * vz + m1[13]
                sz1 = m1[2] * vx + m1[6]*vy + m1[10]*vz + m1[14]
                pos[v*3] = sx0*wPrim + sx1*wSec; pos[v*3+1] = sy0*wPrim + sy1*wSec; pos[v*3+2] = sz0*wPrim + sz1*wSec
            else:
                pos[v*3], pos[v*3+1], pos[v*3+2] = sx0, sy0, sz0

        uv = list(g["uvs"]); indices = []; tslots = []; scaled = set()
        for grp, items in g["groups"].items():
            if not items: continue
            idxs = items[0]["indices"]
            u_min = min(uv[i*2] for i in idxs); u_max = max(uv[i*2] for i in idxs)
            slot = 0
            if u_min >= 0.49 and im1 is not None:
                slot = 1
                for i in set(idxs):
                    if i not in scaled: uv[i*2] = (uv[i*2]-0.5)*2.0; scaled.add(i)
            elif u_max <= 0.51:
                for i in set(idxs):
                    if i not in scaled: uv[i*2] *= 2.0; scaled.add(i)
            indices.extend(idxs); tslots.extend([slot]*(len(idxs)//3))

        payload = bytearray()
        payload.extend(struct.pack("<I", g["vertex_count"]))
        payload.extend(struct.pack(f"<{len(pos)}f", *pos))
        payload.extend(struct.pack(f"<{len(uv)}f", *uv))
        payload.extend(struct.pack(f"<{len(nrm)}f", *nrm))
        payload.extend(struct.pack("<I", len(indices)))
        payload.extend(struct.pack(f"<{len(indices)}I", *indices))
        payload.extend(bytes(tslots))
        payload.extend(struct.pack("<II", *im0.size)); payload.extend(im0.tobytes())
        if im1 is not None:
            payload.extend(struct.pack("<II", *im1.size)); payload.extend(im1.tobytes())
        else:
            payload.extend(struct.pack("<II", 0, 0))
        ss = 2
        payload.extend(struct.pack("<IIff", w * ss, h * ss, yaw, pitch))
        proc = subprocess.run([RENDER_BIN], input=bytes(payload), capture_output=True, check=True)
        return Image.frombytes("RGBA", (w * ss, h * ss), proc.stdout).resize((w, h), Image.Resampling.LANCZOS)

    anim_codex = []
    rendered_strips = 0
    for sl, info in sorted(skel_records.items()):
        rig, role = classify_anim(sl)
        if rig == "weapons":
            continue
        slots = info["slots"]
        key_slots = pick_key_slots(slots)

        # Find skeleton .cas hierarchy
        sk_sha = global_cas.get(f"data/animations/_skeletons/{sl}.cas")
        if not sk_sha and rig == "humanoid":
            sk_sha = global_cas.get("data/animations/_skeletons/mtw2_swordsman.cas")
        elif not sk_sha and rig == "mount":
            sk_sha = global_cas.get("data/animations/_skeletons/fs_horse.cas")

        strip_img_name = ""
        if sk_sha and key_slots:
            hier = parse_skeleton_hierarchy_bytes(read_blob(sk_sha))
            if hier.get("valid"):
                rep = rep_mount if rig == "mount" else rep_human
                tiles = []
                for lbl, sname, cas_p in key_slots:
                    an_sha = global_cas.get(cas_p) or global_cas.get(Path(cas_p).name)
                    if not an_sha:
                        continue
                    anim = parse_pack_anim_bytes(read_blob(an_sha))
                    if not anim.get("valid"):
                        continue
                    try:
                        tile = render_posed_tile(rep, hier, anim, yaw=42.0 if rig == "mount" else 26.0)
                        draw = ImageDraw.Draw(tile)
                        draw.rectangle([2, 142, 158, 158], fill=(20, 24, 30, 200))
                        draw.text((5, 144), f"{lbl}: {sname[:16]}", fill=(230, 235, 240, 255))
                        tiles.append(tile)
                    except Exception:
                        pass
                if tiles:
                    strip = Image.new("RGBA", (160 * len(tiles), 160), (30, 34, 42, 255))
                    for i_t, t_im in enumerate(tiles):
                        strip.paste(t_im, (i_t * 160, 0))
                    out_name = f"anim_{hashlib.sha256(sl.encode()).hexdigest()[:12]}.webp"
                    strip.save(IMG_DIR / out_name, "WEBP", quality=82, method=4)
                    strip_img_name = out_name
                    rendered_strips += 1

        RIG_CODES = {
            "humanoid": "SK-HUM",
            "mount": "SK-MNT",
            "fantasy_nonhuman": "SK-NON",
            "siege": "SK-SGE",
        }
        anim_codex.append({
            "name": info["name"],
            "rig": rig,
            "rig_code": RIG_CODES.get(rig, "SK-HUM"),
            "role": role,
            "slot_count": len(slots),
            "slots_preview": list(slots.keys())[:16],
            "mods": sorted(info["mods"])[:6],
            "img": strip_img_name,
        })

    (DATA_DIR / "animations_codex.json").write_text(
        json.dumps(anim_codex, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Animation Codex done! {len(anim_codex)} sets, {rendered_strips} keyframe preview strips rendered!")


if __name__ == "__main__":
    main()
