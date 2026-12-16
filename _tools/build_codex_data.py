import json
import re
import shutil
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DOCS = ROOT / "docs"
CATALOG_MD = ROOT / "catalog_md"
DATA_DIR = ROOT / "static" / "data"
IMG_DIR = ROOT / "static" / "images"
DATA_DIR.mkdir(parents=True, exist_ok=True)
CATALOG_MD.mkdir(parents=True, exist_ok=True)

CAT_INFO = [
    ("01_female", "female", "01 · Female / 女性獨立"),
    ("02_mounts", "mounts", "02 · Mounts / 戰馬坐騎"),
    ("03_northern_western_europe", "northern_western_europe", "03 · N. & W. Europe / 北歐與西歐"),
    ("04_southern_mediterranean", "southern_mediterranean", "04 · S. Europe & Med. / 南歐與地中海"),
    ("05_eastern_slavic", "eastern_slavic", "05 · E. Europe & Slavic / 東歐與斯拉夫"),
    ("06_middle_eastern_islamic", "middle_eastern_islamic", "06 · Middle East / 中東與伊斯蘭"),
    ("07_east_asian", "east_asian", "07 · East Asia / 東亞與中華"),
    ("08_mesoamerican", "mesoamerican", "08 · Mesoamerica / 美洲與原住民"),
    ("09_fantasy", "fantasy", "09 · Fantasy / 奇幻與異世界"),
    ("10_other_shared", "other", "10 · Other & Shared / 其他與通用"),
]

# Load master index
index_rows = json.loads((ROOT / "catalog_index.json").read_text(encoding="utf-8"))
by_combo = {r["combo_sha256"]: r for r in index_rows}

# Parse extra fields (mesh_path, diffuse_path, edu_units, kept, stripped, skel_info) from existing .md files
extra_by_combo = {}
mesh_path_by_mesh = {}
edu_by_mesh = {}

for folder, _, _ in CAT_INFO:
    fdir = DOCS / folder
    if not fdir.exists():
        fdir = CATALOG_MD / folder
    if not fdir.exists():
        continue
    for md in fdir.glob("*.md"):
        if md.name == "README.md":
            continue
        txt = md.read_text(encoding="utf-8")
        m_sha = re.search(r"\*\*Mesh SHA256\*\*：`([0-9a-f]{64})`", txt)
        m_path = re.search(r"- \*\*Mesh 路徑（LOD0）\*\*：`([^`]+)`", txt)
        m_edu = re.search(r"- \*\*引用兵種\*\*：([^\n]+)", txt)
        if m_sha:
            ms = m_sha.group(1)
            if m_path:
                mesh_path_by_mesh[ms] = m_path.group(1)
            if m_edu:
                edu_by_mesh[ms] = m_edu.group(1).strip()

        # Split sections per skin
        sections = re.split(r"\n## (M2-\d{5})｜", txt)
        for i in range(1, len(sections), 2):
            sec = sections[i + 1]
            c_m = re.search(r"\*\*組合 SHA256\*\*：`([0-9a-f]{64})`", sec)
            if not c_m:
                continue
            csha = c_m.group(1)
            src_m = re.search(r"\| \*\*出處\*\* \| ([^\n]+) \|", sec)
            dp_m = re.search(r"\| \*\*皮膚路徑\*\* \| `([^`]+)` \|", sec)
            sub_m = re.search(r"\| \*\*素體子網格\*\* \| ([^\n]+) \|", sec)
            act_m = re.search(r"\| \*\*動作清單\*\* \| ([^\n]+) \|", sec)
            wep_m = re.search(r"\| \*\*武裝清單（已隱藏）\*\* \| ([^\n]+) \|", sec)
            extra_by_combo[csha] = {
                "occ": src_m.group(1) if src_m else "",
                "dp": dp_m.group(1) if dp_m else "",
                "sub": sub_m.group(1) if sub_m else "",
                "act": act_m.group(1) if act_m else "",
                "wep": wep_m.group(1) if wep_m else "",
            }

# Group by category -> mesh_sha256
cat_meshes = {folder: {} for folder, _, _ in CAT_INFO}
cat_key_to_folder = {ckey: folder for folder, ckey, _ in CAT_INFO}

for r in index_rows:
    folder = cat_key_to_folder.get(r["category"], "10_other_shared")
    msha = r["mesh_sha256"]
    cid = r["combo_sha256"][:16]
    ex = extra_by_combo.get(r["combo_sha256"], {})
    skin_obj = {
        "code": r["short_code"],
        "csha": r["combo_sha256"],
        "cid": cid,
        "mod": r["primary_mod"],
        "fac": r["primary_faction"],
        "dsha": r["diffuse_sha256"],
        "asha": r["att_sha256"],
        "nsha": r["normal_sha256"],
        "dp": ex.get("dp", ""),
        "occ": ex.get("occ", ""),
        "sub": ex.get("sub", ""),
        "act": ex.get("act", ""),
        "wep": ex.get("wep", ""),
        "heads": (IMG_DIR / f"{cid}__heads.webp").exists(),
    }
    mdict = cat_meshes[folder]
    if msha not in mdict:
        mdict[msha] = {
            "msha": msha,
            "m8": msha[:8],
            "key": r["primary_key"],
            "mp": mesh_path_by_mesh.get(msha, ""),
            "skels": r["skeletons"],
            "edu": edu_by_mesh.get(msha, ""),
            "md": r["md_file"].split("/", 1)[-1],
            "skins": [],
        }
    mdict[msha]["skins"].append(skin_obj)

manifest = []
for folder, ckey, label in CAT_INFO:
    meshes = sorted(cat_meshes[folder].values(), key=lambda x: (x["key"].lower(), x["m8"]))
    combo_cnt = sum(len(m["skins"]) for m in meshes)
    out_json = DATA_DIR / f"{folder}.json"
    out_json.write_text(json.dumps(meshes, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    manifest.append({
        "id": folder,
        "label": label,
        "meshes": len(meshes),
        "combos": combo_cnt,
        "size_kb": round(out_json.stat().st_size / 1024),
    })
    print(f"Wrote {out_json.name}: {len(meshes)} meshes, {combo_cnt} combos ({out_json.stat().st_size // 1024} KB)")

(DATA_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

# Move docs/01_* .. 10_* -> catalog_md/
for folder, _, _ in CAT_INFO:
    src = DOCS / folder
    dst = CATALOG_MD / folder
    if src.exists():
        if dst.exists():
            shutil.rmtree(dst)
        shutil.move(str(src), str(dst))

print("Moved docs/01..10 -> catalog_md/ and generated static/data/*.json!")
