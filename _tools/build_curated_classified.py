"""Build the new `14_curated_classified` category from `_tools/units_sheet_override.csv`.

Leaves all legacy categories (`01_*` .. `13_*`) untouched while enriching the
new category with the three user-defined classification axes:
  1. era            (`1. 時代`)
  2. culture_region (`2. 文化 / 地區 / 民族`)
  3. armour_level   (`3. 裝甲程度`)
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DATA_DIR = ROOT / "static" / "data"
CSV_PATH = ROOT / "_tools" / "units_sheet_override.csv"
NEW_CAT_ID = "14_curated_classified"
NEW_CAT_LABEL = "12 · Curated / 已整理"
_SHA_RE = re.compile(r"Mesh SHA256:\s*([0-9a-f]{60,64})", re.I)


def _norm_key(raw: str) -> str:
    return re.sub(r"（[^）]*）|\.\.\.$", "", raw.strip()).strip()


def _base_bucket(text: str, *, sep: str = "（") -> str:
    return text.split(sep, 1)[0].strip()


def main() -> None:
    by_sha: dict[str, tuple[str, dict]] = {}
    by_key: dict[str, list[tuple[str, dict]]] = {}

    for p in sorted(DATA_DIR.glob("[0-9][0-9]_*.json")):
        if p.stem in ("12_siege_engines", "13_weapons_shields", NEW_CAT_ID):
            continue
        items = json.loads(p.read_text(encoding="utf-8"))
        for it in items:
            sha = str(it.get("msha") or "").lower()
            key = str(it.get("key") or "")
            if sha:
                by_sha[sha] = (p.stem, it)
            if key:
                by_key.setdefault(key, []).append((p.stem, it))

    # Also seed from existing NEW_CAT_ID so re-running this script is idempotent
    existing_new_path = DATA_DIR / f"{NEW_CAT_ID}.json"
    if existing_new_path.is_file():
        for it in json.loads(existing_new_path.read_text(encoding="utf-8")):
            src_cat = str(it.get("source_cat") or "11_other_shared")
            sha = str(it.get("msha") or "").lower()
            key = str(it.get("key") or "")
            if sha and sha not in by_sha:
                by_sha[sha] = (src_cat, it)
            if key:
                by_key.setdefault(key, []).append((src_cat, it))

    new_items: list[dict] = []
    seen_sigs: set[tuple[str, str]] = set()
    missing: list[str] = []
    dirty_cats: dict[str, list[dict]] = {}
    cat_cache: dict[str, list[dict]] = {}

    for p in sorted(DATA_DIR.glob("[0-9][0-9]_*.json")):
        if p.stem in ("12_siege_engines", "13_weapons_shields", NEW_CAT_ID):
            continue
        cat_cache[p.stem] = json.loads(p.read_text(encoding="utf-8"))

    with CSV_PATH.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            raw_name = (row.get("模型名稱") or "").strip()
            era = (row.get("1. 時代") or "").strip()
            culture = (row.get("2. 文化 / 地區 / 民族") or "").strip()
            armour = (row.get("3. 裝甲程度") or "").strip()
            note = (row.get("note") or "").strip()
            meta = (row.get("meta") or "").strip()

            m = _SHA_RE.search(meta)
            sha = m.group(1).lower() if m else ""

            hit = by_sha.get(sha) if sha else None
            if hit is None:
                cands = by_key.get(_norm_key(raw_name), [])
                if sha:
                    hit = next((c for c in cands if c[1].get("msha", "").lower().startswith(sha[:16])), None)
                if hit is None and cands:
                    hit = cands[0]

            if hit is None:
                missing.append(f"{raw_name} ({sha[:12]})")
                continue

            source_cat, base_entry = hit
            sig = (str(base_entry.get("msha") or ""), str(base_entry.get("key") or ""))
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)

            entry = dict(base_entry)
            labels = [
                lb
                for lb in (entry.get("labels") or [])
                if not str(lb).startswith(("era:", "culture:", "armour:", "era_group:", "culture_group:", "armour_group:"))
            ]
            for tag in (
                f"era:{era}",
                f"culture:{culture}",
                f"armour:{armour}",
            ):
                if tag not in labels:
                    labels.append(tag)

            # Broad group tags for easy cross-filtering
            era_group = _base_bucket(era)
            cul_group = _base_bucket(culture)
            arm_group = _base_bucket(armour)
            for tag in (
                f"era_group:{era_group}",
                f"culture_group:{cul_group}",
                f"armour_group:{arm_group}",
            ):
                if tag not in labels:
                    labels.append(tag)

            entry["era"] = era
            entry["culture_region"] = culture
            entry["armour_level"] = armour
            entry["source_cat"] = source_cat
            if note:
                entry["sheet_note"] = note
            entry["labels"] = labels
            entry["curated"] = True
            new_items.append(entry)

            # Move entry out of legacy category so old categories only keep unorganized items.
            # (Full provenance is preserved in `source_cat` inside 14_curated_classified.json.)
            src_list = cat_cache[source_cat]
            filtered_src = [
                orig
                for orig in src_list
                if not (str(orig.get("msha") or "") == sig[0] and str(orig.get("key") or "") == sig[1])
            ]
            if len(filtered_src) != len(src_list):
                cat_cache[source_cat] = filtered_src
                dirty_cats[source_cat] = filtered_src

    for src_cat, src_list in sorted(dirty_cats.items()):
        (DATA_DIR / f"{src_cat}.json").write_text(
            json.dumps(src_list, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        print(f"Moved curated items out of legacy {src_cat}: remaining {len(src_list)}")

    out_path = DATA_DIR / f"{NEW_CAT_ID}.json"
    out_text = json.dumps(new_items, ensure_ascii=False, separators=(",", ":"))
    out_path.write_text(out_text, encoding="utf-8")
    size_kb = max(1, round(len(out_text.encode("utf-8")) / 1024))
    combos = sum(len(x.get("skins") or []) for x in new_items)

    # Update manifest.json (both new curated bucket and trimmed legacy buckets)
    mp = DATA_DIR / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    new_entry = {
        "id": NEW_CAT_ID,
        "label": NEW_CAT_LABEL,
        "meshes": len(new_items),
        "combos": combos,
        "size_kb": size_kb,
        "skins": combos,
    }
    replaced = False
    for i, item in enumerate(manifest):
        cid = item.get("id")
        if cid == NEW_CAT_ID:
            manifest[i] = new_entry
            replaced = True
        elif cid in dirty_cats:
            d_list = dirty_cats[cid]
            d_combos = sum(len(x.get("skins") or []) for x in d_list)
            d_size = max(1, round(len(json.dumps(d_list, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) / 1024))
            item["meshes"] = len(d_list)
            item["combos"] = d_combos
            item["skins"] = d_combos
            item["size_kb"] = d_size
    if not replaced:
        manifest.append(new_entry)
    mp.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Update codex_topo_index.json for both the new category and trimmed legacy buckets
    anim = json.loads((DATA_DIR / "animations_codex.json").read_text(encoding="utf-8"))
    orphan = json.loads((DATA_DIR / "orphan_animations.json").read_text(encoding="utf-8"))
    name_to_tsha: dict[str, str] = {}
    for a in anim + orphan:
        if a.get("topo_sha256"):
            name_to_tsha[a["name"].lower()] = a["topo_sha256"]
            for v in a.get("variants") or []:
                name_to_tsha[v.lower()] = a["topo_sha256"]

    def _topo_counts(items_list: list[dict]) -> dict[str, int]:
        out: dict[str, int] = {}
        for m_item in items_list:
            ts = ""
            for sk in m_item.get("skels") or []:
                ts = name_to_tsha.get(sk.lower(), "")
                if ts:
                    break
            if ts:
                out[ts] = out.get(ts, 0) + 1
        return out

    topo_path = DATA_DIR / "codex_topo_index.json"
    cat_topo = json.loads(topo_path.read_text(encoding="utf-8"))
    cat_topo[NEW_CAT_ID] = _topo_counts(new_items)
    for src_cat, src_list in dirty_cats.items():
        cat_topo[src_cat] = _topo_counts(src_list)
    topo_path.write_text(json.dumps(cat_topo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print(f"Built {NEW_CAT_ID}: {len(new_items)} meshes, {combos} skins, {size_kb} KB")
    if missing:
        print(f"Unmatched ({len(missing)}): {missing}")


if __name__ == "__main__":
    main()
