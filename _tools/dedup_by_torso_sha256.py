import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import extract_mesh_geometry_bytes

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
DATA_DIR = ROOT / "static" / "data"

WEAPON_PREFIXES = (
    "primary",
    "secondary",
    "shield",
    "buckler",
    "equipment",
    "quiver",
    "scabbard",
    "sheath",
    "fodero",
    "nozhn",
    "holster",
    "bolts",
    "ramrod",
    "ballista",
    "cannon",
    "attachment",
    "accesories",
    "accessories",
    "svertok",
    "sumka",
    "flaga",
    "flag",
    "banner",
    "dao",
    "pole",
    "stirrup",
    "saddle",
)
HEAD_PREFIXES = ("head", "helmet", "helm", "face", "toukui", "tou", "maozi")


def compute_torso_sha256(raw: bytes) -> str:
    try:
        g = extract_mesh_geometry_bytes(raw)
    except Exception:
        return hashlib.sha256(raw).hexdigest()
    if not g or "positions" not in g or "uvs" not in g:
        return hashlib.sha256(raw).hexdigest()
    pos, uvs = g["positions"], g["uvs"]
    h = hashlib.sha256()
    has_torso = False
    for grp in sorted(g["groups"].keys()):
        gl = grp.lower()
        if any(gl.startswith(p) for p in WEAPON_PREFIXES + HEAD_PREFIXES):
            continue
        items = g["groups"][grp]
        if not items:
            continue
        has_torso = True
        h.update(grp.encode("utf-8"))
        for idx in items[0]["indices"]:
            h.update(
                f"{pos[idx*3]:.3f},{pos[idx*3+1]:.3f},{pos[idx*3+2]:.3f},{uvs[idx*2]:.3f},{uvs[idx*2+1]:.3f};".encode("ascii")
            )
    if not has_torso:
        return hashlib.sha256(raw).hexdigest()
    return h.hexdigest()


def extract_head_spec(sub: str) -> str:
    if not sub:
        return ""
    parts = [p.strip() for p in sub.split(",") if p.strip()]
    head_parts = []
    for p in parts:
        m = re.match(r"^`([^`]+)`\s*:", p)
        if m:
            grp = m.group(1).lower()
            if any(grp.startswith(hp) for hp in HEAD_PREFIXES):
                head_parts.append(p.replace("`", ""))
    return " · ".join(head_parts)


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    def read_blob(sha: str) -> bytes:
        row = cur.execute("SELECT vault FROM blobs WHERE sha256=?", (sha,)).fetchone()
        if not row:
            return b""
        v = row[0]
        root = "/home/kiwi/M2TW_Dev/asset-vault/objects" if v == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
        return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()

    torso_cache = {}
    target_cats = [
        "01_female",
        "03_fantasy_nonhuman",
        "04_fantasy_humanoid",
        "05_northern_western_europe",
        "06_southern_mediterranean",
        "07_eastern_slavic",
        "08_middle_eastern_islamic",
        "09_east_asian",
        "10_mesoamerican",
        "11_other_shared",
    ]

    total_before = 0
    total_after = 0
    cat_counts = {}

    for cid in target_cats:
        p = DATA_DIR / f"{cid}.json"
        if not p.exists():
            continue
        meshes = json.loads(p.read_text(encoding="utf-8"))
        total_before += len(meshes)

        grouped = {}
        order = []
        for m in meshes:
            msha = m["msha"]
            if msha not in torso_cache:
                raw = read_blob(msha)
                torso_cache[msha] = compute_torso_sha256(raw) if raw else msha
            tsha = torso_cache[msha]
            for v in m.get("variants_msha") or []:
                if v["msha"] not in torso_cache:
                    torso_cache[v["msha"]] = tsha

            # Stamp exact mesh + head_spec onto each skin before merging
            enriched_skins = []
            for s in m.get("skins", []):
                sc = dict(s)
                sc.setdefault("msha", msha)
                sc.setdefault("mkey", m["key"])
                sc.setdefault("bsha", m.get("bsha", ""))
                hspec = extract_head_spec(sc.get("sub", ""))
                if hspec:
                    sc["head_spec"] = hspec
                enriched_skins.append(sc)

            if tsha not in grouped:
                entry = dict(m)
                entry["tsha"] = tsha
                entry["variants_msha"] = list(m.get("variants_msha") or [{"key": m["key"], "msha": msha}])
                entry["skins"] = enriched_skins
                entry["skels"] = list(m.get("skels", []))
                grouped[tsha] = entry
                order.append(tsha)
            else:
                g = grouped[tsha]
                for v in m.get("variants_msha") or [{"key": m["key"], "msha": msha}]:
                    if not any(ev["msha"] == v["msha"] and ev["key"] == v["key"] for ev in g["variants_msha"]):
                        g["variants_msha"].append(v)
                seen_cids = {s["cid"] for s in g["skins"]}
                for sc in enriched_skins:
                    if sc["cid"] not in seen_cids:
                        g["skins"].append(sc)
                        seen_cids.add(sc["cid"])
                seen_sk = set(g["skels"])
                for sk in m.get("skels", []):
                    if sk not in seen_sk:
                        g["skels"].append(sk)
                        seen_sk.add(sk)
                edus = [e.strip() for e in (g.get("edu", "") + ", " + m.get("edu", "")).split(",") if e.strip()]
                g["edu"] = ", ".join(dict.fromkeys(edus))[:320]

        out_list = [grouped[tsha] for tsha in order]
        total_after += len(out_list)
        cat_counts[cid] = (len(out_list), sum(len(x["skins"]) for x in out_list))
        p.write_text(json.dumps(out_list, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{cid:30s}: {len(meshes):4d} -> {len(out_list):4d} unique torso bodies")

    # Backfill torso_sha256 into factory.db atoms.meta_json for catalog geometry atoms
    rows = cur.execute("SELECT sha256, meta_json FROM atoms WHERE kind='geometry' AND format_id='m2tw.mesh'").fetchall()
    updated = 0
    for sha, mj in rows:
        if sha not in torso_cache:
            continue
        meta = json.loads(mj) if mj else {}
        tsha = torso_cache[sha]
        if meta.get("torso_sha256") != tsha:
            meta["torso_sha256"] = tsha
            cur.execute("UPDATE atoms SET meta_json=? WHERE sha256=?", (json.dumps(meta, ensure_ascii=False), sha))
            updated += 1
    conn.commit()
    print(f"DB backfill: updated {updated} geometry atoms with torso_sha256")

    # Update manifest.json
    mp = DATA_DIR / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    for item in manifest:
        if item["id"] in cat_counts:
            item["meshes"], item["skins"] = cat_counts[item["id"]]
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
    print(f"Done! Character meshes deduplicated by torso_sha256: {total_before} -> {total_after}")


if __name__ == "__main__":
    main()
