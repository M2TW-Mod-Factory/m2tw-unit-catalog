#!/usr/bin/env python3
"""Cluster same-body `ug1`–`ugN` overlay pairs into `static/data/body_clusters.json`.

Only pairs residing in the same `unit_models/...` directory whose `body` submesh
triangle counts match exactly are merged. Raw meshes remain untouched in Vault.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUMANOID_JSON = ROOT / "static" / "data" / "rigs" / "humanoid.json"
CLUSTERS_JSON = ROOT / "static" / "data" / "body_clusters.json"
VAULT_OBJECTS = Path("/home/kiwi/M2TW_Dev/asset-vault/objects")

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import _walk_submeshes  # noqa: E402

_UG_RE = re.compile(r"^(.*?)(?:[_-](?:ug(?:p|rade)?[_-]?\d+|upg(?:rade)?))(.*)$", re.IGNORECASE)


def _body_tri_signature(sha: str) -> tuple[int, ...] | None:
    p = VAULT_OBJECTS / sha[:2] / sha
    if not p.exists():
        return None
    sms, _, _ = _walk_submeshes(p.read_bytes())
    if not sms:
        return None
    body_tris = sorted(
        int(sm["tri_count"])
        for sm in sms
        if sm.get("group", "").lower() == "body" and int(sm.get("tri_count", 0)) > 0
    )
    if not body_tris:
        return None
    return tuple(body_tris)


def _base_key(mp: str, key: str) -> tuple[str, str]:
    parent = str(Path(mp).parent)
    m = _UG_RE.match(key)
    if m:
        stem = m.group(1) + m.group(2)
    else:
        stem = key
    return parent.lower(), stem.lower()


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
    heads = {s.get("head_spec") for s in skins if s.get("head_spec")}
    return len(heads)


def main() -> int:
    entries = json.loads(HUMANOID_JSON.read_text(encoding="utf-8"))
    clusters: dict[str, dict] = json.loads(CLUSTERS_JSON.read_text(encoding="utf-8"))

    by_sha: dict[str, dict] = {}
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for e in entries:
        sha = e["msha"]
        by_sha[sha] = e
        parent, stem = _base_key(e.get("mp", ""), e.get("key", ""))
        groups[(parent, stem)].append(e)

    # Union-find seeded with existing clusters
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
    for sha, info in clusters.items():
        members = info.get("members") or []
        for m in members:
            union(sha, m["sha"])
        existing_cid_by_root[find(sha)] = info["cid"]

    sig_cache: dict[str, tuple[int, ...] | None] = {}

    def get_sig(sha: str) -> tuple[int, ...] | None:
        if sha not in sig_cache:
            sig_cache[sha] = _body_tri_signature(sha)
        return sig_cache[sha]

    matched_pairs = 0
    matched_shas: set[str] = set()
    for (_dir, _stem), items in groups.items():
        if len(items) < 2:
            continue
        by_sig: dict[tuple[int, ...], list[dict]] = defaultdict(list)
        for it in items:
            sig = get_sig(it["msha"])
            if sig is not None:
                by_sig[sig].append(it)
        for sig, same_items in by_sig.items():
            if len(same_items) < 2:
                continue
            unique_shas = sorted({it["msha"] for it in same_items})
            if len(unique_shas) < 2:
                continue
            first = unique_shas[0]
            for other in unique_shas[1:]:
                if find(first) != find(other):
                    union(first, other)
                    matched_pairs += 1
            matched_shas.update(unique_shas)

    # Rebuild clusters cleanly for all touched components + preserve untouched
    comp_members: dict[str, set[str]] = defaultdict(set)
    all_shas = set(clusters.keys()) | matched_shas
    # Ensure existing member SHAs stay in their component
    for info in clusters.values():
        for m in info.get("members") or []:
            all_shas.add(m["sha"])
    for sha in all_shas:
        comp_members[find(sha)].add(sha)

    # Determine next BF-XXXX id
    max_bf = 0
    for info in clusters.values():
        cid = info["cid"]
        if cid.startswith("BF-") and not cid.startswith("BF-M"):
            max_bf = max(max_bf, int(cid[3:]))

    new_cids_created = 0
    # Preserve existing metadata lookup
    existing_meta: dict[str, dict] = {}
    for info in clusters.values():
        for m in info.get("members") or []:
            existing_meta[m["sha"]] = m

    out: dict[str, dict] = {}
    for root, shas in sorted(comp_members.items()):
        if len(shas) < 2:
            continue
        cid = existing_cid_by_root.get(root)
        if cid is None:
            max_bf += 1
            cid = f"BF-{max_bf:04d}"
            new_cids_created += 1

        member_list = []
        for sha in sorted(shas):
            if sha in existing_meta:
                member_list.append(existing_meta[sha])
            else:
                e = by_sha[sha]
                member_list.append({
                    "sha": sha,
                    "mod": _primary_mod(e),
                    "key": e.get("key", sha[:8]),
                    "h": _head_count(e),
                })

        entry = {
            "cid": cid,
            "size": len(member_list),
            "members": member_list,
        }
        for m in member_list:
            out[m["sha"]] = entry

    CLUSTERS_JSON.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"Done: matched_edges={matched_pairs}, new_cids={new_cids_created}, total_keys={len(out)}, unique_cids={len({v['cid'] for v in out.values()})}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
