#!/usr/bin/env python3
"""Attach `edu_factions` (from `factory.db` EDU `ownership`) to rig JSON buckets."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RIGS_DIR = ROOT / "static" / "data" / "rigs"
DB_PATH = Path("/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db")
TARGET_BUCKETS = ("humanoid.json", "mount.json", "fantasy_nonhuman.json", "siege.json")


def _load_edu_ownership_map() -> tuple[dict[tuple[str, str], set[str]], dict[str, set[str]]]:
    by_mod_model: dict[tuple[str, str], set[str]] = defaultdict(set)
    by_model: dict[str, set[str]] = defaultdict(set)
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT us.mod_id, u.doc_json
            FROM unit_sources us
            JOIN units u ON u.unit_id = us.unit_id
            """
        )
        for mod_id, doc_raw in rows:
            doc = json.loads(doc_raw)
            owners = [str(f).strip().lower() for f in (doc.get("ownership") or []) if str(f).strip()]
            if not owners:
                continue
            models = set()
            sm = doc.get("soldier_model")
            if sm:
                models.add(str(sm).strip().lower())
            for am in (doc.get("armour_models") or []):
                if am:
                    models.add(str(am).strip().lower())
            for mk in models:
                by_mod_model[(str(mod_id), mk)].update(owners)
                by_model[mk].update(owners)
    finally:
        conn.close()
    return by_mod_model, by_model


def main() -> int:
    by_mod_model, by_model = _load_edu_ownership_map()
    for fname in TARGET_BUCKETS:
        path = RIGS_DIR / fname
        if not path.exists():
            continue
        entries = json.loads(path.read_text(encoding="utf-8"))
        matched = 0
        for e in entries:
            mk = str(e.get("key") or "").strip().lower()
            owners: set[str] = set()
            for sk in (e.get("skins") or []):
                mod_id = str(sk.get("mod") or "")
                mkey = str(sk.get("mkey") or mk).strip().lower()
                if (mod_id, mkey) in by_mod_model:
                    owners.update(by_mod_model[(mod_id, mkey)])
                elif (mod_id, mk) in by_mod_model:
                    owners.update(by_mod_model[(mod_id, mk)])
            if not owners and mk in by_model:
                owners.update(by_model[mk])
            e["edu_factions"] = sorted(owners)
            if owners:
                matched += 1
        path.write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{fname}: {matched}/{len(entries)} entries have edu_factions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
