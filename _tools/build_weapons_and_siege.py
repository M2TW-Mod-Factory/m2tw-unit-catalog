import hashlib
import io
import json
import re
import sqlite3
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import extract_mesh_geometry_bytes, is_weapon_kit_group

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
RENDER_BIN = "/home/kiwi/M2TW_Dev/unit_model_catalog/_tools/tpose_render"
ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
IMG_DIR = ROOT / "static" / "images"
DATA_DIR = ROOT / "static" / "data"

WAGON_SKEL_PREFIXES = ("fs_warwagon", "fs_slof_wagon", "fs_goron_ram", "fs_steamtank", "fs_chariot")


def decode_texture_bytes(raw: bytes) -> Image.Image:
    dds_idx = raw.find(b"DDS ")
    if dds_idx != -1 and dds_idx <= 128:
        return Image.open(io.BytesIO(raw[dds_idx:])).convert("RGBA")
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def render_submesh_job(job: dict) -> tuple[str, bool, str]:
    cid = job["cid"]
    front_p = IMG_DIR / f"{cid}__front.webp"
    back_p = IMG_DIR / f"{cid}__back.webp"
    if front_p.exists() and (not job["need_back"] or back_p.exists()):
        return cid, True, "cached"

    blob_map = job["blob_map"]

    def load_blob(sha: str) -> bytes:
        vault = blob_map[sha]
        root = "/home/kiwi/M2TW_Dev/asset-vault/objects" if vault == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
        return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()

    try:
        g = extract_mesh_geometry_bytes(load_blob(job["mesh_sha256"]))
        if not g.get("valid"):
            return cid, False, "invalid_mesh"
        pos = g["positions"]
        uv = list(g["uvs"])
        nrm = g["normals"]
        vcount = g["vertex_count"]

        indices = []
        if job["mode"] == "siege":
            for grp, items in g["groups"].items():
                if items:
                    indices.extend(items[0]["indices"])
        else:
            grp = job["group"]
            item_idx = job["item_idx"]
            items = g["groups"].get(grp, [])
            if item_idx >= len(items):
                return cid, False, "missing_item"
            indices = list(items[item_idx]["indices"])

        if not indices:
            return cid, False, "empty_indices"

        u_min = min(uv[i * 2] for i in indices)
        u_max = max(uv[i * 2] for i in indices)
        if u_min >= 0.49:
            for i in set(indices):
                uv[i * 2] = (uv[i * 2] - 0.5) * 2.0
        elif u_max <= 0.51:
            for i in set(indices):
                uv[i * 2] *= 2.0

        im0 = decode_texture_bytes(load_blob(job["tex_sha256"]))
        tslots = [0] * (len(indices) // 3)

        base = bytearray()
        base.extend(struct.pack("<I", vcount))
        base.extend(struct.pack(f"<{len(pos)}f", *pos))
        base.extend(struct.pack(f"<{len(uv)}f", *uv))
        base.extend(struct.pack(f"<{len(nrm)}f", *nrm))
        base.extend(struct.pack("<I", len(indices)))
        base.extend(struct.pack(f"<{len(indices)}I", *indices))
        base.extend(bytes(tslots))
        base.extend(struct.pack("<II", *im0.size))
        base.extend(im0.tobytes())
        base.extend(struct.pack("<II", 0, 0))

        w, h, ss = (288, 288, 2) if job["mode"] == "siege" else (240, 240, 2)
        views = [(front_p, 38.0, 12.0), (back_p, 218.0, 12.0)] if job["need_back"] else [(front_p, 32.0, 14.0)]
        for out_p, yaw, pitch in views:
            if out_p.exists():
                continue
            payload = bytes(base) + struct.pack("<IIff", w * ss, h * ss, yaw, pitch)
            proc = subprocess.run([RENDER_BIN], input=payload, capture_output=True, check=True)
            im = Image.frombytes("RGBA", (w * ss, h * ss), proc.stdout).resize((w, h), Image.Resampling.LANCZOS)
            im.save(out_p, "WEBP", quality=82, method=4)

        return cid, True, "ok"
    except Exception as e:
        return cid, False, str(e)


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    file_map = {}
    for mod_id, rel_path, sha in cur.execute("SELECT mod_id, rel_path, sha256 FROM files"):
        norm = rel_path.replace("\\", "/").lower()
        nodata = norm[5:] if norm.startswith("data/") else norm
        file_map[(mod_id, norm)] = sha
        file_map[(mod_id, nodata)] = sha
    blob_vaults = dict(cur.execute("SELECT sha256, vault FROM blobs").fetchall())

    def load_blob_main(sha: str) -> bytes:
        vault = blob_vaults[sha]
        root = "/home/kiwi/M2TW_Dev/asset-vault/objects" if vault == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
        return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()

    # --- LAYER 2: SIEGE ENGINES & ENGINEERING ---
    print("Collecting siege engines & engineering equipment...")
    mounts_list = json.loads((DATA_DIR / "02_mounts.json").read_text(encoding="utf-8"))
    kept_mounts = []
    siege_meshes = {}

    for m in mounts_list:
        skels = [s.lower() for s in m["skels"]]
        if any(s.startswith(WAGON_SKEL_PREFIXES) for s in skels) or any(k in m["key"].lower() for k in ("wagon", "warcarro", "chariot", "_ram")):
            siege_meshes[m["msha"]] = m
        else:
            kept_mounts.append(m)

    (DATA_DIR / "02_mounts.json").write_text(json.dumps(kept_mounts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Add engine & mounted_engine records
    siege_jobs = []
    engine_entries = {}
    for mod_id, key, dj in cur.execute("""
        SELECT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.kind IN ('engine', 'mounted_engine')
    """):
        d = json.loads(dj)
        norm = d.get("model_groups", {}).get("normal", {})
        if not isinstance(norm, dict) or not norm.get("meshes"):
            continue
        mp = norm["meshes"][0].get("path", "").replace("\\", "/").lower()
        if not mp.endswith(".mesh"):
            continue
        msha = file_map.get((mod_id, mp))
        if not msha or msha not in blob_vaults:
            continue

        # Find diffuse texture embedded in .mesh
        raw = load_blob_main(msha)
        tex_refs = [x.decode("ascii", errors="ignore").replace("\\", "/").lower() for x in re.findall(rb"[A-Za-z0-9_./\\-]+\.texture", raw)]
        tsha = ""
        tp_used = ""
        for tr in tex_refs:
            if any(k in tr for k in ("bump", "norm", "overlay", "shadow")):
                continue
            cand = file_map.get((mod_id, tr))
            if cand and cand in blob_vaults:
                tsha = cand
                tp_used = tr
                break
        if not tsha:
            continue

        csha = hashlib.sha256(f"siege:{msha}:{tsha}".encode()).hexdigest()
        cid = csha[:16]
        skel = norm.get("skeleton", "")
        if msha not in engine_entries:
            engine_entries[msha] = {
                "msha": msha,
                "m8": msha[:8],
                "key": key,
                "mp": mp,
                "skels": [skel] if skel else [],
                "edu": f"Class: {d.get('class', 'siege')}",
                "md": "",
                "skins": {},
            }
        if cid not in engine_entries[msha]["skins"]:
            engine_entries[msha]["skins"][cid] = {
                "code": "",
                "csha": csha,
                "cid": cid,
                "mod": mod_id,
                "fac": d.get("culture", "shared") or "shared",
                "dsha": tsha,
                "asha": "",
                "nsha": "",
                "dp": tp_used,
                "occ": f"`{mod_id}`/{key}",
                "sub": "siege_normal",
                "act": skel,
                "wep": "—",
                "heads": False,
            }
            siege_jobs.append({
                "cid": cid,
                "mode": "siege",
                "mesh_sha256": msha,
                "tex_sha256": tsha,
                "need_back": True,
                "blob_map": {msha: blob_vaults[msha], tsha: blob_vaults[tsha]},
            })

    # Merge wagons from mounts + engine_entries
    siege_list = list(siege_meshes.values())
    s_idx = 1
    for m in siege_list:
        for s in m["skins"]:
            s["code"] = f"M2-S{s_idx:04d}"
            s_idx += 1
    for msha, em in sorted(engine_entries.items(), key=lambda kv: kv[1]["key"].lower()):
        skins = list(em["skins"].values())
        for s in skins:
            s["code"] = f"M2-S{s_idx:04d}"
            s_idx += 1
        em["skins"] = skins
        siege_list.append(em)

    print(f"Siege engines collected: {len(siege_list)} meshes, {len(siege_jobs)} new renders")

    # --- LAYER 3: WEAPONS & SHIELDS ---
    print("Collecting unique weapons & shields from modeldb...")
    index_rows = json.loads((ROOT / "catalog_index.json").read_text(encoding="utf-8"))
    # Deduplicate by (mesh_sha256, att_or_diffuse_sha256)
    seen_mesh_att = {}
    for r in index_rows:
        tsha = r["att_sha256"] or r["diffuse_sha256"]
        if not tsha or tsha not in blob_vaults or r["mesh_sha256"] not in blob_vaults:
            continue
        k = (r["mesh_sha256"], tsha)
        if k not in seen_mesh_att:
            seen_mesh_att[k] = r

    weapon_jobs = []
    weapon_groups = {}
    seen_weapon_sig = set()

    for (msha, tsha), r in seen_mesh_att.items():
        try:
            g = extract_mesh_geometry_bytes(load_blob_main(msha))
        except Exception:
            continue
        if not g.get("valid"):
            continue
        for grp, items in g["groups"].items():
            if not is_weapon_kit_group(grp):
                continue
            for idx_it, it in enumerate(items):
                # Normalize weapon name to avoid 500 identical copies of sword primary_22
                wname = it["name"].strip()
                norm_name = re.sub(r"[_ ]\d+$", "", wname.lower())
                sig = (norm_name, it["tri_count"], tsha)
                if sig in seen_weapon_sig:
                    continue
                seen_weapon_sig.add(sig)

                csha = hashlib.sha256(f"wep:{msha}:{grp}:{wname}:{tsha}".encode()).hexdigest()
                cid = csha[:16]
                wcat = "shield" if "shield" in grp.lower() or "buckler" in grp.lower() else ("quiver" if "quiv" in grp.lower() or "bolt" in grp.lower() else "weapon")

                if norm_name not in weapon_groups:
                    weapon_groups[norm_name] = {
                        "msha": msha,
                        "m8": cid[:8],
                        "key": norm_name or wname,
                        "mp": r["primary_key"],
                        "skels": [wcat, grp],
                        "edu": f"From {r['primary_mod']} ({r['primary_key']})",
                        "md": "",
                        "skins": [],
                    }
                weapon_groups[norm_name]["skins"].append({
                    "code": "",
                    "csha": csha,
                    "cid": cid,
                    "mod": r["primary_mod"],
                    "fac": r["primary_faction"],
                    "dsha": tsha,
                    "asha": "",
                    "nsha": "",
                    "dp": f"{grp}/{wname} ({it['tri_count']} tris)",
                    "occ": f"`{r['primary_mod']}`/{r['primary_key']}(`{r['primary_faction']}`)",
                    "sub": f"{grp}: {wname}",
                    "act": wcat,
                    "wep": f"{it['tri_count']} triangles",
                    "heads": False,
                })
                weapon_jobs.append({
                    "cid": cid,
                    "mode": "weapon",
                    "mesh_sha256": msha,
                    "tex_sha256": tsha,
                    "group": grp,
                    "item_idx": idx_it,
                    "need_back": False,
                    "blob_map": {msha: blob_vaults[msha], tsha: blob_vaults[tsha]},
                })

    weapon_list = sorted(weapon_groups.values(), key=lambda x: (x["key"], x["m8"]))
    w_idx = 1
    for wm in weapon_list:
        for s in wm["skins"]:
            s["code"] = f"M2-W{w_idx:05d}"
            w_idx += 1

    print(f"Weapons/shields collected: {len(weapon_list)} weapon groups, {len(weapon_jobs)} renders")

    all_jobs = siege_jobs + weapon_jobs
    done = 0
    ok_cids = set()
    with ProcessPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(render_submesh_job, j) for j in all_jobs]
        for f in as_completed(futs):
            cid, ok, msg = f.result()
            done += 1
            if ok:
                ok_cids.add(cid)
            if done % 500 == 0 or done == len(all_jobs):
                print(f"Layer 2+3 render progress: {done}/{len(all_jobs)} (ok={len(ok_cids)})")

    # Filter out failed renders from new entries
    for em in siege_list:
        if em in engine_entries.values():
            em["skins"] = [s for s in em["skins"] if s["cid"] in ok_cids]
    siege_list = [m for m in siege_list if m["skins"]]

    for wm in weapon_list:
        wm["skins"] = [s for s in wm["skins"] if s["cid"] in ok_cids]
    weapon_list = [m for m in weapon_list if m["skins"]]

    (DATA_DIR / "12_siege_engines.json").write_text(json.dumps(siege_list, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA_DIR / "13_weapons_shields.json").write_text(json.dumps(weapon_list, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Update manifest.json
    manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest = [x for x in manifest if x["id"] not in ("12_siege_engines", "13_weapons_shields")]
    for x in manifest:
        if x["id"] == "02_mounts":
            x["meshes"] = len(kept_mounts)
            x["combos"] = sum(len(m["skins"]) for m in kept_mounts)
            x["size_kb"] = round((DATA_DIR / "02_mounts.json").stat().st_size / 1024)

    manifest.append({
        "id": "12_siege_engines",
        "label": "12 · Siege & Engineering / 攻城與工程器具",
        "meshes": len(siege_list),
        "combos": sum(len(m["skins"]) for m in siege_list),
        "size_kb": round((DATA_DIR / "12_siege_engines.json").stat().st_size / 1024),
    })
    manifest.append({
        "id": "13_weapons_shields",
        "label": "13 · Weapons & Shields / 武器與盾牌",
        "meshes": len(weapon_list),
        "combos": sum(len(m["skins"]) for m in weapon_list),
        "size_kb": round((DATA_DIR / "13_weapons_shields.json").stat().st_size / 1024),
    })
    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL LAYER 2 + 3 DONE!")


if __name__ == "__main__":
    main()
