import json
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DATA_DIR = ROOT / "static" / "data"
RULES_PATH = ROOT / "_tools" / "curation_rules.json"


def main():
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))

    # Build key -> (target_cat, labels) lookup
    move_map = {}
    for target_cat, spec in rules.get("moves", {}).items():
        if isinstance(spec, dict):
            for k in spec.get("keys", []):
                move_map[k] = (target_cat, list(spec.get("labels", [])))
        elif isinstance(spec, list):
            for group in spec:
                for k in group.get("keys", []):
                    move_map[k] = (target_cat, list(group.get("labels", [])))

    default_labels = rules.get("default_labels", {})

    # Load all category JSONs
    cats = {}
    for p in sorted(DATA_DIR.glob("[0-9][0-9]_*.json")):
        if p.stem in ("12_siege_engines", "13_weapons_shields"):
            continue
        cats[p.stem] = json.loads(p.read_text(encoding="utf-8"))

    moved_counts = {}
    new_cats = {cid: [] for cid in cats}

    for cid, items in cats.items():
        for m in items:
            key = m["key"]
            entry = dict(m)
            existing_labels = list(entry.get("labels", []))
            if key in move_map:
                target_cat, add_labels = move_map[key]
                for lb in add_labels:
                    if lb not in existing_labels:
                        existing_labels.append(lb)
                if existing_labels:
                    entry["labels"] = existing_labels
                entry["curated"] = True
                new_cats[target_cat].append(entry)
                if cid != target_cat:
                    moved_counts[(cid, target_cat)] = moved_counts.get((cid, target_cat), 0) + 1
            else:
                if cid in default_labels:
                    for lb in default_labels[cid]:
                        if lb not in existing_labels:
                            existing_labels.append(lb)
                    entry["curated"] = True
                if existing_labels:
                    entry["labels"] = existing_labels
                new_cats[cid].append(entry)

    # Deduplicate by msha+key inside target categories just in case
    for cid, items in new_cats.items():
        seen = set()
        deduped = []
        for it in items:
            sig = (it["msha"], it["key"])
            if sig not in seen:
                seen.add(sig)
                deduped.append(it)
        p = DATA_DIR / f"{cid}.json"
        p.write_text(json.dumps(deduped, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        new_cats[cid] = deduped
        print(f"{cid:30s}: {len(cats[cid]):4d} -> {len(deduped):4d}")

    for (src, dst), cnt in sorted(moved_counts.items()):
        print(f"  moved {cnt:3d} items: {src} -> {dst}")

    # Update manifest.json
    mp = DATA_DIR / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    for item in manifest:
        cid = item["id"]
        if cid in new_cats:
            item["meshes"] = len(new_cats[cid])
            item["skins"] = sum(len(x.get("skins", [])) for x in new_cats[cid])
    mp.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Update codex_topo_index.json
    anim = json.loads((DATA_DIR / "animations_codex.json").read_text(encoding="utf-8"))
    orphan = json.loads((DATA_DIR / "orphan_animations.json").read_text(encoding="utf-8"))
    name_to_tsha = {}
    for a in anim + orphan:
        if a.get("topo_sha256"):
            name_to_tsha[a["name"].lower()] = a["topo_sha256"]
            for v in a.get("variants", []):
                name_to_tsha[v.lower()] = a["topo_sha256"]

    cat_topo = {}
    for cat_file in sorted(DATA_DIR.glob("[0-9][0-9]_*.json")):
        cid = cat_file.stem
        ms = json.loads(cat_file.read_text(encoding="utf-8"))
        counts = {}
        for m in ms:
            ts = ""
            for sk in m.get("skels", []):
                ts = name_to_tsha.get(sk.lower(), "")
                if ts:
                    break
            if ts:
                counts[ts] = counts.get(ts, 0) + 1
        cat_topo[cid] = counts
    (DATA_DIR / "codex_topo_index.json").write_text(
        json.dumps(cat_topo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print("Done applying curation rules!")


if __name__ == "__main__":
    main()
