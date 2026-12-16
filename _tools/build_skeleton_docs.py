import json
import sqlite3
from collections import defaultdict
from pathlib import Path

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DATA_DIR = ROOT / "static" / "data"
SKEL_MD = ROOT / "docs" / "skeletons.md"
ANIM_MD = ROOT / "docs" / "animations.md"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Load skeleton definitions & extract animation pack folders from .cas paths
skel_info = {}
anim_packs = defaultdict(lambda: {"clips": set(), "skeletons": set(), "mods": set()})

for mod_id, key, dj in cur.execute("""
    SELECT m.mod_id, m.record_key, c.doc_json
    FROM mod_record_refs m JOIN config_records c ON m.record_sha256 = c.record_sha256
    WHERE m.kind = 'skeleton'
"""):
    sd = json.loads(dj)
    kl = key.lower()
    if kl not in skel_info:
        skel_info[kl] = {
            "name": key,
            "mods": set(),
            "slots": sd.get("slots", {}),
            "packs": set(),
        }
    skel_info[kl]["mods"].add(mod_id)
    slots = sd.get("slots", {})
    if len(slots) > len(skel_info[kl]["slots"]):
        skel_info[kl]["slots"] = slots
    for cas_path in slots.values():
        p = str(cas_path).replace("\\", "/")
        parts = p.split("/")
        # Find folder right after 'animations/'
        pack = ""
        for idx, part in enumerate(parts):
            if part.lower() == "animations" and idx + 1 < len(parts) - 1:
                pack = parts[idx + 1]
                break
        if not pack and len(parts) >= 2:
            pack = parts[-2]
        if pack:
            skel_info[kl]["packs"].add(pack)
            anim_packs[pack.lower()]["name"] = pack
            anim_packs[pack.lower()]["clips"].add(parts[-1])
            anim_packs[pack.lower()]["skeletons"].add(key)
            anim_packs[pack.lower()]["mods"].add(mod_id)

# Count meshes per skeleton across static/data/*.json
skel_mesh_counts = defaultdict(int)
manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
for entry in manifest:
    items = json.loads((DATA_DIR / f"{entry['id']}.json").read_text(encoding="utf-8"))
    for m in items:
        for s in m["skels"]:
            skel_mesh_counts[s.lower()] += 1

# 1. Write docs/skeletons.md (Skeletons & Rig Compatibility)
GROUPS = [
    ("infantry", "步兵近戰骨架 / Infantry Melee Skeletons", lambda s: any(k in s for k in ("swordsman", "spearman", "pikeman", "mace", "axe", "halberd", "knifeman", "2h_", "two_handed", "hoplite")) and "hr_" not in s and "cr_" not in s and "primary" not in s),
    ("ranged", "步兵遠程與火器骨架 / Ranged & Gunpowder Skeletons", lambda s: any(k in s for k in ("bowman", "crossbow", "musket", "javelin", "arquebus", "handgun", "sling", "grenad")) and "hr_" not in s and "cr_" not in s and "primary" not in s),
    ("cavalry", "騎兵與乘員骨架 / Cavalry & Rider Skeletons", lambda s: any(k in s for k in ("mtw2_hr_", "mtw2_cr_", "elephant_crew", "crew"))),
    ("mounts", "戰馬與動物坐騎骨架 / Mount & Animal Skeletons", lambda s: s.startswith("fs_") and "shield" not in s and not any(k in s for k in ("warwagon", "dragon", "ganon", "dekutree", "dodongo", "vaati", "sulkaris"))),
    ("siege", "攻城與工程器具骨架 / Siege & Engineering Skeletons", lambda s: any(k in s for k in ("catapult", "trebuchet", "ballista", "bombard", "mortar", "serpentine", "basilisk", "cannon", "warwagon", "steamtank", "ram", "tower", "ladder"))),
    ("weapons", "武器與盾牌附掛骨架 / Weapon & Shield Attachment Skeletons", lambda s: "primary" in s or "shield" in s or "knife" in s),
    ("fantasy", "奇幻、女性與特殊骨架 / Fantasy, Female & Special Skeletons", lambda s: True),
]

grouped = {gid: [] for gid, _, _ in GROUPS}
all_skels = sorted(set(skel_info.keys()) | set(skel_mesh_counts.keys()))
for sl in all_skels:
    cnt = skel_mesh_counts.get(sl, 0)
    if cnt == 0 and sl not in skel_info:
        continue
    for gid, _, pred in GROUPS:
        if pred(sl):
            grouped[gid].append((sl, cnt))
            break

skel_lines = [
    "---",
    "sidebar_position: 1",
    "---",
    "",
    "# Skeletons & Rig Compatibility / 骨架類型與相容對照",
    "",
    "> **Core Rule / 核心原則**：In M2TW, any `.mesh` built on the same **Rig** (e.g. standard humanoid `humanoid_std`) can apply to **any compatible animation set** for that rig. See [Animation Sets / 動作包目錄](animations.md) for `.cas` clip details.",
    "> 在 M2TW 中，**只要是同一套骨骼架構（Rig）的 `.mesh`（例如標準人形 `humanoid_std`），就可以套用所有相容該骨架的動作**。詳細 `.cas` 動作包請見 [Animation Sets / 動作包目錄](animations.md)。",
    "",
]

for gid, title, _ in GROUPS:
    items = sorted(grouped[gid], key=lambda x: (-x[1], x[0]))
    if not items:
        continue
    skel_lines.extend([
        f"## {title} ({len(items)})",
        "",
        "| Skeleton / 骨架 | Codex Meshes | Compatible Animation Packs / 對應動作包 | Mods / 來源模組 |",
        "|:---|---:|:---|:---|",
    ])
    for sl, cnt in items[:120]:
        info = skel_info.get(sl, {})
        name = info.get("name", sl)
        packs = sorted(info.get("packs", []))
        pack_str = ", ".join(f"`{p}`" for p in packs[:5]) + (f" (+{len(packs)-5})" if len(packs) > 5 else "") if packs else "—"
        mods = sorted(info.get("mods", []))
        mod_str = ", ".join(f"`{m}`" for m in mods[:3]) + (f" (+{len(mods)-3})" if len(mods) > 3 else "") if mods else "—"
        link = f"[`{name}`](/?q={name})" if cnt > 0 else f"`{name}`"
        skel_lines.append(f"| {link} | {cnt:,} | {pack_str} | {mod_str} |")
    if len(items) > 120:
        skel_lines.append(f"\n> *Showing top 120 of {len(items)} skeletons in this group.*")
    skel_lines.append("")

SKEL_MD.write_text("\n".join(skel_lines), encoding="utf-8")

# 2. Write docs/animations.md (Animation Packs)
anim_lines = [
    "---",
    "sidebar_position: 2",
    "---",
    "",
    "# Animation Sets (`.cas` Packs) / 動作包分類目錄",
    "",
    "> Each `.cas` animation folder represents a reusable animation set. Multiple skeletons often share the same `.cas` movement/combat clips.",
    "> 每個 `.cas` 動作資料夾代表一組可重用的動作包；多個骨架常會共用同一套移動／戰鬥 `.cas` 動作。",
    "",
    "| Animation Pack / 動作包 | `.cas` Clips | Bound Skeletons / 綁定骨架 | Sample Clips / 動作範例 |",
    "|:---|---:|:---|:---|",
]

sorted_packs = sorted(anim_packs.values(), key=lambda x: (-len(x["skeletons"]), -len(x["clips"]), x.get("name", "")))
for pk in sorted_packs[:200]:
    pname = pk.get("name", "")
    sks = sorted(pk["skeletons"])
    sk_str = ", ".join(f"[`{s}`](/?q={s})" for s in sks[:6]) + (f" (+{len(sks)-6})" if len(sks) > 6 else "")
    clips = sorted(pk["clips"])
    cl_str = ", ".join(f"`{c}`" for c in clips[:4]) + (f" ..." if len(clips) > 4 else "")
    anim_lines.append(f"| `{pname}` | {len(clips)} | {sk_str} | {cl_str} |")

ANIM_MD.write_text("\n".join(anim_lines), encoding="utf-8")
print(f"Generated {SKEL_MD.name} ({len(all_skels)} skeletons) & {ANIM_MD.name} ({len(anim_packs)} packs)!")
