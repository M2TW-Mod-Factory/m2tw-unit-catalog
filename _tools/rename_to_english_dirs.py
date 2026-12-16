import shutil
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DOCS = ROOT / "docs"

RENAME_MAP = {
    "01_女性獨立_Female": "01_female",
    "02_戰馬坐騎_Mounts": "02_mounts",
    "03_北歐與西歐_Northern_Western_Europe": "03_northern_western_europe",
    "04_南歐與地中海_Southern_Mediterranean": "04_southern_mediterranean",
    "05_東歐與斯拉夫_Eastern_Slavic": "05_eastern_slavic",
    "06_中東與伊斯蘭_Middle_Eastern_Islamic": "06_middle_eastern_islamic",
    "07_東亞與中華_East_Asian": "07_east_asian",
    "08_美洲與原住民_Mesoamerican": "08_mesoamerican",
    "09_奇幻與異世界_Fantasy": "09_fantasy",
    "10_其他與通用_Other_Shared": "10_other_shared",
}

for old, new in RENAME_MAP.items():
    op = DOCS / old
    np = DOCS / new
    if op.exists():
        if np.exists():
            shutil.rmtree(np)
        op.rename(np)

for md in DOCS.rglob("*.md"):
    t = md.read_text(encoding="utf-8")
    changed = False
    if "00_INDEX_總目錄.md" in t:
        t = t.replace("00_INDEX_總目錄.md", "00_index.md")
        changed = True
    for old, new in RENAME_MAP.items():
        if old in t:
            t = t.replace(old, new)
            changed = True
    if changed:
        md.write_text(t, encoding="utf-8")

old_idx = DOCS / "00_INDEX_總目錄.md"
new_idx = DOCS / "00_index.md"
if old_idx.exists():
    old_idx.rename(new_idx)

txt = new_idx.read_text(encoding="utf-8")
guide = """## 使用說明 / How to Use This Codex

- **圖鑑用途 / Purpose**：本圖鑑收錄 30 個 M2TW 模組去重後的全部兵模與戰馬，每組皆提供 **純素體（無武裝）正面／背面 T-pose**、**多頭盔／臉孔變體特寫**，方便直接比對外觀並挑選可用美術資源。
- **短碼與精準調用 / Short Code & SHA-256 Lookup**：每組視覺搭配皆配有唯一短碼（如 `M2-00001`）與 `combo_sha256`、`mesh_sha256`、`diffuse_sha256`、`att_sha256`。挑選好外觀後，可直接記錄短碼或在 [`catalog_index.json`](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_index.json) / [`catalog_index.csv`](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_index.csv) 查詢對應 SHA-256，匯入 **M2EX-Mod-Factory** 精準組裝模組。
- **欄位說明 / Entry Fields**：
  - **正面／背面 T-pose (Front / Back)**：已剝除武器、盾牌與箭袋，並依 M2TW 雙欄 UV 自動對齊素體與配件貼圖。
  - **頭部／頭盔變體特寫 (Head / Helmet Variants)**：若同一 Mesh 含多個 `head` / `helmet` 變體，將並排顯示特寫縮圖。
  - **可對應骨架與動作 (Skeletons & Animations)**：列出 `modeldb` 綁定骨架與 `descr_skeleton` `.cas` 動作槽。
  - **武裝清單（已隱藏 / Stripped Equipment）**：列出原 Mesh 內建的武器／盾牌子網格與 `att_textures` 配件貼圖路徑。

"""

if "## 使用說明 / How to Use This Codex" not in txt:
    txt = txt.replace("## 文化圈與分類目錄", guide + "## 文化圈與分類目錄 / Categories")
    new_idx.write_text(txt, encoding="utf-8")

print("Renamed folders to pure English & added bilingual guide!")
