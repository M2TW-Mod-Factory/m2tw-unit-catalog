import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import extract_mesh_geometry_bytes, is_weapon_kit_group

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
RENDER_BIN = "/home/kiwi/M2TW_Dev/unit_model_catalog/_tools/tpose_render"
OUT_DIR = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
IMG_DIR = OUT_DIR / "images"
IMG_DIR.mkdir(parents=True, exist_ok=True)

ENTRIES_PER_MD = 80

FEMALE_MODELS = {
    "amazzoni", "shield_maiden", "shield_maiden_upg", "hongdengzhao", "taipingwomenhong",
    "women_archers", "redoran_women", "haladin_shieldmaiden", "melian_gen", "loli_musketeers",
    "cum_girls_cav_a_sw_ug0", "nvqinwei", "manzunvbing", "nvbing", "merc_nvbing", "csnvbing",
    "nvcdao", "nvdao", "nvgj", "nvmao", "nvnu", "nvtoumao", "yinfuren", "yinfurenweidui",
    "banshee", "bounded", "drove", "fairy_captain", "fairy_general", "fairy_queen",
    "gohma_captain", "gohma_general", "gohma_queen", "great_fairies", "great_fairya",
    "great_fairyb", "great_fairyc", "great_fairyd", "green_fairy", "heraldseasons",
    "humanoid_fairy", "mad_mystics", "mad_mystics2", "majora_mask", "majora_seeker",
    "mistwalker", "pink_fairy", "radiant", "silent_stalker", "strays", "surveyor",
    "undine", "venus", "veran_fairy", "violet_fairy", "guardian_maidens", "twili_sorceress",
    "wind_witches", "princess_zelda_i", "gerpirate1", "gerudo_captain", "gerudo_general",
    "huskus3", "mount_gerudo", "mount_matriarch", "mount_broodmother",
}

CULTURE_DIRS = {
    "female": ("01_女性獨立_Female", "女性獨立（所有模組女性角色與兵模）"),
    "mounts": ("02_戰馬坐騎_Mounts", "戰馬與坐騎（戰馬、駱駝、戰象與奇幻坐騎）"),
    "northern_western_europe": ("03_北歐與西歐_Northern_Western_Europe", "北歐與西歐文化圈"),
    "southern_mediterranean": ("04_南歐與地中海_Southern_Mediterranean", "南歐與地中海文化圈"),
    "eastern_slavic": ("05_東歐與斯拉夫_Eastern_Slavic", "東歐與斯拉夫文化圈"),
    "middle_eastern_islamic": ("06_中東與伊斯蘭_Middle_Eastern_Islamic", "中東、北非與伊斯蘭文化圈"),
    "east_asian": ("07_東亞與中華_East_Asian", "東亞與中華文化圈"),
    "mesoamerican": ("08_美洲與原住民_Mesoamerican", "美洲與原住民文化圈"),
    "fantasy": ("09_奇幻與異世界_Fantasy", "奇幻與異世界模組（Hyrule / TES / Beleriand / Thera）"),
    "other": ("10_其他與通用_Other_Shared", "其他與共用模型"),
}

FACTION_CULTURE = {
    "england": "northern_western_europe", "scotland": "northern_western_europe",
    "france": "northern_western_europe", "hre": "northern_western_europe",
    "denmark": "northern_western_europe", "norway": "northern_western_europe",
    "ireland": "northern_western_europe", "wales": "northern_western_europe",
    "normans": "northern_western_europe", "saxons": "northern_western_europe",
    "teutonic_order": "northern_western_europe", "sweden": "northern_western_europe",
    "spain": "southern_mediterranean", "portugal": "southern_mediterranean",
    "milan": "southern_mediterranean", "venice": "southern_mediterranean",
    "sicily": "southern_mediterranean", "papal_states": "southern_mediterranean",
    "byzantium": "southern_mediterranean", "aragon": "southern_mediterranean",
    "naples": "southern_mediterranean", "repven": "southern_mediterranean",
    "antioch": "southern_mediterranean", "jerusalem": "southern_mediterranean",
    "russia": "eastern_slavic", "poland": "eastern_slavic", "hungary": "eastern_slavic",
    "novgorod": "eastern_slavic", "lithuania": "eastern_slavic", "kievan_rus": "eastern_slavic",
    "kiev": "eastern_slavic", "serbia": "eastern_slavic", "wallachia": "eastern_slavic",
    "bulgaria": "eastern_slavic", "croatia": "eastern_slavic",
    "moors": "middle_eastern_islamic", "egypt": "middle_eastern_islamic",
    "turks": "middle_eastern_islamic", "mongols": "middle_eastern_islamic",
    "timurids": "middle_eastern_islamic", "cumans": "middle_eastern_islamic",
    "khwarezm": "middle_eastern_islamic", "seljuks": "middle_eastern_islamic",
    "ayyubids": "middle_eastern_islamic", "fatimids": "middle_eastern_islamic",
    "aztecs": "mesoamerican", "mayans": "mesoamerican", "apachean": "mesoamerican",
    "chichimeca": "mesoamerican", "tlaxcalans": "mesoamerican", "tarascans": "mesoamerican",
    "new_spain": "northern_western_europe",
    "tang": "east_asian", "song": "east_asian", "ming": "east_asian",
    "qing": "east_asian", "silla": "east_asian", "tibet": "east_asian",
    "japan": "east_asian", "koryo": "east_asian", "jin": "east_asian",
    "xia": "east_asian", "liao": "east_asian", "daxi": "east_asian",
}

FANTASY_MODS = {"hyrule@11.0", "hyrule@4.7", "testw@2.02.2", "wars_of_beleriand@1.0", "thera@4.0"}
EAST_ASIAN_MODS = {"rise_of_tang@1.0", "hansoul_totalwar@1.0", "sigh_of_empire@1.0"}


def classify_culture(mod_id: str, key: str, faction: str, is_mount: bool, is_fem: bool, unit_cultures: list[str]) -> str:
    if is_fem:
        return "female"
    if is_mount:
        return "mounts"
    if mod_id in FANTASY_MODS:
        return "fantasy"
    if mod_id in EAST_ASIAN_MODS:
        return "east_asian"
    fl = faction.lower()
    if fl in FACTION_CULTURE:
        return FACTION_CULTURE[fl]
    for uc in unit_cultures:
        u = uc.lower()
        if "northern" in u or "barbari" in u:
            return "northern_western_europe"
        if "southern" in u or "mediterranean" in u or "greek" in u:
            return "southern_mediterranean"
        if "eastern" in u or "slavic" in u:
            return "eastern_slavic"
        if "middle_eastern" in u or "african" in u:
            return "middle_eastern_islamic"
        if "mesoamerican" in u or "nativeindian" in u:
            return "mesoamerican"
    return "other"


def decode_texture_bytes(raw: bytes) -> Image.Image:
    dds_idx = raw.find(b"DDS ")
    if dds_idx != -1 and dds_idx <= 128:
        return Image.open(io.BytesIO(raw[dds_idx:])).convert("RGBA")
    return Image.open(io.BytesIO(raw)).convert("RGBA")


_EXTRA_EXCLUDE_GRP_PREFIXES = (
    "attachments",
    "accesories",
    "accessories",
    "sheath",
    "fodero",
    "nozhn",
    "holster",
    "scabbard",
    "svertok",
    "sumka",
    "flaga",
    "flag",
    "banner",
    "dao",
    "pole",
    "stirrup",
    "saddle",
    "cloack",
    "scabard",
    "primarryactive",
    "stirrup",
    "buegel",
    "flask",
    "rapier",
    "ski_",
    "lacci",
    "sangle",
    "arrows",
    "bag",
    "sidearm",
    "kite",
    "madeng",
)
_STRUCTURAL_KEEP_KEYWORDS = (
    "teeth",
    "eye",
    "mouth",
    "neck",
    "collar",
    "face",
    "beard",
    "hair",
    "ear",
    "head",
)


def is_excluded_for_naked_tpose(grp: str, item_name: str) -> bool:
    g = grp.lower()
    n = item_name.lower()
    if is_weapon_kit_group(grp):
        return True
    if g in ("morda",) or n.startswith("mask"):
        return True
    if any(k in n for k in ("knife", "dagger", "sword", "axe", "spear", "bow", "mace", "halberd", "lance", "gun", "musket", "pistol", "javelin", "pike", "arrow", "bolt", "shield", "quiver", "scabbard", "sheath", "fodero", "nozhn", "holster", "svertok", "sumka", "flaga", "banner", "flag", "stirrup", "saddle")):
        return True
    if any(g.startswith(p) for p in _EXTRA_EXCLUDE_GRP_PREFIXES):
        if any(sk in n for sk in _STRUCTURAL_KEEP_KEYWORDS):
            return False
        return True
    return False


def render_job(job: dict) -> tuple[str, bool, str, list[str], list[str]]:
    cid = job["combo_sha256"][:16]
    front_path = IMG_DIR / f"{cid}__front.png"
    back_path = IMG_DIR / f"{cid}__back.png"
    heads_path = IMG_DIR / f"{cid}__heads.png"

    blob_root_map = job["blob_map"]

    def load_blob(sha: str) -> bytes:
        vault = blob_root_map[sha]
        root = "/home/kiwi/M2TW_Dev/asset-vault/objects" if vault == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
        return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()

    try:
        mesh_raw = load_blob(job["mesh_sha256"])
        g = extract_mesh_geometry_bytes(mesh_raw)
        if not g.get("valid"):
            return cid, False, f"invalid_mesh:{g.get('error')}", [], []

        pos = g["positions"]
        uv = list(g["uvs"])
        nrm = g["normals"]
        vcount = g["vertex_count"]

        kept_groups = []
        stripped_weapons = []
        indices = []
        tslots = []
        scaled_verts = set()

        has_att = bool(job.get("att_sha256"))
        im0 = decode_texture_bytes(load_blob(job["diffuse_sha256"]))
        im1 = decode_texture_bytes(load_blob(job["att_sha256"])) if has_att else None

        for grp, items in g["groups"].items():
            if not items:
                continue
            if is_excluded_for_naked_tpose(grp, items[0]["name"]):
                stripped_weapons.append(f"`{grp}` ({', '.join(it['name'] for it in items)})")
                continue
            kept_groups.append(f"`{grp}`: {items[0]['name']}" + (f" (+{len(items)-1})" if len(items) > 1 else ""))
            idxs = items[0]["indices"]
            if not idxs:
                continue
            u_min = min(uv[i * 2] for i in idxs)
            u_max = max(uv[i * 2] for i in idxs)
            slot = 0
            if u_min >= 0.49 and im1 is not None:
                slot = 1
                for i in set(idxs):
                    if i not in scaled_verts:
                        uv[i * 2] = (uv[i * 2] - 0.5) * 2.0
                        scaled_verts.add(i)
            elif u_max <= 0.51:
                for i in set(idxs):
                    if i not in scaled_verts:
                        uv[i * 2] *= 2.0
                        scaled_verts.add(i)
            indices.extend(idxs)
            tslots.extend([slot] * (len(idxs) // 3))

        if not indices:
            return cid, False, "empty_indices", [], []

        if not (front_path.exists() and back_path.exists()):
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
            if im1 is not None:
                base.extend(struct.pack("<II", *im1.size))
                base.extend(im1.tobytes())
            else:
                base.extend(struct.pack("<II", 0, 0))

            w, h, ss = 288, 288, 2
            yf, yb, pitch = (45.0, 225.0, 8.0) if job["is_mount"] else (12.0, 192.0, 6.0)
            for out_p, yaw in [(front_path, yf), (back_path, yb)]:
                if out_p.exists():
                    continue
                payload = bytes(base) + struct.pack("<IIff", w * ss, h * ss, yaw, pitch)
                proc = subprocess.run([RENDER_BIN], input=payload, capture_output=True, check=True)
                Image.frombytes("RGBA", (w * ss, h * ss), proc.stdout).resize((w, h), Image.Resampling.LANCZOS).save(out_p)

        # Head close-up composite strip if multiple head/helmet variants exist
        head_items = []
        for hgrp in ("head", "helmet"):
            if hgrp in g["groups"] and len(g["groups"][hgrp]) > 1:
                head_items = [(hgrp, it) for it in g["groups"][hgrp][:8]]
                break

        if head_items and not job["is_mount"] and not heads_path.exists():
            tiles = []
            uv_h = list(g["uvs"])
            hw, hh, hss = 128, 128, 2
            for hgrp, it in head_items:
                hidx = it["indices"]
                if not hidx:
                    continue
                u_min = min(uv_h[i * 2] for i in hidx)
                u_max = max(uv_h[i * 2] for i in hidx)
                hslot = 0
                uv_local = list(uv_h)
                if u_min >= 0.49 and im1 is not None:
                    hslot = 1
                    for i in set(hidx):
                        uv_local[i * 2] = (uv_local[i * 2] - 0.5) * 2.0
                elif u_max <= 0.51:
                    for i in set(hidx):
                        uv_local[i * 2] *= 2.0
                htslots = [hslot] * (len(hidx) // 3)
                hp = bytearray()
                hp.extend(struct.pack("<I", vcount))
                hp.extend(struct.pack(f"<{len(pos)}f", *pos))
                hp.extend(struct.pack(f"<{len(uv_local)}f", *uv_local))
                hp.extend(struct.pack(f"<{len(nrm)}f", *nrm))
                hp.extend(struct.pack("<I", len(hidx)))
                hp.extend(struct.pack(f"<{len(hidx)}I", *hidx))
                hp.extend(bytes(htslots))
                hp.extend(struct.pack("<II", *im0.size))
                hp.extend(im0.tobytes())
                if im1 is not None:
                    hp.extend(struct.pack("<II", *im1.size))
                    hp.extend(im1.tobytes())
                else:
                    hp.extend(struct.pack("<II", 0, 0))
                hp.extend(struct.pack("<IIff", hw * hss, hh * hss, 14.0, 4.0))
                proc = subprocess.run([RENDER_BIN], input=bytes(hp), capture_output=True, check=True)
                tile = Image.frombytes("RGBA", (hw * hss, hh * hss), proc.stdout).resize((hw, hh), Image.Resampling.LANCZOS)
                draw = ImageDraw.Draw(tile)
                draw.rectangle([2, hh - 16, hw - 2, hh - 2], fill=(20, 24, 30, 200))
                draw.text((5, hh - 14), it["name"][:18], fill=(230, 235, 240, 255))
                tiles.append(tile)
            if tiles:
                strip = Image.new("RGBA", (hw * len(tiles), hh), (30, 34, 42, 255))
                for idx_t, t_im in enumerate(tiles):
                    strip.paste(t_im, (idx_t * hw, 0))
                strip.save(heads_path)

        return cid, True, "ok", kept_groups, stripped_weapons
    except Exception as e:
        return cid, False, str(e), [], []


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    print("Loading file map and blob vaults...")
    file_map = {}
    for mod_id, rel_path, sha in cur.execute("SELECT mod_id, rel_path, sha256 FROM files"):
        norm = rel_path.replace("\\", "/").lower()
        nodata = norm[5:] if norm.startswith("data/") else norm
        file_map[(mod_id, norm)] = sha
        file_map[(mod_id, nodata)] = sha

    blob_vaults = dict(cur.execute("SELECT sha256, vault FROM blobs").fetchall())

    print("Loading skeletons and EDU unit mappings...")
    skel_slots = {}
    for mod_id, key, dj in cur.execute("""
        SELECT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.kind = 'skeleton'
    """):
        sd = json.loads(dj)
        skel_slots[(mod_id, key.lower())] = list(sd.get("slots", {}).keys())

    unit_texts = {}
    for mod_id, key, dj in cur.execute("""
        SELECT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.kind = 'unit_text'
    """):
        unit_texts[(mod_id, key.lower())] = json.loads(dj).get("name", "").strip()

    model_to_units = {}
    for mod_id, key, dj in cur.execute("""
        SELECT DISTINCT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.kind = 'edu'
    """):
        ed = json.loads(dj)
        dk = ed.get("dictionary", "")
        uname = unit_texts.get((mod_id, dk.lower()), dk)
        for am in ed.get("armour_models", []):
            model_to_units.setdefault((mod_id, am.lower()), set()).add(f"{key} ({uname})")
        mt = ed.get("mount", "")
        if mt:
            model_to_units.setdefault((mod_id, mt.lower()), set()).add(f"{key} ({uname})")

    unit_cultures_map = {}
    for (dj,) in cur.execute("SELECT doc_json FROM units"):
        ud = json.loads(dj)
        cts = ud.get("culture_tags", [])
        sm = ud.get("soldier_model", "").lower()
        if sm and cts:
            unit_cultures_map.setdefault(sm, set()).update(cts)
        for am in ud.get("armour_models", []):
            unit_cultures_map.setdefault(am.lower(), set()).update(cts)

    print("Collecting unique (mesh_sha256, diffuse_sha256, att_sha256) combinations...")
    combos = {}
    for mod_id, key, dj in cur.execute("""
        SELECT m.mod_id, m.record_key, c.doc_json
        FROM mod_record_refs m JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.kind = 'modeldb'
    """):
        d = json.loads(dj)
        meshes = [m.replace("\\", "/").lower() for m in d.get("meshes", [])]
        if not meshes:
            continue
        m_sha = file_map.get((mod_id, meshes[0]))
        if not m_sha or m_sha not in blob_vaults:
            continue

        is_mount = key.lower().startswith("mount_") or any(
            k in meshes[0] for k in ("/mounts/", "mount_", "horse", "camel", "elephant")
        )
        is_fem = key.lower() in FEMALE_MODELS or any(
            s.lower() in ("princess", "witch") or "fairy" in s.lower() or "gohma_queen" in s.lower()
            for s in d.get("skeletons", [])
        )

        fac_att_map = {}
        for fa in d.get("faction_attachments", []):
            fac_att_map[fa.get("faction", "").lower()] = fa.get("att_diffuse_path", "").replace("\\", "/").lower()
        default_att = d.get("att_textures", [""])[0].replace("\\", "/").lower() if d.get("att_textures") else ""

        for ft in d.get("faction_textures", []):
            fac = ft.get("faction", "default")
            dp = ft.get("diffuse_path", "").replace("\\", "/").lower()
            np = ft.get("normal_path", "").replace("\\", "/").lower()
            t_sha = file_map.get((mod_id, dp))
            if not t_sha or t_sha not in blob_vaults:
                continue
            n_sha = file_map.get((mod_id, np), "")
            ap = fac_att_map.get(fac.lower(), default_att)
            a_sha = file_map.get((mod_id, ap), "") if ap else ""
            if a_sha not in blob_vaults:
                a_sha = ""

            combo_key = f"{m_sha}:{t_sha}:{a_sha}"
            combo_sha = hashlib.sha256(combo_key.encode()).hexdigest()

            if combo_sha not in combos:
                uc = list(unit_cultures_map.get(key.lower(), []))
                cat = classify_culture(mod_id, key, fac, is_mount, is_fem, uc)
                combos[combo_sha] = {
                    "combo_sha256": combo_sha,
                    "mesh_sha256": m_sha,
                    "diffuse_sha256": t_sha,
                    "att_sha256": a_sha,
                    "normal_sha256": n_sha,
                    "category": cat,
                    "is_mount": is_mount,
                    "is_female": is_fem,
                    "primary_mod": mod_id,
                    "primary_key": key,
                    "primary_faction": fac,
                    "mesh_path": meshes[0],
                    "diffuse_path": dp,
                    "att_path": ap,
                    "skeletons": list(d.get("skeletons", [])),
                    "att_textures": list(d.get("att_textures", [])),
                    "occurrences": set(),
                    "edu_units": set(),
                }
            combos[combo_sha]["occurrences"].add((mod_id, key, fac))
            for u in model_to_units.get((mod_id, key.lower()), ()):
                combos[combo_sha]["edu_units"].add(f"{mod_id}: {u}")

    print(f"Total unique combinations to process: {len(combos)}")

    sorted_combos = sorted(
        combos.values(),
        key=lambda x: (x["category"], x["primary_mod"], x["primary_key"], x["primary_faction"], x["combo_sha256"]),
    )
    for idx, c in enumerate(sorted_combos, 1):
        c["short_code"] = f"M2-{idx:05d}"

    # Prepare jobs for parallel rendering
    jobs = []
    for c in sorted_combos:
        needed_shas = {c["mesh_sha256"], c["diffuse_sha256"]}
        if c["att_sha256"]:
            needed_shas.add(c["att_sha256"])
        jobs.append({
            "combo_sha256": c["combo_sha256"],
            "mesh_sha256": c["mesh_sha256"],
            "diffuse_sha256": c["diffuse_sha256"],
            "att_sha256": c["att_sha256"],
            "is_mount": c["is_mount"],
            "blob_map": {s: blob_vaults[s] for s in needed_shas},
        })

    print("Rendering front/back/heads in parallel (4 workers)...")
    render_meta = {}
    done = 0
    ok_cnt = 0
    with ProcessPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(render_job, j) for j in jobs]
        for f in as_completed(futs):
            cid, ok, msg, kept, stripped = f.result()
            done += 1
            if ok:
                ok_cnt += 1
                render_meta[cid] = (kept, stripped)
            if done % 500 == 0 or done == len(jobs):
                print(f"Progress: {done}/{len(jobs)} (ok={ok_cnt})")

    # Group by (category, mesh_sha256) -> 1 Wiki .md page per mesh!
    by_cat_mesh = {}
    for c in sorted_combos:
        cid = c["combo_sha256"][:16]
        if cid not in render_meta:
            continue
        by_cat_mesh.setdefault(c["category"], {}).setdefault(c["mesh_sha256"], []).append(c)

    index_records = []
    total_combos = sum(len(clist) for mdict in by_cat_mesh.values() for clist in mdict.values())
    total_meshes = sum(len(mdict) for mdict in by_cat_mesh.values())
    master_lines = [
        "# M2TW 全模組兵模與戰馬視覺 Wiki 圖鑑（總目錄）",
        "",
        f"> 本圖鑑收錄 **30 個 M2TW 模組**去重後共 **{total_meshes:,} 個獨立 Mesh**（合計 **{total_combos:,} 組**派系皮膚視覺組合）。",
        "> 每個 Mesh 皆獨立成一篇 Wiki `.md` 頁面，內含所有派系皮膚的 **無武裝 T-pose 正背面雙視角**、**頭部變體特寫**、短碼（`M2-00001`）與精準 SHA256。",
        "> 總索引表：[catalog_index.json](catalog_index.json) ｜ [catalog_index.csv](catalog_index.csv)",
        "",
        "## 文化圈與分類目錄",
        "",
        "| 分類 | Wiki 目錄 | 獨立 Mesh 數 | 皮膚組合數 |",
        "|:---|:---|---:|---:|",
    ]

    def safe_slug(name: str) -> str:
        s = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip()).strip("_")
        return (s or "model")[:48]

    for cat_key, (folder_name, title) in CULTURE_DIRS.items():
        mesh_dict = by_cat_mesh.get(cat_key, {})
        if not mesh_dict:
            continue
        cat_dir = OUT_DIR / folder_name
        cat_dir.mkdir(parents=True, exist_ok=True)
        cat_combo_cnt = sum(len(v) for v in mesh_dict.values())
        master_lines.append(
            f"| {title} | [{folder_name}/README.md]({folder_name}/README.md) | {len(mesh_dict):,} | {cat_combo_cnt:,} |"
        )

        cat_readme = [
            f"# {title}",
            "",
            f"> 共 **{len(mesh_dict):,} 個獨立 Mesh**（**{cat_combo_cnt:,} 組**皮膚組合）｜ [返回總目錄](../00_INDEX_總目錄.md)",
            "",
            "| Mesh 頁面 | 代表短碼 | 皮膚數 | 骨架 | 引用兵種（摘要） |",
            "|:---|:---|---:|:---|:---|",
        ]

        # Sort meshes deterministically by first item's primary_key
        sorted_meshes = sorted(mesh_dict.items(), key=lambda kv: (kv[1][0]["primary_key"].lower(), kv[0]))
        for m_sha, skin_list in sorted_meshes:
            first = skin_list[0]
            md_filename = f"{safe_slug(first['primary_key'])}__{m_sha[:8]}.md"
            md_rel = f"{folder_name}/{md_filename}"

            all_edu = sorted({u for c in skin_list for u in c["edu_units"]})
            edu_preview = ", ".join(all_edu[:3]) + (" ..." if len(all_edu) > 3 else "")
            skels_str = ", ".join(f"`{s}`" for s in first["skeletons"]) if first["skeletons"] else "無"
            code_range = (
                f"`{first['short_code']}`"
                if len(skin_list) == 1
                else f"`{skin_list[0]['short_code']}` ~ `{skin_list[-1]['short_code']}`"
            )
            cat_readme.append(
                f"| [{first['primary_key']}]({md_filename}) | {code_range} | {len(skin_list)} | {skels_str} | {edu_preview or '—'} |"
            )

            lines = [
                f"# `{first['primary_key']}`",
                "",
                f"> **分類**：{title} ｜ **Mesh SHA256**：`{m_sha}` ｜ **收錄皮膚數**：{len(skin_list)} ｜ [返回分類目錄](README.md) ｜ [總目錄](../00_INDEX_總目錄.md)",
                "",
                f"- **Mesh 路徑（LOD0）**：`{first['mesh_path']}`",
                f"- **可對應骨架**：{skels_str}",
                f"- **引用兵種**：{', '.join(all_edu[:10]) if all_edu else '（戰馬／共用模型或僅供 modeldb 調用）'}",
                "",
                "---",
                "",
            ]

            for c in skin_list:
                cid = c["combo_sha256"][:16]
                kept, stripped = render_meta[cid]
                heads_exists = (IMG_DIR / f"{cid}__heads.png").exists()

                occ_list = sorted(c["occurrences"])
                occ_str = ", ".join(f"`{m}`/{k}(`{f}`)" for m, k, f in occ_list[:6])
                if len(occ_list) > 6:
                    occ_str += f" ...（共 {len(occ_list)} 處）"

                skel_info = []
                for sk in c["skeletons"]:
                    slots = skel_slots.get((c["primary_mod"], sk.lower()), [])
                    if slots:
                        prev = ", ".join(f"`{s}`" for s in slots[:8])
                        if len(slots) > 8:
                            prev += f" 等 {len(slots)} 項"
                        skel_info.append(f"`{sk}` ({prev})")
                    else:
                        skel_info.append(f"`{sk}`")

                lines.extend([
                    f"## {c['short_code']}｜派系皮膚：`{c['primary_faction']}`",
                    f"- **短碼**：`{c['short_code']}` ｜ **組合 SHA256**：`{c['combo_sha256']}`",
                    "",
                    "| 正面 T-pose（無武裝） | 背面 T-pose（無武裝） |",
                    "|:---:|:---:|",
                    f"| ![front](../images/{cid}__front.png) | ![back](../images/{cid}__back.png) |",
                    "",
                ])
                if heads_exists:
                    lines.extend([
                        "**頭部／頭盔變體特寫**：",
                        f"![heads](../images/{cid}__heads.png)",
                        "",
                    ])
                lines.extend([
                    "| 項目 | 詳細資料 |",
                    "|:---|:---|",
                    f"| **精準資產 SHA256** | Mesh: `{c['mesh_sha256']}`<br>Diffuse: `{c['diffuse_sha256']}`"
                    + (f"<br>Attachment: `{c['att_sha256']}`" if c["att_sha256"] else "")
                    + (f"<br>Normal: `{c['normal_sha256']}`" if c["normal_sha256"] else "")
                    + " |",
                    f"| **出處** | {occ_str} |",
                    f"| **皮膚路徑** | `{c['diffuse_path']}` |",
                    f"| **素體子網格** | {', '.join(kept)} |",
                    f"| **動作清單** | {'<br>'.join(skel_info) if skel_info else '無'} |",
                    f"| **武裝清單（已隱藏）** | Mesh 內建：{', '.join(stripped) if stripped else '無'}<br>配件貼圖：{', '.join(f'`{a}`' for a in c['att_textures'][:5]) if c['att_textures'] else '無'} |",
                    "",
                    "---",
                    "",
                ])

                index_records.append({
                    "short_code": c["short_code"],
                    "combo_sha256": c["combo_sha256"],
                    "category": c["category"],
                    "md_file": md_rel,
                    "primary_mod": c["primary_mod"],
                    "primary_key": c["primary_key"],
                    "primary_faction": c["primary_faction"],
                    "mesh_sha256": c["mesh_sha256"],
                    "diffuse_sha256": c["diffuse_sha256"],
                    "att_sha256": c["att_sha256"],
                    "normal_sha256": c["normal_sha256"],
                    "skeletons": c["skeletons"],
                })

            (cat_dir / md_filename).write_text("\n".join(lines), encoding="utf-8")

        (cat_dir / "README.md").write_text("\n".join(cat_readme), encoding="utf-8")

    (OUT_DIR / "00_INDEX_總目錄.md").write_text("\n".join(master_lines), encoding="utf-8")
    (OUT_DIR / "catalog_index.json").write_text(json.dumps(index_records, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT_DIR / "catalog_index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "short_code", "combo_sha256", "category", "md_file",
            "primary_mod", "primary_key", "primary_faction",
            "mesh_sha256", "diffuse_sha256", "att_sha256", "normal_sha256", "skeletons"
        ])
        w.writeheader()
        for r in index_records:
            row = dict(r)
            row["skeletons"] = ";".join(r["skeletons"])
            w.writerow(row)

    print("ALL DONE! Total cataloged:", len(index_records))


if __name__ == "__main__":
    main()
