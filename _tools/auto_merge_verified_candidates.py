#!/usr/bin/env python3
"""Auto-merge high-confidence unmerged pairs from `similar_candidates_review.json`.

Auto-merge criteria (strict, zero guesswork):
- Both raw `.mesh` blobs exist in Vault.
- Non-weapon `(group, tri_count)` Jaccard >= 0.65
- Either exact sorted `body` tri-count match OR (non-empty `body` AND shared >=1 exact `body` variant AND max-`body` diff <= 5%).

Writes back `body_clusters.json`, validates with `cue vet` externally.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
HUMANOID_JSON = ROOT / "static" / "data" / "rigs" / "humanoid.json"
CLUSTERS_JSON = ROOT / "static" / "data" / "body_clusters.json"
REVIEW_JSON = ROOT / "static" / "data" / "similar_candidates_review.json"
VAULT = Path("/home/kiwi/M2TW_Dev/asset-vault/objects")

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import _COSMETIC_GROUP_PREFIXES, _walk_submeshes, is_weapon_kit_group  # noqa: E402

SKIP = {"head", "head0", "helmet", "hair", "beard", "eyes", "mouth", "teeth"}


def _feat(sha: str) -> tuple[list[int], frozenset[tuple[str, int]]] | tuple[None, None]:
    p = VAULT / sha[:2] / sha
    if not p.exists():
        return None, None
    sms, _, _ = _walk_submeshes(p.read_bytes())
    bt: list[int] = []
    fs: set[tuple[str, int]] = set()
    for sm in sms:
        g, t = sm["group"].lower(), int(sm["tri_count"])
        if not g or t <= 0 or g in SKIP or is_weapon_kit_group(g) or any(g.startswith(pr) for pr in _COSMETIC_GROUP_PREFIXES):
            continue
        if g == "body":
            bt.append(t)
        fs.add((g, t))
    return sorted(bt), frozenset(fs)


def main() -> int:
    review = json.loads(REVIEW_JSON.read_text(encoding="utf-8"))
    candidates = review.get("top_candidates") or []
    clusters = json.loads(CLUSTERS_JSON.read_text(encoding="utf-8"))
    humanoid = json.loads(HUMANOID_JSON.read_text(encoding="utf-8"))
    by_sha = {e["msha"]: e for e in humanoid}

    meta_by_sha: dict[str, dict] = {}
    par: dict[str, str] = {}

    def find(x: str) -> str:
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            par[rb] = ra

    for sha, info in clusters.items():
        for m in info.get("members") or []:
            union(sha, m["sha"])
            meta_by_sha[m["sha"]] = m

    def make_meta(sha: str, fkey: str) -> dict:
        if sha in meta_by_sha:
            return meta_by_sha[sha]
        e = by_sha.get(sha)
        if e:
            skins = e.get("skins") or []
            mod = str(skins[0]["mod"]) if skins and skins[0].get("mod") else "unknown"
            h = len({s.get("head_spec") for s in skins if s.get("head_spec")})
            return {"sha": sha, "mod": mod, "key": e.get("key", fkey), "h": h}
        return {"sha": sha, "mod": "unknown", "key": fkey, "h": 0}

    feat_cache: dict[str, tuple[list[int] | None, frozenset[tuple[str, int]] | None]] = {}

    def get_feat(sha: str):
        if sha not in feat_cache:
            feat_cache[sha] = _feat(sha)
        return feat_cache[sha]

    auto_pairs = 0
    new_edges = 0
    skipped = 0
    for c in candidates:
        a, b = c["a"]["sha"], c["b"]["sha"]
        ba, fa = get_feat(a)
        bb, fb = get_feat(b)
        if fa is None or fb is None or not ba or not bb:
            skipped += 1
            continue
        inter = fa & fb
        jac = len(inter) / len(fa | fb) if (fa | fb) else 0.0
        exact_body = ba == bb
        shared_body_variant = bool(set(ba) & set(bb))
        max_diff = abs(max(ba) - max(bb)) / max(max(ba), max(bb))
        if jac >= 0.65 and (exact_body or (shared_body_variant and max_diff <= 0.05)):
            meta_by_sha.setdefault(a, make_meta(a, c["a"]["key"]))
            meta_by_sha.setdefault(b, make_meta(b, c["b"]["key"]))
            if find(a) != find(b):
                union(a, b)
                new_edges += 1
            auto_pairs += 1
        else:
            skipped += 1

    comp: dict[str, set[str]] = defaultdict(set)
    for sha in set(meta_by_sha) | set(clusters):
        comp[find(sha)].add(sha)

    max_m = max((int(v["cid"][4:]) for v in clusters.values() if v["cid"].startswith("BF-M")), default=0)
    cid_for_root: dict[str, str] = {}
    for sha, info in clusters.items():
        cid_for_root.setdefault(find(sha), info["cid"])

    new_cids = 0
    out: dict[str, dict] = {}
    for root, shas in sorted(comp.items()):
        if len(shas) < 2:
            continue
        cid = cid_for_root.get(root)
        if cid is None:
            max_m += 1
            cid = f"BF-M{max_m:03d}"
            new_cids += 1
        members = [meta_by_sha[s] for s in sorted(shas)]
        entry = {"cid": cid, "size": len(members), "members": members}
        for m in members:
            out[m["sha"]] = entry

    CLUSTERS_JSON.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "candidates_checked": len(candidates),
        "auto_merged_pairs": auto_pairs,
        "new_edges": new_edges,
        "new_cids": new_cids,
        "remaining_for_review": skipped,
        "total_keys": len(out),
        "unique_cids": len({v["cid"] for v in out.values()}),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
