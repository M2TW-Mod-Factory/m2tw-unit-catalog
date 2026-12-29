#!/usr/bin/env python3
"""Cross-mod exact non-kit geometry signature clustering for `body_clusters.json`.

Computes a SHA256 signature from stripped core body submeshes (`body`, excluding
weapons, shields, straps, quivers, scabbards, `cloack`/`cloak`, heads, helmets,
and cosmetic attachments). Requires exact triangle-index topology match so two
unrelated meshes with the same triangle count are never merged.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUMANOID_JSON = ROOT / "static" / "data" / "rigs" / "humanoid.json"
CLUSTERS_JSON = ROOT / "static" / "data" / "body_clusters.json"
VAULT_OBJECTS = Path("/home/kiwi/M2TW_Dev/asset-vault/objects")

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import _COSMETIC_GROUP_PREFIXES, _walk_submeshes, is_weapon_kit_group  # noqa: E402

_SKIP_BODY_GROUPS = {"head", "head0", "helmet", "hair", "beard", "eyes", "mouth", "teeth"}


def _primary_mod(entry: dict) -> str:
    skins = entry.get("skins") or []
    if skins and skins[0].get("mod"):
        return str(skins[0]["mod"])
    edu = str(entry.get("edu") or "")
    if ":" in edu:
        return edu.split(":", 1)[0].strip()
    return "unknown"


def _head_count(entry: dict) -> int:
    skins = entry.get("skins") or []
    return len({s.get("head_spec") for s in skins if s.get("head_spec")})


def _core_body_signature(sha: str) -> str | None:
    p = VAULT_OBJECTS / sha[:2] / sha
    if not p.exists():
        return None
    sms, _, _ = _walk_submeshes(p.read_bytes())
    if not sms:
        return None
    parts: list[tuple[str, int, tuple[int, ...]]] = []
    for sm in sms:
        g = sm.get("group", "").lower()
        if not g or g in _SKIP_BODY_GROUPS:
            continue
        if is_weapon_kit_group(g):
            continue
        if any(g.startswith(pref) for pref in _COSMETIC_GROUP_PREFIXES):
            continue
        # Only anchor on core `body` submeshes for strict cross-mod matching.
        if g == "body" and int(sm.get("tri_count", 0)) > 0:
            idx = sm.get("indices") or ()
            # Normalize per-submesh vertex index offsets relative to min index
            if idx:
                base = min(idx)
                norm = tuple(i - base for i in idx)
                parts.append((g, int(sm["tri_count"]), norm))
    if not parts:
        return None
    # Deduplicate identical repeated body variants? Keep sorted unique topology tuples
    uniq_parts = sorted(set(parts))
    total_tris = sum(t for _, t, _ in uniq_parts)
    if total_tris < 100:
        return None
    h = hashlib.sha256()
    for g, t, norm in uniq_parts:
        h.update(f"{g}:{t}:".encode("ascii"))
        h.update(",".join(map(str, norm)).encode("ascii"))
        h.update(b";")
    return h.hexdigest()


def main() -> int:
    dry_run = "--apply" not in sys.argv
    entries = json.loads(HUMANOID_JSON.read_text(encoding="utf-8"))
    clusters: dict[str, dict] = json.loads(CLUSTERS_JSON.read_text(encoding="utf-8"))
    by_sha = {e["msha"]: e for e in entries}

    # Build union-find seeded with existing clusters
    parent_uf: dict[str, str] = {}

    def find(x: str) -> str:
        parent_uf.setdefault(x, x)
        while parent_uf[x] != x:
            parent_uf[x] = parent_uf[parent_uf[x]]
            x = parent_uf[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent_uf[rb] = ra

    existing_cid_by_root: dict[str, str] = {}
    existing_meta: dict[str, dict] = {}
    for sha, info in clusters.items():
        for m in info.get("members") or []:
            union(sha, m["sha"])
            existing_meta[m["sha"]] = m
        existing_cid_by_root[find(sha)] = info["cid"]

    by_sig: dict[str, list[str]] = defaultdict(list)
    sig_ok = 0
    for e in entries:
        sha = e["msha"]
        sig = _core_body_signature(sha)
        if sig is not None:
            sig_ok += 1
            by_sig[sig].append(sha)

    new_edges = 0
    sample_edges: list[tuple[str, str]] = []
    touched_shas: set[str] = set()
    for sig, shas in by_sig.items():
        uniq = sorted(set(shas))
        if len(uniq) < 2:
            continue
        first = uniq[0]
        for other in uniq[1:]:
            if find(first) != find(other):
                union(first, other)
                new_edges += 1
                if len(sample_edges) < 12:
                    sample_edges.append((by_sha[first]["key"], by_sha[other]["key"]))
        touched_shas.update(uniq)

    print(f"sig_ok={sig_ok}/{len(entries)}, new_edges={new_edges}")
    if sample_edges:
        print("sample_new_edges:", sample_edges)

    if dry_run:
        print("DRY_RUN (pass --apply to write body_clusters.json)")
        return 0

    comp_members: dict[str, set[str]] = defaultdict(set)
    all_shas = set(clusters.keys()) | touched_shas
    for info in clusters.values():
        for m in info.get("members") or []:
            all_shas.add(m["sha"])
    for sha in all_shas:
        comp_members[find(sha)].add(sha)

    max_bf = 0
    for info in clusters.values():
        cid = info["cid"]
        if cid.startswith("BF-") and not cid.startswith("BF-M"):
            max_bf = max(max_bf, int(cid[3:]))

    new_cids = 0
    out: dict[str, dict] = {}
    for root, shas in sorted(comp_members.items()):
        if len(shas) < 2:
            continue
        cid = existing_cid_by_root.get(root)
        if cid is None:
            max_bf += 1
            cid = f"BF-{max_bf:04d}"
            new_cids += 1
        members = []
        for sha in sorted(shas):
            if sha in existing_meta:
                members.append(existing_meta[sha])
            else:
                e = by_sha[sha]
                members.append({
                    "sha": sha,
                    "mod": _primary_mod(e),
                    "key": e.get("key", sha[:8]),
                    "h": _head_count(e),
                })
        entry = {"cid": cid, "size": len(members), "members": members}
        for m in members:
            out[m["sha"]] = entry

    CLUSTERS_JSON.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"APPLIED: new_cids={new_cids}, total_keys={len(out)}, unique_cids={len({v['cid'] for v in out.values()})}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
