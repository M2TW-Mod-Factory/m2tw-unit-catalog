#!/usr/bin/env python3
"""Pre-filter unmerged humanoid meshes for fast human visual review.

Signals (only compares pairs NOT already in the same `body_clusters.json` family):
- L2: Same directory (or same stem prefix), non-weapon `body` tri-sum within +-5%.
- L3: Non-weapon `(group, tri_count)` Jaccard similarity >= 0.60.

Outputs a ranked JSON report for manual review without modifying `body_clusters.json`.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUMANOID_JSON = ROOT / "static" / "data" / "rigs" / "humanoid.json"
CLUSTERS_JSON = ROOT / "static" / "data" / "body_clusters.json"
OUT_JSON = ROOT / "static" / "data" / "similar_candidates_review.json"
VAULT = Path("/home/kiwi/M2TW_Dev/asset-vault/objects")

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import _COSMETIC_GROUP_PREFIXES, _walk_submeshes, is_weapon_kit_group  # noqa: E402

_SKIP_GROUPS = {"head", "head0", "helmet", "hair", "beard", "eyes", "mouth", "teeth"}


def _sig_for(sha: str) -> tuple[int, frozenset[tuple[str, int]]] | None:
    p = VAULT / sha[:2] / sha
    if not p.exists():
        return None
    sms, _, _ = _walk_submeshes(p.read_bytes())
    if not sms:
        return None
    body_tris = 0
    feats: set[tuple[str, int]] = set()
    for sm in sms:
        g = sm.get("group", "").lower()
        t = int(sm.get("tri_count", 0))
        if not g or t <= 0 or g in _SKIP_GROUPS:
            continue
        if is_weapon_kit_group(g) or any(g.startswith(pref) for pref in _COSMETIC_GROUP_PREFIXES):
            continue
        if g == "body":
            body_tris = max(body_tris, t)
        feats.add((g, t))
    if not feats:
        return None
    return body_tris, frozenset(feats)


def _rep_thumb(entry: dict) -> str:
    skins = entry.get("skins") or []
    if skins and skins[0].get("cid"):
        return f"{skins[0]['cid']}__front.webp"
    return ""


def _rep_mod(entry: dict) -> str:
    skins = entry.get("skins") or []
    if skins and skins[0].get("mod"):
        return str(skins[0]["mod"])
    return ""


def main() -> int:
    entries = json.loads(HUMANOID_JSON.read_text(encoding="utf-8"))
    clusters = json.loads(CLUSTERS_JSON.read_text(encoding="utf-8"))

    # Pick one representative entry per existing cluster (or unclustered mesh)
    reps: dict[str, dict] = {}
    for e in entries:
        sha = e["msha"]
        cid = clusters.get(sha, {}).get("cid")
        rep_id = cid if cid else f"SHA:{sha[:12]}"
        if rep_id not in reps:
            reps[rep_id] = e

    # Group by parent directory (e.g. unit_models/_units/poland) to keep comparisons fast & relevant
    by_dir: dict[str, list[tuple[str, dict, int, frozenset[tuple[str, int]]]]] = defaultdict(list)
    sig_ok = 0
    for rep_id, e in reps.items():
        s = _sig_for(e["msha"])
        if s is None:
            continue
        sig_ok += 1
        body_t, feats = s
        parent = str(Path(e.get("mp", "")).parent).lower()
        by_dir[parent].append((rep_id, e, body_t, feats))

    candidates: list[dict] = []
    for parent, items in by_dir.items():
        if len(items) < 2:
            continue
        n = len(items)
        for i in range(n):
            id_a, ea, ba, fa = items[i]
            for j in range(i + 1, n):
                id_b, eb, bb, fb = items[j]
                if id_a == id_b:
                    continue
                inter = fa & fb
                if not inter:
                    continue
                union = fa | fb
                jaccard = len(inter) / len(union)
                body_close = False
                body_diff_pct = None
                if ba > 0 and bb > 0:
                    body_diff_pct = round(abs(ba - bb) / max(ba, bb) * 100.0, 2)
                    body_close = body_diff_pct <= 5.0
                if jaccard >= 0.60 or (body_close and len(inter) >= 2):
                    score = round(jaccard * 0.7 + (0.3 if body_close else 0.0), 4)
                    candidates.append(
                        {
                            "score": score,
                            "jaccard": round(jaccard, 4),
                            "body_diff_pct": body_diff_pct,
                            "dir": parent,
                            "shared_groups": sorted({g for g, _ in inter}),
                            "a": {
                                "id": id_a,
                                "key": ea.get("key", ""),
                                "sha": ea["msha"],
                                "body_max_tris": ba,
                                "img": _rep_thumb(ea),
                                "mod": _rep_mod(ea),
                                "mp": ea.get("mp", ""),
                            },
                            "b": {
                                "id": id_b,
                                "key": eb.get("key", ""),
                                "sha": eb["msha"],
                                "body_max_tris": bb,
                                "img": _rep_thumb(eb),
                                "mod": _rep_mod(eb),
                                "mp": eb.get("mp", ""),
                            },
                        }
                    )

    candidates.sort(key=lambda c: (c["score"], c["jaccard"], len(c["shared_groups"])), reverse=True)
    top = candidates[:80]
    OUT_JSON.write_text(
        json.dumps(
            {
                "total_representatives": len(reps),
                "signatures_parsed": sig_ok,
                "total_candidates_found": len(candidates),
                "top_candidates": top,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"reps={len(reps)}, sig_ok={sig_ok}, total_candidates={len(candidates)}, saved_top={len(top)}")
    for idx, c in enumerate(top[:15], 1):
        print(
            f"  #{idx:02d} score={c['score']:.2f} jac={c['jaccard']:.2f} bdiff={c['body_diff_pct']}% "
            f"| {c['a']['key']} ({c['a']['id']}) <-> {c['b']['key']} ({c['b']['id']}) "
            f"| shared={c['shared_groups']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
