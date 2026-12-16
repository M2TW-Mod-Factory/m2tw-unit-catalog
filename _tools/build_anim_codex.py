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
from m2tw_mesh.cas_idx import iter_skeleton_dat_entries
from m2tw_mesh.cas_mesh import parse_cas_skinned_bytes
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
    for rel_path, sha in cur.execute("SELECT rel_path, sha256 FROM files WHERE lower(rel_path) LIKE '%.cas'").fetchall():
        norm = rel_path.replace("\\", "/").lower()
        global_cas[norm] = sha
        global_cas[Path(norm).name] = sha

    # Extract true skeleton bone hierarchies & deterministic topo_sha256 from _skeletons/*.cas and skeletons.idx/.dat
    skel_to_topo = {}
    topo_to_hier = {}
    topo_meta = {}

    def register_hier(sname_low: str, raw_bytes: bytes):
        h = parse_skeleton_hierarchy_bytes(raw_bytes)
        if not h.get("valid"):
            return
        topo = tuple((b["name"], b["parent"]) for b in h["bones"])
        tsha = hashlib.sha256(json.dumps(topo).encode()).hexdigest()[:12]
        skel_to_topo[sname_low] = tsha
        if tsha not in topo_to_hier:
            topo_to_hier[tsha] = h
            topo_meta[tsha] = {
                "topo_sha256": tsha,
                "bone_count": len(topo),
                "bones": [b["name"] for b in h["bones"]],
                "names": set(),
            }
        topo_meta[tsha]["names"].add(sname_low)

    for rp, sha in cur.execute("SELECT DISTINCT rel_path, sha256 FROM files WHERE lower(replace(rel_path, '\\', '/')) LIKE '%/_skeletons/%.cas'").fetchall():
        register_hier(Path(rp.replace("\\", "/")).stem.lower(), read_blob(sha))

    for mod_id, rp, isha in cur.execute("SELECT mod_id, rel_path, sha256 FROM files WHERE lower(replace(rel_path, '\\', '/')) LIKE '%skeletons.idx'").fetchall():
        dat_rp = rp[:-4] + ".dat"
        drow = cur.execute("SELECT sha256 FROM files WHERE mod_id=? AND lower(rel_path)=?", (mod_id, dat_rp.lower())).fetchone()
        if not drow:
            continue
        for sname, raw in iter_skeleton_dat_entries(read_blob(isha), read_blob(drow[0])):
            register_hier(Path(sname.replace("\\", "/")).stem.lower(), raw)

    # Parse parent inheritance declarations from all descr_skeleton.txt files in factory.db
    skel_parents = {}
    for mod_id, rp, sha in cur.execute("SELECT mod_id, rel_path, sha256 FROM files WHERE lower(rel_path) LIKE '%descr_skeleton.txt%'").fetchall():
        txt = read_blob(sha).decode("utf-8", errors="ignore")
        cur_t = None
        for line in txt.splitlines():
            s = line.strip()
            if not s or s.startswith(";"):
                continue
            mt = re.match(r"^type\s+(\S+)", s, re.I)
            if mt:
                cur_t = mt.group(1).lower()
                continue
            mp = re.match(r"^parent\s+(\S+)", s, re.I)
            if mp and cur_t:
                skel_parents[cur_t] = mp.group(1).lower()

    def resolve_topo(sl: str):
        cur_s = sl
        seen = set()
        while cur_s and cur_s not in seen:
            seen.add(cur_s)
            if cur_s in skel_to_topo:
                return skel_to_topo[cur_s]
            cur_s = skel_parents.get(cur_s, "")
        # Strip common speed/scale suffixes (e.g. _1.2, 1.6, _fast, _slow)
        cand = re.sub(r"(_?\d+\.\d+|_fast|_slow|_dup\d+)$", "", sl)
        cand = re.sub(r"^(fast_|slow_|mtw2_fast_|mtw2_slow_)", lambda m: "mtw2_" if m.group(1).startswith("mtw2_") else "", cand)
        if cand in skel_to_topo:
            return skel_to_topo[cand]
        for k in sorted(skel_to_topo.keys(), key=len, reverse=True):
            if len(k) >= 6 and (sl.startswith(k + "_") or sl.startswith(k)):
                return skel_to_topo[k]
        return ""

    # Build anim_name -> matching modeldb units (to render each animation with a matching unit + weapon!)
    anim_to_units = {}
    for mod_id, key, dj in cur.execute("""
        SELECT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256
        WHERE m.kind = 'modeldb'
    """):
        d = json.loads(dj)
        sks = [s.lower() for s in d.get("skeletons", [])]
        for idx, s in enumerate(sks):
            anim_to_units.setdefault(s, []).append((idx, mod_id, key, d))

    # Parse descr_model_strat* files so SK-STR stratmap skeletons get their native skinned .cas models!
    strat_to_models = {}
    for mod_id, rp, fsha in cur.execute("SELECT mod_id, rel_path, sha256 FROM files WHERE lower(rel_path) LIKE '%descr_model_strat%'").fetchall():
        txt = read_blob(fsha).decode("utf-8", errors="ignore")
        cur_type, cur_skel, cur_tex, cur_cas = "", "", "", ""
        def _flush_strat():
            if cur_skel and cur_cas:
                strat_to_models.setdefault(cur_skel, []).append((mod_id, cur_type, cur_cas, cur_tex))
        for line in txt.splitlines():
            s = line.split(";")[0].strip()
            if not s:
                continue
            low = s.lower()
            kw = low.split(None, 1)[0]
            if kw == "type" and " " in s or "\t" in s:
                parts_kw = s.split(None, 1)
                if parts_kw[0].lower() == "type" and len(parts_kw) == 2:
                    _flush_strat()
                    cur_type = parts_kw[1].strip()
                    cur_skel, cur_tex, cur_cas = "", "", ""
                    continue
            if kw == "skeleton":
                parts_kw = s.split(None, 1)
                if len(parts_kw) == 2:
                    cur_skel = parts_kw[1].strip().lower()
            elif kw == "texture" and not cur_tex:
                parts = s.split(",", 1)
                if len(parts) == 2:
                    cur_tex = parts[1].strip().replace("\\", "/").lower()
            elif kw in ("model_flexi_m", "model_flexi_c", "model_flexi") and not cur_cas:
                parts_kw = s.split(None, 1)
                if len(parts_kw) == 2:
                    cur_cas = parts_kw[1].split(",")[0].strip().replace("\\", "/").lower()
        _flush_strat()

    def load_strat_rep(mod_id, cas_p, tex_p):
        ck = ("strat", mod_id, cas_p, tex_p)
        if ck in rep_cache:
            return rep_cache[ck]
        c_sha = file_map.get((mod_id, cas_p)) or file_map.get((mod_id, "data/" + cas_p)) or global_cas.get(cas_p) or global_cas.get("data/" + cas_p)
        if not c_sha:
            return None
        g = parse_cas_skinned_bytes(read_blob(c_sha), rel_path=cas_p)
        if not g.get("valid"):
            return None
        t_cands = []
        if tex_p:
            t_cands.extend([tex_p, tex_p + ".dds", "data/" + tex_p, "data/" + tex_p + ".dds"])
        for tr in g.get("texture_refs", []):
            trl = tr.lower()
            t_cands.extend([trl, trl + ".dds", "data/" + trl, "data/" + trl + ".dds", "models_strat/" + trl, "models_strat/" + trl + ".dds"])
        im0 = None
        for tc in t_cands:
            tsha = file_map.get((mod_id, tc))
            if tsha:
                try:
                    im0 = decode_tex(read_blob(tsha))
                    break
                except Exception:
                    pass
        if im0 is None:
            im0 = Image.new("RGBA", (64, 64), (160, 160, 165, 255))
        g["is_cas"] = True
        res = (g, im0, None, False, False)
        rep_cache[ck] = res
        return res

    rep_cache = {}

    def load_rep_model(mod_id, key, d=None, use_secondary=False):
        ck = (mod_id, key.lower(), use_secondary)
        if ck in rep_cache:
            return rep_cache[ck]
        if d is None:
            dj = cur.execute(
                "SELECT c.doc_json FROM mod_record_refs m JOIN config_records c ON m.record_sha256=c.record_sha256 WHERE m.mod_id=? AND m.kind='modeldb' AND m.record_key=? LIMIT 1",
                (mod_id, key),
            ).fetchone()[0]
            d = json.loads(dj)
        mp = d["meshes"][0].replace("\\", "/").lower()
        ftex = d.get("faction_textures") or []
        tp = ftex[0]["diffuse_path"].replace("\\", "/").lower() if ftex else ""
        ap = ""
        fatts = d.get("faction_attachments") or []
        if fatts and fatts[0].get("att_diffuse_path"):
            ap = fatts[0]["att_diffuse_path"].replace("\\", "/").lower()
        elif d.get("att_textures"):
            ap = d["att_textures"][0].replace("\\", "/").lower()
        if (mod_id, mp) not in file_map or (mod_id, tp) not in file_map:
            return None
        g = extract_mesh_geometry_bytes(read_blob(file_map[(mod_id, mp)]))
        im0 = decode_tex(read_blob(file_map[(mod_id, tp)]))
        im1 = decode_tex(read_blob(file_map[(mod_id, ap)])) if ap and (mod_id, ap) in file_map else None
        sks_low = " ".join(s.lower() for s in d.get("skeletons", []))
        has_shield = "shield" in sks_low
        res = (g, im0, im1, use_secondary, has_shield)
        rep_cache[ck] = res
        return res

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

    # Merge parent -> child slots so supplemental overrides become complete animation sets!
    merged_slots_cache = {}

    def get_merged_slots(sl: str, visiting=None):
        if sl in merged_slots_cache:
            return merged_slots_cache[sl]
        if visiting is None:
            visiting = set()
        if sl in visiting or sl not in skel_records:
            return {}
        visiting.add(sl)
        par = skel_parents.get(sl, "")
        base = dict(get_merged_slots(par, visiting)) if par else {}
        base.update(skel_records[sl]["slots"])
        merged_slots_cache[sl] = base
        return base

    for kl in list(skel_records.keys()):
        skel_records[kl]["raw_slot_count"] = len(skel_records[kl]["slots"])
        skel_records[kl]["slots"] = get_merged_slots(kl)
        skel_records[kl]["parent"] = skel_parents.get(kl, "")

    # Classify each animation set into Rig Family & Weapon Style (separated cleanly: 1H sword, 1H mace, 1H axe, dagger, spear, pike/halberd, 2H, bow, crossbow, gunpowder)
    def classify_anim(sk_low: str):
        if "primary" in sk_low or "shield" in sk_low:
            return "weapons", "attachment"
        if sk_low.startswith("strat_") or sk_low in ("princess", "witch", "inquisitor", "heretic"):
            return "stratmap", "stratmap"
        if "elephant" in sk_low:
            return "mount", "elephant_crew"
        if sk_low.startswith("fs_") and not any(k in sk_low for k in ("warwagon", "dragon", "ganon", "dekutree", "dodongo", "vaati", "sulkaris")):
            return "mount", "mount"
        if any(k in sk_low for k in ("catapult", "trebuchet", "ballista", "bombard", "mortar", "serpentine", "basilisk", "cannon", "culverin", "mangonel", "ribault", "warwagon", "steamtank", "ram", "tower", "ladder")):
            return "siege", "siege"
        is_human = any(k in sk_low for k in ("mtw2_", "swordsman", "spear", "pike", "mace", "axe", "halberd", "knifeman", "2h_", "two_handed", "bowman", "crossbow", "musket", "javelin", "arquebus", "handgun", "sling", "crew", "peasant", "princess", "witch", "dagger", "archer", "rifle"))
        if is_human:
            if any(k in sk_low for k in ("crossbow", "xbow", "arbalest")):
                return "humanoid", "crossbow"
            if any(k in sk_low for k in ("bow", "archer", "sling")):
                return "humanoid", "bow"
            if any(k in sk_low for k in ("musket", "arquebus", "handgun", "rifle", "gun", "pistol")):
                return "humanoid", "gunpowder"
            if any(k in sk_low for k in ("2h", "two_handed", "great_sword", "greatsword")):
                return "humanoid", "two_handed"
            if any(k in sk_low for k in ("pike", "halberd", "polearm")):
                return "humanoid", "pike_halberd"
            if any(k in sk_low for k in ("spear", "lance", "javelin")):
                return "humanoid", "spear_javelin"
            if any(k in sk_low for k in ("knife", "dagger")):
                return "humanoid", "knife_dagger"
            if "axe" in sk_low:
                return "humanoid", "axe_1h"
            if "mace" in sk_low:
                return "humanoid", "mace_1h"
            if "sword" in sk_low:
                return "humanoid", "sword_1h"
            return "humanoid", "other"
        return "fantasy_nonhuman", "nonhuman"

    def pick_rep_for_anim(sl: str, rig: str, wstyle: str, tsha: str = ""):
        if rig == "stratmap" or sl in strat_to_models:
            shits = strat_to_models.get(sl, [])
            if not shits and sl in skel_parents:
                shits = strat_to_models.get(skel_parents[sl], [])
            shits = sorted(shits, key=lambda x: (0 if x[0] == "vanilla@m2tw" else 1, x[1]))
            for mod_id, ctype, cas_p, tex_p in shits:
                rm = load_strat_rep(mod_id, cas_p, tex_p)
                if rm is not None:
                    return rm, f"{mod_id}:{ctype}", []
        hits = list(anim_to_units.get(sl, []))
        if not hits:
            cand = re.sub(r"(_?\d+\.\d+|_fast|_slow|_charger|_brawler|_lancer_and_ha|_dup\d+)$", "", sl)
            cand = re.sub(r"^(fast_|slow_|mtw2_fast_|mtw2_slow_)", lambda m: "mtw2_" if m.group(1).startswith("mtw2_") else "", cand)
            hits = list(anim_to_units.get(cand, []))
        # Prefer idx == 0 (primary body anim on that unit), non-baltest real units, and vanilla@m2tw
        ranked = sorted(hits, key=lambda h: (0 if h[0] == 0 else 1, 1 if h[2].startswith("baltest_") else 0, 0 if h[1] == "vanilla@m2tw" else 1, h[2]))
        for idx, mod_id, key, d in ranked:
            if rig == "humanoid" and idx > 1:
                continue
            rm = load_rep_model(mod_id, key, d=d, use_secondary=(idx == 1))
            if rm is not None:
                sks = d.get("skeletons", [])
                weps = [s for s in sks if "primary" in s.lower() or "secondary" in s.lower() or "shield" in s.lower()]
                return rm, f"{mod_id}:{key}", weps
        return None, "", []

    def pick_key_slots(slots: dict):
        picked = []
        want = [
            ("Idle", ["stand_a_idle", "stand_c_idle", "stand", "idle", "default"]),
            ("Ready", ["attack_missile_ready", "ready", "walk"]),
            ("Hit", ["at_overhead", "at_mid", "attack_missile_release", "attack", "charge_jump_attack", "charge", "victory", "build_settlement"]),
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

    def pose_rep(rep_model, hier, anim):
        g, im0, im1, use_secondary, has_shield = rep_model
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
        sm_l = sm[min(16, nb - 1)]

        pos = list(g["positions"])
        nrm = list(g["normals"])
        if g.get("is_cas"):
            bi = g["bone_indices"]
            for v in range(g["vertex_count"]):
                vx, vy, vz = pos[v * 3], pos[v * 3 + 1], pos[v * 3 + 2]
                b = bi[v] if bi[v] < nb else 0
                m = wm[b]
                pos[v * 3] = m[0] * vx + m[4] * vy + m[8] * vz + m[12]
                pos[v * 3 + 1] = m[1] * vx + m[5] * vy + m[9] * vz + m[13]
                pos[v * 3 + 2] = m[2] * vx + m[6] * vy + m[10] * vz + m[14]
            uv = list(g["uvs"])
            indices = list(g["indices"])
            tslots = [0] * (len(indices) // 3)
            return g["vertex_count"], pos, uv, nrm, indices, tslots, im0, None, (0.0, 0.0, 0.0)

        bi, bw = g["bone_indices"], g["bone_weights"]
        for v in range(g["vertex_count"]):
            vx, vy, vz = pos[v * 3], pos[v * 3 + 1], pos[v * 3 + 2]
            bPrim, bSec = bi[v * 2 + 1], bi[v * 2]
            wPrim, wSec = bw[v * 2], bw[v * 2 + 1]
            use_left_hand = (bPrim >= nb and vx < -0.15)
            if bPrim >= 26:
                bPrim = 0; wPrim = 1.0; wSec = 0.0
            if bSec >= 26:
                bSec = bPrim; wSec = 0.0
            m0 = sm_l if use_left_hand else sm[bPrim]
            m1 = sm_l if (bSec >= nb and vx < -0.15) else sm[bSec]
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
            gl = grp.lower()
            if gl.startswith(("primaryinactive", "secondaryinactive")):
                continue
            if use_secondary:
                if gl.startswith(("primaryactive", "shield")):
                    continue
            else:
                if gl.startswith("secondaryactive"):
                    continue
                if gl.startswith("shield") and not has_shield:
                    continue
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
        saddle_idx = -1
        for i, b in enumerate(bones[:nb]):
            if "saddle" in b["name"].lower():
                saddle_idx = i
                break
        si = saddle_idx if saddle_idx >= 0 else 0
        saddle_pos = (wm[si][12], wm[si][13], wm[si][14]) if nb > 0 else (0.0, 0.0, 0.0)
        return g["vertex_count"], pos, uv, nrm, indices, tslots, im0, im1, saddle_pos

    def build_tpose_mount(model_key, saddle_offset=(0.0, 0.0, 0.0)):
        rm = load_rep_model("vanilla@m2tw", model_key)
        if not rm:
            return None
        g, im0, im1, _, _ = rm
        uv = list(g["uvs"])
        indices = []
        scaled = set()
        for grp, items in g["groups"].items():
            if not items:
                continue
            idxs = items[0]["indices"]
            u_max = max(uv[i * 2] for i in idxs)
            if u_max <= 0.51:
                for i in set(idxs):
                    if i not in scaled:
                        uv[i * 2] *= 2.0
                        scaled.add(i)
            indices.extend(idxs)
        tslots = [0] * (len(indices) // 3)
        return g["vertex_count"], list(g["positions"]), uv, list(g["normals"]), indices, tslots, im0, None, saddle_offset

    horse_posed = build_tpose_mount("mount_armoured_horse", (0.0, 0.0, 0.0)) or build_tpose_mount("mount_barded_horse", (0.0, 0.0, 0.0))
    camel_posed = build_tpose_mount("mount_camel", (0.0, 1.5177, 0.1061))
    elephant_posed = build_tpose_mount("mount_elephant", (0.0, 0.95, 0.0))

    def build_static_siege(mesh_name, tex_name):
        mrow = cur.execute("SELECT sha256 FROM files WHERE lower(replace(rel_path, '\\', '/')) LIKE ? LIMIT 1", (f"%siege_engines/{mesh_name}",)).fetchone()
        trow = cur.execute("SELECT sha256 FROM files WHERE lower(replace(rel_path, '\\', '/')) LIKE ? LIMIT 1", (f"%siege_engines/textures/{tex_name}",)).fetchone()
        if not mrow or not trow:
            return None
        g = extract_mesh_geometry_bytes(read_blob(mrow[0]))
        im0 = decode_tex(read_blob(trow[0]))
        raw_pos = g["positions"]
        pos = list(raw_pos)
        # Offset siege engine cleanly beside/behind crewman
        for v in range(g["vertex_count"]):
            pos[v * 3] += 0.75
            pos[v * 3 + 2] += 0.55
        uv = list(g["uvs"])
        nrm = list(g["normals"])
        raw_indices = []
        body_items = g["groups"].get("body") or []
        if body_items:
            raw_indices.extend(body_items[0]["indices"])
        else:
            for grp, items in g["groups"].items():
                if items and "shadow" not in grp.lower() and "smoke" not in grp.lower() and "ball" not in grp.lower():
                    raw_indices.extend(items[0]["indices"])
        # Filter out baked muzzle-smoke spheres in front of cannon barrels (raw z < -1.55)
        is_cannon = any(k in mesh_name for k in ("culverin", "bombard", "basilisk", "serpentine", "cannon"))
        indices = []
        for ti in range(0, len(raw_indices), 3):
            i0, i1, i2 = raw_indices[ti], raw_indices[ti + 1], raw_indices[ti + 2]
            if is_cannon and (raw_pos[i0 * 3 + 2] < -1.55 or raw_pos[i1 * 3 + 2] < -1.55 or raw_pos[i2 * 3 + 2] < -1.55):
                continue
            indices.extend((i0, i1, i2))
        tslots = [0] * (len(indices) // 3)
        return g["vertex_count"], pos, uv, nrm, indices, tslots, im0, None, (0.0, 0.0, 0.0)

    siege_props = {
        "culverin": build_static_siege("culverin.mesh", "cannon.texture"),
        "cannon": build_static_siege("culverin.mesh", "cannon.texture"),
        "bombard": build_static_siege("bombard.mesh", "cannon.texture"),
        "huge_bombard": build_static_siege("grand_bombard_rig.mesh", "cannon.texture"),
        "basilisk": build_static_siege("basilisk_idle.mesh", "cannon.texture"),
        "serpentine": build_static_siege("1648_siege_serpentine.mesh", "cannon.texture"),
        "mortar": build_static_siege("siege_mortar_1648.mesh", "empire_mortar.texture"),
        "ribault": build_static_siege("1648_ribault.mesh", "1648_ribault.texture"),
        "catapult": build_static_siege("catapult.mesh", "mangonel.texture"),
        "mangonel": build_static_siege("catapult.mesh", "mangonel.texture"),
    }

    def render_posed_tile(rep_model, hier, anim, yaw=26.0, pitch=10.0, w=160, h=160, mount_posed=None):
        vcount, pos, uv, nrm, indices, tslots, im0, im1, _ = pose_rep(rep_model, hier, anim)
        if mount_posed is not None:
            mv, mpos, muv, mnrm, mind, mtslots, mim0, _, saddle_pos = mount_posed
            sx, sy, sz = saddle_pos
            if abs(sx) > 1e-4 or abs(sy) > 1e-4 or abs(sz) > 1e-4:
                for vi in range(vcount):
                    pos[vi * 3] += sx
                    pos[vi * 3 + 1] += sy
                    pos[vi * 3 + 2] += sz
            # Pack rider im0 (top half) + mount mim0 (bottom half) into one atlas for slot 0
            hw = max(im0.width, mim0.width)
            hh = max(im0.height, mim0.height)
            atlas = Image.new("RGBA", (hw, hh * 2))
            atlas.paste(im0.resize((hw, hh), Image.Resampling.BILINEAR), (0, 0))
            atlas.paste(mim0.resize((hw, hh), Image.Resampling.BILINEAR), (0, hh))
            im0 = atlas
            # Remap slot 0 vertices of rider to top half, mount to bottom half
            slot0_verts = set()
            for ti, sl_id in enumerate(tslots):
                if sl_id == 0:
                    slot0_verts.add(indices[ti*3]); slot0_verts.add(indices[ti*3+1]); slot0_verts.add(indices[ti*3+2])
            for vi in slot0_verts:
                vf = uv[vi*2+1] % 1.0
                uv[vi*2+1] = vf * 0.5
            muv_mapped = list(muv)
            for vi in range(mv):
                vf = muv_mapped[vi*2+1] % 1.0
                muv_mapped[vi*2+1] = vf * 0.5 + 0.5
            pos = pos + mpos
            uv = uv + muv_mapped
            nrm = nrm + mnrm
            indices = indices + [idx + vcount for idx in mind]
            tslots = tslots + [0] * len(mtslots)
            vcount += mv

        payload = bytearray()
        payload.extend(struct.pack("<I", vcount))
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

    # Consolidate speed/supplemental variants into their canonical parent animation set
    canonical_variants = {}  # root_sl -> [variant_names]
    merged_into = {}         # child_sl -> root_sl
    for sl, info in skel_records.items():
        par = info.get("parent", "")
        raw_cnt = info.get("raw_slot_count", len(info["slots"]))
        is_speed_var = bool(re.search(r"(_?\d+\.\d+|_fast|_slow|_heavy|_light|_dup\d+)$|^(fast_|slow_|mtw2_fast_|mtw2_slow_)", sl))
        if par and par in skel_records and (raw_cnt < 25 or is_speed_var):
            # Walk up to root canonical parent
            cur_p = par
            seen_p = {sl}
            while cur_p in skel_records and skel_records[cur_p].get("parent") in skel_records and (
                skel_records[cur_p].get("raw_slot_count", 0) < 25
                or bool(re.search(r"(_?\d+\.\d+|_fast|_slow|_heavy|_light|_dup\d+)$|^(fast_|slow_|mtw2_fast_|mtw2_slow_)", cur_p))
            ) and cur_p not in seen_p:
                seen_p.add(cur_p)
                cur_p = skel_records[cur_p]["parent"]
            merged_into[sl] = cur_p
            canonical_variants.setdefault(cur_p, []).append(info["name"])
            # Also merge mod list & slots into canonical parent if needed
            skel_records[cur_p]["mods"].update(info["mods"])

    anim_codex = []
    orphan_codex = []
    rendered_strips = 0
    topo_anim_counts = {}
    all_name_to_tsha = {}
    for sl, info in sorted(skel_records.items()):
        rig, weapon_style = classify_anim(sl)
        if rig == "weapons":
            continue
        tsha = resolve_topo(sl)
        if tsha:
            all_name_to_tsha[sl] = tsha
        if sl in merged_into:
            continue

        slots = info["slots"]
        key_slots = pick_key_slots(slots)

        sk_own = global_cas.get(f"data/animations/_skeletons/{sl}.cas")
        hier = parse_skeleton_hierarchy_bytes(read_blob(sk_own)) if (rig == "stratmap" and sk_own) else topo_to_hier.get(tsha)
        if not hier or not hier.get("valid"):
            sk_sha = sk_own
            if not sk_sha and rig == "humanoid":
                sk_sha = global_cas.get("data/animations/_skeletons/mtw2_swordsman.cas")
            elif not sk_sha and rig == "mount":
                sk_sha = global_cas.get("data/animations/_skeletons/fs_horse.cas")
            if sk_sha:
                hier = parse_skeleton_hierarchy_bytes(read_blob(sk_sha))

        rep, rep_unit, weapon_skeletons = pick_rep_for_anim(sl, rig, weapon_style, tsha)
        strip_img_name = ""
        if rep is not None and hier and hier.get("valid") and key_slots:
            is_mount_skel = tsha in ("2dc55ee33136", "005203d9bf9e", "b680dc30a438", "0c74f46d5923")
            is_rider_anim = (not is_mount_skel) and len(hier["bones"]) >= 19 and any(k in sl for k in ("_hr_", "_cr_", "hr_", "cr_", "rider", "cavalry"))
            if weapon_style == "elephant_crew":
                mp = elephant_posed
            elif is_rider_anim:
                mp = camel_posed if ("_cr_" in sl or "camel" in sl) else horse_posed
            else:
                mp = None
            if mp is None and rig == "siege":
                for sk_k, sp_val in siege_props.items():
                    if sk_k in sl and sp_val is not None:
                        mp = sp_val
                        break
            tiles = []
            for lbl, sname, cas_p in key_slots:
                an_sha = global_cas.get(cas_p) or global_cas.get(Path(cas_p).name)
                if not an_sha:
                    continue
                anim = parse_pack_anim_bytes(read_blob(an_sha))
                if not anim.get("valid"):
                    continue
                try:
                    tile = render_posed_tile(rep, hier, anim, yaw=42.0 if (is_mount_skel or mp is not None) else 26.0, mount_posed=mp)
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
                out_name = f"anim_{hashlib.sha256((sl + '|' + rep_unit + '|v6').encode()).hexdigest()[:12]}.webp"
                strip.save(IMG_DIR / out_name, "WEBP", quality=82, method=4)
                strip_img_name = out_name
                rendered_strips += 1

        entry = {
            "name": info["name"],
            "parent": info.get("parent", ""),
            "variants": sorted(set(canonical_variants.get(sl, []))),
            "rig": rig,
            "topo_sha256": tsha,
            "bone_count": topo_meta[tsha]["bone_count"] if tsha in topo_meta else 0,
            "weapon_style": weapon_style,
            "rep_unit": rep_unit,
            "weapon_skeletons": weapon_skeletons,
            "slot_count": len(slots),
            "raw_slot_count": info.get("raw_slot_count", len(slots)),
            "slots_preview": list(slots.keys())[:16],
            "mods": sorted(info["mods"])[:6],
            "img": strip_img_name,
        }
        if strip_img_name:
            if tsha:
                topo_anim_counts[tsha] = topo_anim_counts.get(tsha, 0) + 1
            anim_codex.append(entry)
        else:
            orphan_codex.append(entry)

    # Assign deterministic short codes SK-01, SK-02... to unique skeleton topologies sorted by usage
    sorted_topos = sorted(topo_meta.values(), key=lambda x: (-topo_anim_counts.get(x["topo_sha256"], 0), -len(x["names"]), x["topo_sha256"]))
    tsha_to_code = {}
    topo_list = []
    for idx_t, tm in enumerate(sorted_topos, 1):
        code = f"SK-{idx_t:02d}"
        tsha = tm["topo_sha256"]
        tsha_to_code[tsha] = code
        topo_list.append({
            "sk_code": code,
            "topo_sha256": tsha,
            "bone_count": tm["bone_count"],
            "bones_preview": tm["bones"][:12],
            "anim_count": topo_anim_counts.get(tsha, 0),
            "skel_names_count": len(tm["names"]),
            "sample_anims": sorted(tm["names"])[:8],
        })

    for a in anim_codex:
        a["sk_code"] = tsha_to_code.get(a["topo_sha256"], "SK-UNRESOLVED")
    for a in orphan_codex:
        a["sk_code"] = tsha_to_code.get(a["topo_sha256"], "SK-UNRESOLVED")

    # Build codex_topo_index.json by scanning actual Model Codex JSONs (so UI never shows empty topo/category tabs!)
    name_to_tsha = dict(all_name_to_tsha)
    name_to_tsha.update(skel_to_topo)
    cat_topo_counts = {}
    for cat_file in sorted(DATA_DIR.glob("[0-9][0-9]_*.json")):
        cid = cat_file.stem
        meshes = json.loads(cat_file.read_text(encoding="utf-8"))
        counts = {}
        for m in meshes:
            ts = ""
            for sk in m.get("skels", []):
                ts = name_to_tsha.get(sk.lower(), "")
                if ts:
                    break
            if ts:
                counts[ts] = counts.get(ts, 0) + 1
        cat_topo_counts[cid] = counts

    (DATA_DIR / "codex_topo_index.json").write_text(
        json.dumps(cat_topo_counts, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (DATA_DIR / "skeleton_topologies.json").write_text(
        json.dumps(topo_list, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (DATA_DIR / "animations_codex.json").write_text(
        json.dumps(anim_codex, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (DATA_DIR / "orphan_animations.json").write_text(
        json.dumps(orphan_codex, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Animation Codex done! {len(topo_list)} topologies, {len(anim_codex)} canonical sets with previews, {len(orphan_codex)} orphan/strat sets in table!")


if __name__ == "__main__":
    main()
