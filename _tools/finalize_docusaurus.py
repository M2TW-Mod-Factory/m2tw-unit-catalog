import json
import shutil
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DOCS = ROOT / "docs"
STATIC = ROOT / "static"
DOCS.mkdir(exist_ok=True)
STATIC.mkdir(exist_ok=True)

# 1. Move images -> static/images
src_img = ROOT / "images"
dst_img = STATIC / "images"
if src_img.exists():
    if dst_img.exists():
        for p in src_img.iterdir():
            shutil.move(str(p), str(dst_img / p.name))
        src_img.rmdir()
    else:
        shutil.move(str(src_img), str(dst_img))

# 2. Move 00_INDEX_總目錄.md -> docs/00_INDEX_總目錄.md with slug: /
idx_src = ROOT / "00_INDEX_總目錄.md"
idx_dst = DOCS / "00_INDEX_總目錄.md"
if idx_src.exists():
    txt = idx_src.read_text(encoding="utf-8")
    if not txt.startswith("---"):
        txt = "---\nslug: /\nsidebar_position: 0\n---\n\n" + txt
    idx_dst.write_text(txt, encoding="utf-8")
    idx_src.unlink()

# 3. Move 01_* .. 10_* -> docs/ and rewrite ../images/ -> /images/
CAT_LABELS = {
    "01_女性獨立_Female": (1, "01 · 女性獨立"),
    "02_戰馬坐騎_Mounts": (2, "02 · 戰馬坐騎"),
    "03_北歐與西歐_Northern_Western_Europe": (3, "03 · 北歐與西歐"),
    "04_南歐與地中海_Southern_Mediterranean": (4, "04 · 南歐與地中海"),
    "05_東歐與斯拉夫_Eastern_Slavic": (5, "05 · 東歐與斯拉夫"),
    "06_中東與伊斯蘭_Middle_Eastern_Islamic": (6, "06 · 中東與伊斯蘭"),
    "07_東亞與中華_East_Asian": (7, "07 · 東亞與中華"),
    "08_美洲與原住民_Mesoamerican": (8, "08 · 美洲與原住民"),
    "09_奇幻與異世界_Fantasy": (9, "09 · 奇幻與異世界"),
    "10_其他與通用_Other_Shared": (10, "10 · 其他與通用"),
}

for folder, (pos, label) in CAT_LABELS.items():
    src_f = ROOT / folder
    dst_f = DOCS / folder
    if src_f.exists():
        if dst_f.exists():
            shutil.rmtree(dst_f)
        shutil.move(str(src_f), str(dst_f))
    if dst_f.exists():
        (dst_f / "_category_.json").write_text(
            json.dumps({"label": label, "position": pos}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        for md in dst_f.glob("*.md"):
            t = md.read_text(encoding="utf-8")
            if "../images/" in t:
                md.write_text(t.replace("../images/", "/images/"), encoding="utf-8")

print("Docusaurus structure finalized!")
