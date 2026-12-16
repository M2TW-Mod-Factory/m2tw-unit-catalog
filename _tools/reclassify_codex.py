import json
import sqlite3
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DATA_DIR = ROOT / "static" / "data"
DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
rig_map = dict(cur.execute("SELECT sha256, rig_family FROM assets WHERE rig_family IS NOT NULL").fetchall())

unit_cultures_map = {}
for (dj,) in cur.execute("SELECT doc_json FROM units"):
    ud = json.loads(dj)
    cts = ud.get("culture_tags", [])
    sm = ud.get("soldier_model", "").lower()
    if sm and cts:
        unit_cultures_map.setdefault(sm, set()).update(cts)
    for am in ud.get("armour_models", []):
        unit_cultures_map.setdefault(am.lower(), set()).update(cts)

MOUNT_SKEL_PREFIXES = (
    "fs_horse", "fs_heavy_horse", "fs_fast_horse", "fs_camel", "fs_african_elephant",
    "fs_asian_elephant", "fs_forest_elephant", "fs_war_elephant", "fs_gohma_big_spider",
    "fs_warwagon", "fs_warg", "fs_boar", "fs_wolf", "fs_bear", "fs_stag", "fs_goat",
    "fs_chariot", "fs_stalhound",
)
RIDER_OR_HUMAN_SKELS = (
    "swordsman", "spearman", "bowman", "crossbow", "musket", "pikeman", "javelin",
    "knifeman", "halberd", "mace", "two_handed", "2h_", "mtw2_hr_", "mtw2_cr_", "crew",
)
FANTASY_MODS = {"hyrule@11.0", "hyrule@4.7", "testw@2.02.2", "wars_of_beleriand@1.0", "thera@4.0"}
EAST_ASIAN_MODS = {"rise_of_tang@1.0", "hansoul_totalwar@1.0", "sigh_of_empire@1.0"}

FACTION_CULTURE = {
    "england": "05_northern_western_europe", "scotland": "05_northern_western_europe",
    "france": "05_northern_western_europe", "hre": "05_northern_western_europe",
    "denmark": "05_northern_western_europe", "norway": "05_northern_western_europe",
    "ireland": "05_northern_western_europe", "wales": "05_northern_western_europe",
    "normans": "05_northern_western_europe", "saxons": "05_northern_western_europe",
    "teutonic_order": "05_northern_western_europe", "sweden": "05_northern_western_europe",
    "new_spain": "05_northern_western_europe",
    "spain": "06_southern_mediterranean", "portugal": "06_southern_mediterranean",
    "milan": "06_southern_mediterranean", "venice": "06_southern_mediterranean",
    "sicily": "06_southern_mediterranean", "papal_states": "06_southern_mediterranean",
    "byzantium": "06_southern_mediterranean", "aragon": "06_southern_mediterranean",
    "naples": "06_southern_mediterranean", "repven": "06_southern_mediterranean",
    "antioch": "06_southern_mediterranean", "jerusalem": "06_southern_mediterranean",
    "russia": "07_eastern_slavic", "poland": "07_eastern_slavic", "hungary": "07_eastern_slavic",
    "novgorod": "07_eastern_slavic", "lithuania": "07_eastern_slavic", "kievan_rus": "07_eastern_slavic",
    "kiev": "07_eastern_slavic", "serbia": "07_eastern_slavic", "wallachia": "07_eastern_slavic",
    "bulgaria": "07_eastern_slavic", "croatia": "07_eastern_slavic",
    "moors": "08_middle_eastern_islamic", "egypt": "08_middle_eastern_islamic",
    "turks": "08_middle_eastern_islamic", "mongols": "08_middle_eastern_islamic",
    "timurids": "08_middle_eastern_islamic", "cumans": "08_middle_eastern_islamic",
    "khwarezm": "08_middle_eastern_islamic", "seljuks": "08_middle_eastern_islamic",
    "ayyubids": "08_middle_eastern_islamic", "fatimids": "08_middle_eastern_islamic",
    "tang": "09_east_asian", "song": "09_east_asian", "ming": "09_east_asian",
    "qing": "09_east_asian", "silla": "09_east_asian", "tibet": "09_east_asian",
    "japan": "09_east_asian", "koryo": "09_east_asian", "jin": "09_east_asian",
    "xia": "09_east_asian", "liao": "09_east_asian", "daxi": "09_east_asian",
    "aztecs": "10_mesoamerican", "mayans": "10_mesoamerican", "apachean": "10_mesoamerican",
    "chichimeca": "10_mesoamerican", "tlaxcalans": "10_mesoamerican", "tarascans": "10_mesoamerican",
}

CATS = [
    ("01_female", "01 · Female / 女性獨立"),
    ("02_mounts", "02 · Mounts / 戰馬坐騎"),
    ("03_fantasy_nonhuman", "03 · Fantasy Non-Human / 奇幻非人"),
    ("04_fantasy_humanoid", "04 · Fantasy Humanoid / 奇幻人形"),
    ("05_northern_western_europe", "05 · N. & W. Europe / 北歐與西歐"),
    ("06_southern_mediterranean", "06 · S. Europe & Med. / 南歐與地中海"),
    ("07_eastern_slavic", "07 · E. Europe & Slavic / 東歐與斯拉夫"),
    ("08_middle_eastern_islamic", "08 · Middle East / 中東與伊斯蘭"),
    ("09_east_asian", "09 · East Asia / 東亞與中華"),
    ("10_mesoamerican", "10 · Mesoamerica / 美洲與原住民"),
    ("11_other_shared", "11 · Other & Shared / 其他與通用"),
]

# Load all existing meshes from static/data/*.json, merging skins if msha appeared in multiple buckets
old_manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
all_meshes = {}
female_mshas = set()
for entry in old_manifest:
    items = json.loads((DATA_DIR / f"{entry['id']}.json").read_text(encoding="utf-8"))
    for m in items:
        if entry["id"] == "01_female":
            female_mshas.add(m["msha"])
        if m["msha"] not in all_meshes:
            all_meshes[m["msha"]] = m
        else:
            existing_cids = {s["cid"] for s in all_meshes[m["msha"]]["skins"]}
            for s in m["skins"]:
                if s["cid"] not in existing_cids:
                    all_meshes[m["msha"]]["skins"].append(s)
                    existing_cids.add(s["cid"])

# Delete old data json files
for p in DATA_DIR.glob("*.json"):
    p.unlink()

def classify(m: dict) -> str:
    msha = m["msha"]
    key = m["key"].lower()
    skels = [s.lower() for s in m["skels"]]
    rig = rig_map.get(msha, "")
    mods = {s["mod"] for s in m["skins"]}
    facs = [s["fac"].lower() for s in m["skins"]]

    # 1. Female
    if msha in female_mshas:
        return "01_female"

    # 2. True Mounts / Animals (by skeleton & rig_family, strictly excluding human riders)
    has_rider_skel = any(any(rk in s for rk in RIDER_OR_HUMAN_SKELS) for s in skels)
    has_mount_skel = any(s.startswith(MOUNT_SKEL_PREFIXES) for s in skels)
    if not has_rider_skel and (rig == "non_humanoid_mount" or has_mount_skel or key.startswith("mount_")):
        return "02_mounts"

    # 3. Fantasy Non-Human / Creature / Monster (fantasy mods with non-humanoid rig or non-human skeleton)
    is_fantasy_mod = bool(mods & FANTASY_MODS)
    is_non_human_rig = rig in ("non_humanoid_or_prop", "humanoid_head_shifted", "anomalous_rig")
    is_std_human_skel = any(
        any(hk in s for hk in ("swordsman", "spearman", "bowman", "crossbow", "musket", "pikeman", "javelin", "knifeman", "halberd", "mace", "two_handed", "2h_", "mtw2_hr_", "mtw2_cr_"))
        for s in skels
    )
    if is_fantasy_mod and (is_non_human_rig or (not is_std_human_skel and skels)):
        return "03_fantasy_nonhuman"

    # 4. Fantasy Humanoid
    if is_fantasy_mod:
        return "04_fantasy_humanoid"

    # 5. East Asian mods
    if mods & EAST_ASIAN_MODS:
        return "09_east_asian"

    # 6. Faction / unit culture_tags
    for f in facs:
        if f in FACTION_CULTURE:
            return FACTION_CULTURE[f]

    ucs = unit_cultures_map.get(key, set())
    for uc in ucs:
        u = uc.lower()
        if "northern" in u or "barbari" in u:
            return "05_northern_western_europe"
        if "southern" in u or "mediterranean" in u or "greek" in u:
            return "06_southern_mediterranean"
        if "eastern" in u or "slavic" in u:
            return "07_eastern_slavic"
        if "middle_eastern" in u or "african" in u:
            return "08_middle_eastern_islamic"
        if "mesoamerican" in u or "nativeindian" in u:
            return "10_mesoamerican"

    return "11_other_shared"

buckets = {cid: [] for cid, _ in CATS}
for m in all_meshes.values():
    c = classify(m)
    buckets[c].append(m)

manifest = []
for cid, label in CATS:
    items = sorted(buckets[cid], key=lambda x: (x["key"].lower(), x["m8"]))
    combo_cnt = sum(len(x["skins"]) for x in items)
    out_p = DATA_DIR / f"{cid}.json"
    out_p.write_text(json.dumps(items, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    manifest.append({
        "id": cid,
        "label": label,
        "meshes": len(items),
        "combos": combo_cnt,
        "size_kb": round(out_p.stat().st_size / 1024),
    })
    print(f"{cid}: {len(items)} meshes, {combo_cnt} combos ({out_p.stat().st_size // 1024} KB)")

(DATA_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print("Reclassification complete!")
