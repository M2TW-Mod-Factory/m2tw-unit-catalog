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
| 女性獨立（所有模組女性角色與兵模） | [01_female/README.md](01_female/README.md) | 79 | 110 |
| 戰馬與坐騎（戰馬、駱駝、戰象與奇幻坐騎） | [02_mounts/README.md](02_mounts/README.md) | 323 | 1,295 |
| 北歐與西歐文化圈 | [03_northern_western_europe/README.md](03_northern_western_europe/README.md) | 1,896 | 5,151 |
| 南歐與地中海文化圈 | [04_southern_mediterranean/README.md](04_southern_mediterranean/README.md) | 2,080 | 6,717 |
| 東歐與斯拉夫文化圈 | [05_eastern_slavic/README.md](05_eastern_slavic/README.md) | 1,540 | 3,138 |
| 中東、北非與伊斯蘭文化圈 | [06_middle_eastern_islamic/README.md](06_middle_eastern_islamic/README.md) | 754 | 1,941 |
| 東亞與中華文化圈 | [07_east_asian/README.md](07_east_asian/README.md) | 909 | 1,142 |
| 美洲與原住民文化圈 | [08_mesoamerican/README.md](08_mesoamerican/README.md) | 211 | 231 |
| 奇幻與異世界模組（Hyrule / TES / Beleriand / Thera） | [09_fantasy/README.md](09_fantasy/README.md) | 1,732 | 2,645 |
| 其他與共用模型 | [10_other_shared/README.md](10_other_shared/README.md) | 1,180 | 2,172 |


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
