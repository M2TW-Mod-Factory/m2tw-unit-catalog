---
slug: /
sidebar_position: 0
---

# M2TW 全模組兵模與戰馬視覺 Wiki 圖鑑（總目錄）

> 本圖鑑收錄 **30 個 M2TW 模組**去重後共 **10,704 個獨立 Mesh**（合計 **24,542 組**派系皮膚視覺組合）。
> 每個 Mesh 皆獨立成一篇 Wiki `.md` 頁面，內含所有派系皮膚的 **無武裝 T-pose 正背面雙視角**、**頭部變體特寫**、短碼（`M2-00001`）與精準 SHA256。
> 總索引表：[`catalog_index.json`](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_index.json) ｜ [`catalog_index.csv`](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_index.csv)

## 使用說明 / How to Use This Codex

- **圖鑑用途 / Purpose**：本圖鑑收錄 30 個 M2TW 模組去重後的全部兵模與戰馬，每組皆提供 **純素體（無武裝）正面／背面 T-pose**、**多頭盔／臉孔變體特寫**，方便直接比對外觀並挑選可用美術資源。
- **短碼與精準調用 / Short Code & SHA-256 Lookup**：每組視覺搭配皆配有唯一短碼（如 `M2-00001`）與 `combo_sha256`、`mesh_sha256`、`diffuse_sha256`、`att_sha256`。挑選好外觀後，可直接記錄短碼或在 [`catalog_index.json`](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_index.json) / [`catalog_index.csv`](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_index.csv) 查詢對應 SHA-256，匯入 **M2EX-Mod-Factory** 精準組裝模組。
- **欄位說明 / Entry Fields**：
  - **正面／背面 T-pose (Front / Back)**：已剝除武器、盾牌與箭袋，並依 M2TW 雙欄 UV 自動對齊素體與配件貼圖。
  - **頭部／頭盔變體特寫 (Head / Helmet Variants)**：若同一 Mesh 含多個 `head` / `helmet` 變體，將並排顯示特寫縮圖。
  - **可對應骨架與動作 (Skeletons & Animations)**：列出 `modeldb` 綁定骨架與 `descr_skeleton` `.cas` 動作槽。
  - **武裝清單（已隱藏 / Stripped Equipment）**：列出原 Mesh 內建的武器／盾牌子網格與 `att_textures` 配件貼圖路徑。

## 文化圈與分類目錄 / Categories

| 分類 | Wiki 目錄 | 獨立 Mesh 數 | 皮膚組合數 |
|:---|:---|---:|---:|
| 女性獨立（所有模組女性角色與兵模） | [Open Codex / 開啟圖鑑](/?cat=01_female) | 79 | 112 |
| 戰馬與坐騎（純動物／載具骨架） | [Open Codex / 開啟圖鑑](/?cat=02_mounts) | 224 | 1,092 |
| 奇幻非人／怪物（非人形骨架） | [Open Codex / 開啟圖鑑](/?cat=03_fantasy_nonhuman) | 1,045 | 1,741 |
| 奇幻人形（奇幻模組人形骨架） | [Open Codex / 開啟圖鑑](/?cat=04_fantasy_humanoid) | 684 | 1,373 |
| 北歐與西歐文化圈 | [Open Codex / 開啟圖鑑](/?cat=05_northern_western_europe) | 2,035 | 12,988 |
| 南歐與地中海文化圈 | [Open Codex / 開啟圖鑑](/?cat=06_southern_mediterranean) | 1,054 | 2,376 |
| 東歐與斯拉夫文化圈 | [Open Codex / 開啟圖鑑](/?cat=07_eastern_slavic) | 719 | 1,563 |
| 中東、北非與伊斯蘭文化圈 | [Open Codex / 開啟圖鑑](/?cat=08_middle_eastern_islamic) | 487 | 1,350 |
| 東亞與中華文化圈 | [Open Codex / 開啟圖鑑](/?cat=09_east_asian) | 912 | 1,206 |
| 美洲與原住民文化圈 | [Open Codex / 開啟圖鑑](/?cat=10_mesoamerican) | 38 | 55 |
| 其他與共用模型 | [Open Codex / 開啟圖鑑](/?cat=11_other_shared) | 516 | 686 |


---

## Copyright, Credits & Non-Commercial Showcase Notice

1. **Non-Commercial Showcase & Technical Reference**  
   This Wiki (`codex.kiwireich.com`) is a non-commercial visual index and compatibility showcase for **M2EX-Mod-Factory**, intended solely for modders to compare unit/mount appearances, skeletons, and animation slots.
2. **No Original Binary Assets Included**  
   This repository **does NOT contain or distribute** any original `.mesh`, `.texture`, `.dds`, `.tga`, `.cas`, or `.pack` files—only 2D unarmed T-pose preview renders and SHA-256 metadata. Users must legally own *Medieval II: Total War* and obtain mods from their original authors.
3. **Attribution & Ownership**  
   - *Medieval II: Total War* and *Kingdoms* assets belong to **Creative Assembly / SEGA**.  
   - Community mod assets (*1648*, *Bellum Crucis*, *Broken Crescent*, *CRPFR*, *DLV*, *Fall of Constantinople*, *Hansoul*, *Hyrule: Total War*, *Rise of Tang*, *ROCSS*, *Sigh of Empire*, *SSHIP*, *TESTW*, *Thera*, *Tsardoms*, *Wars of Beleriand*, etc.) belong to their respective original authors and teams.
4. **Removal & Contact**  
   If any mod author or rights holder has any concerns, please open a [GitHub Issue](https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/issues) and we will promptly update or remove the relevant entries.
