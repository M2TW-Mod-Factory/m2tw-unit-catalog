#!/usr/bin/env python3
"""Build complete cross-mod SK-STR Stratmap Character Codex from all 31 mods.

Reads every mod's `data/descr_model_strat.txt` in `factory.db`, parses skinned
`.cas` models with their real `strat_*.cas` skeleton bind poses, renders clean
front/back `.webp` thumbnails into `static/images/stratmap/`, and writes
`static/data/rigs/stratmap.json` (CUE-validated).
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import sqlite3
import struct
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "static" / "images" / "stratmap"
OUT_JSON = ROOT / "static" / "data" / "rigs" / "stratmap.json"
RENDER_BIN = str(ROOT / "_tools" / "tpose_render")
DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.cas_anim import parse_skeleton_hierarchy_bytes  # noqa: E402


def infer_strat_role(entry_type: str, skel: str) -> str:
    s = f"{entry_type} {skel}".lower()
    if any(k in s for k in ("navy", "ship", "admiral", "boat", "fleet", "galley")):
        return "navy"
    if any(k in s for k in ("assassin", "ninja")):
        return "assassin"
    if any(k in s for k in ("spy", "agent", "scout")):
        return "spy"
    if any(k in s for k in ("diplomat", "ambassador", "emissary", "envoy")):
        return "diplomat"
    if any(k in s for k in ("merchant", "trader")):
        return "merchant"
    if any(k in s for k in ("princess", "queen", "lady")):
        return "princess"
    if any(k in s for k in ("priest", "bishop", "cardinal", "imam", "monk", "pope", "heretic", "witch", "inquisitor", "cleric")):
        return "priest"
    if any(k in s for k in ("captain", "sub_captain")):
        return "captain"
    if any(k in s for k in ("general", "named", "king", "leader", "heir", "duke", "lord", "emperor", "sultan", "prince", "khan")):
        return "general"
    return "other"


def parse_descr_model_strat(text: str) -> list[dict]:
    entries: list[dict] = []
    cur: dict | None = None
    for raw_line in text.splitlines():
        line = raw_line.split(";", 1)[0].strip()
        if not line:
            continue
        parts = line.split(None, 1)
        kw = parts[0].lower()
        rest = parts[1].strip() if len(parts) > 1 else ""
        if kw == "type":
            if cur and cur.get("model"):
                entries.append(cur)
            cur = {"type": rest, "skeleton": "", "textures": [], "model": ""}
        elif cur is not None:
            if kw == "skeleton":
                cur["skeleton"] = rest.strip()
            elif kw == "texture" and "," in rest:
                fac, tp = rest.split(",", 1)
                cur["textures"].append((fac.strip().lower(), tp.strip().replace("\\", "/")))
            elif kw in ("model_flexi_m", "model_flexi", "model_flexi_c") and not cur["model"]:
                mp = rest.split(",", 1)[0].strip().replace("\\", "/")
                cur["model"] = mp
    if cur and cur.get("model"):
        entries.append(cur)
    return entries


def compute_bone_xforms(hier_bones: list[dict]) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]:
    """Compute exact (R^T_row0, R^T_row1, R^T_row2, world_pos) from inv_bind 3x4 matrices.

    For inv_bind = [R | t], a bone-local point transforms to world space as:
        p_world = R^T @ p_local + (-R^T @ t)
    This is critical for posed skeletons like `princess.cas` where R != I.
    """
    xforms = []
    for b in hier_bones:
        ib = b["inv_bind"]
        tx, ty, tz = ib[3], ib[7], ib[11]
        wx = -(ib[0] * tx + ib[4] * ty + ib[8] * tz)
        wy = -(ib[1] * tx + ib[5] * ty + ib[9] * tz)
        wz = -(ib[2] * tx + ib[6] * ty + ib[10] * tz)
        xforms.append((
            (ib[0], ib[4], ib[8]),
            (ib[1], ib[5], ib[9]),
            (ib[2], ib[6], ib[10]),
            (wx, wy, wz),
        ))
    return xforms


def parse_cas_all_nodes(raw: bytes, *, rel_path: str = "") -> dict:
    """Parse ALL rigid-attached (`has_pb == 1`) and skinned mesh nodes in a stratmap `.cas`.

    Older single-node parsing stopped at the first skinned mesh node, dropping heads,
    hats, plumes, cloaks, epaulettes, weapons, and scabbards that are stored as separate
    rigid-attached nodes earlier in the file.
    """
    sr = raw.find(b"Scene Root\x00")
    if sr < 0:
        return {"valid": False, "error": "missing_scene_root"}
    bones = list(re.finditer(rb"bone_[A-Za-z0-9_]+\x00", raw[sr:]))
    nb_hint = len(bones)
    start = (sr + bones[-1].end()) if bones else (sr + 11)
    n = len(raw)

    all_pos: list[float] = []
    all_nrm: list[float] = []
    all_uv: list[float] = []
    all_bi: list[int] = []
    all_idx: list[int] = []
    mesh_names: list[str] = []
    cursor = start
    max_bi = max(1, nb_hint + 8)

    for m in re.finditer(rb"([A-Za-z0-9_ -]{1,48})\x00", raw[start:]):
        off = start + m.start()
        if off < cursor or off < 4:
            continue
        nl = len(m.group(0))
        if struct.unpack_from("<I", raw, off - 4)[0] != nl:
            continue
        p = off + nl
        if p + 48 > n:
            continue
        has_pb = struct.unpack_from("<I", raw, p + 5)[0]
        if has_pb == 1:
            pb_flag, pb_idx = struct.unpack_from("<BI", raw, p + 9)
            if pb_flag == 0 and 0 <= pb_idx <= max_bi:
                vc, tc, huv, hvc = struct.unpack_from("<HHBB", raw, p + 42)
                if 1 <= vc < 30000 and 1 <= tc < 40000 and huv in (0, 1) and hvc in (0, 1):
                    data_off = p + 48
                    pos_off = data_off
                    nrm_off = pos_off + vc * 12
                    idx_off = nrm_off + vc * 12
                    mat_off = idx_off + tc * 6
                    uv_off = mat_off + 4
                    tail_off = uv_off + (vc * 8 if huv else 0) + (vc * 4 if hvc else 0)
                    if tail_off <= n:
                        idxs = struct.unpack_from(f"<{tc * 3}H", raw, idx_off)
                        if max(idxs, default=0) < vc:
                            pos = struct.unpack_from(f"<{vc * 3}f", raw, pos_off)
                            nrm = struct.unpack_from(f"<{vc * 3}f", raw, nrm_off)
                            uvs = struct.unpack_from(f"<{vc * 2}f", raw, uv_off) if huv else (0.0,) * (vc * 2)
                            base_v = len(all_bi)
                            all_bi.extend([pb_idx] * vc)
                            all_pos.extend(pos)
                            all_nrm.extend(nrm)
                            all_uv.extend(uvs)
                            all_idx.extend(idx + base_v for idx in idxs)
                            mesh_names.append(m.group(1).decode("ascii", errors="ignore"))
                            cursor = tail_off
                            continue
        hdr = p + 33
        if hdr + 6 <= n:
            vc, tc, huv, hvc = struct.unpack_from("<HHBB", raw, hdr)
            if 10 <= vc < 30000 and 10 <= tc < 40000 and huv in (0, 1) and hvc in (0, 1):
                b_off = hdr + 6
                pos_off = b_off + vc * 4
                nrm_off = pos_off + vc * 12
                idx_off = nrm_off + vc * 12
                mat_off = idx_off + tc * 6
                uv_off = mat_off + 4
                tail_off = uv_off + (vc * 8 if huv else 0) + (vc * 4 if hvc else 0)
                if tail_off <= n:
                    bi = struct.unpack_from(f"<{vc}I", raw, b_off)
                    idxs = struct.unpack_from(f"<{tc * 3}H", raw, idx_off)
                    if max(bi, default=0) < max_bi and max(idxs, default=0) < vc:
                        pos = struct.unpack_from(f"<{vc * 3}f", raw, pos_off)
                        nrm = struct.unpack_from(f"<{vc * 3}f", raw, nrm_off)
                        uvs = struct.unpack_from(f"<{vc * 2}f", raw, uv_off) if huv else (0.0,) * (vc * 2)
                        base_v = len(all_bi)
                        all_bi.extend(bi)
                        all_pos.extend(pos)
                        all_nrm.extend(nrm)
                        all_uv.extend(uvs)
                        all_idx.extend(idx + base_v for idx in idxs)
                        mesh_names.append(m.group(1).decode("ascii", errors="ignore"))
                        cursor = tail_off

    if not all_bi or not all_idx:
        return {"valid": False, "error": "no_mesh_node"}
    return {
        "valid": True,
        "rel_path": rel_path,
        "mesh_name": ",".join(mesh_names),
        "node_count": len(mesh_names),
        "bone_count": nb_hint,
        "vertex_count": len(all_bi),
        "tri_count": len(all_idx) // 3,
        "positions": all_pos,
        "normals": all_nrm,
        "uvs": all_uv,
        "bone_indices": all_bi,
        "indices": all_idx,
    }


def main() -> int:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = con.cursor()

    blob_cache: dict[str, bytes] = {}

    def read_blob(sha: str) -> bytes:
        if sha not in blob_cache:
            if len(blob_cache) > 256:
                blob_cache.clear()
            row = cur.execute("SELECT vault FROM blobs WHERE sha256=?", (sha,)).fetchone()
            if not row:
                raise FileNotFoundError(f"Blob missing: {sha}")
            vroot = "/home/kiwi/M2TW_Dev/asset-vault/objects" if row[0] == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
            blob_cache[sha] = Path(f"{vroot}/{sha[:2]}/{sha}").read_bytes()
        return blob_cache[sha]

    def resolve_file_sha(mod_id: str, rel_path: str) -> str | None:
        p = rel_path.replace("\\", "/").lower()
        cands = [p]
        if not p.startswith("data/"):
            cands.append("data/" + p)
        if p.endswith(".tga"):
            cands.extend([c + ".dds" for c in list(cands)])
        elif p.endswith(".dds"):
            cands.extend([c[:-4] for c in list(cands)])
        q_marks = ",".join("?" for _ in cands)
        row = cur.execute(
            f"SELECT sha256 FROM files WHERE mod_id=? AND lower(rel_path) IN ({q_marks}) LIMIT 1",
            [mod_id, *cands],
        ).fetchone()
        if not row and mod_id != "vanilla@m2tw":
            row = cur.execute(
                f"SELECT sha256 FROM files WHERE mod_id='vanilla@m2tw' AND lower(rel_path) IN ({q_marks}) LIMIT 1",
                cands,
            ).fetchone()
        if not row:
            row = cur.execute(
                f"SELECT sha256 FROM files WHERE lower(rel_path) IN ({q_marks}) LIMIT 1",
                cands,
            ).fetchone()
        return row[0] if row else None

    # Load all vanilla strat_* skeletons + princess
    skel_xforms: dict[str, list] = {}
    for sk_name in (
        "princess",
        "strat_assassin",
        "strat_diplomat",
        "strat_merchant",
        "strat_named_with_army",
        "strat_navy",
        "strat_priest",
        "strat_spy",
    ):
        s_sha = resolve_file_sha("vanilla@m2tw", f"data/animations/_skeletons/{sk_name}.cas")
        if s_sha:
            hier = parse_skeleton_hierarchy_bytes(read_blob(s_sha))
            skel_xforms[sk_name] = compute_bone_xforms(hier["bones"])

    default_xforms = skel_xforms.get("strat_assassin") or []

    def get_skel_xforms(skel_name: str, mod_id: str) -> list:
        sl = (skel_name or "").lower()
        if sl in skel_xforms:
            return skel_xforms[sl]
        s_sha = resolve_file_sha(mod_id, f"data/animations/_skeletons/{sl}.cas")
        if s_sha:
            hier = parse_skeleton_hierarchy_bytes(read_blob(s_sha))
            if hier.get("bones"):
                xf = compute_bone_xforms(hier["bones"])
                skel_xforms[sl] = xf
                return xf
        for k, xf in skel_xforms.items():
            if k in sl or sl in k:
                return xf
        return default_xforms

    dms_rows = cur.execute(
        "SELECT DISTINCT mod_id, sha256 FROM files WHERE lower(rel_path)='data/descr_model_strat.txt' ORDER BY 1"
    ).fetchall()
    print(f"Found {len(dms_rows)} mods with data/descr_model_strat.txt")

    t0 = time.time()
    mesh_entries: dict[str, dict] = {}
    parsed_cas_cache: dict[str, dict | None] = {}
    rendered_cids: set[str] = set()
    tex_cache: dict[str, Image.Image | None] = {}
    skin_seq = 0
    skipped_unparsed = 0
    skipped_notex = 0
    errors = 0

    for mod_id, dms_sha in dms_rows:
        txt = read_blob(dms_sha).decode("latin-1", errors="replace")
        defs = parse_descr_model_strat(txt)
        for d in defs:
            m_sha = resolve_file_sha(mod_id, d["model"])
            if not m_sha:
                continue
            if m_sha not in parsed_cas_cache:
                if len(parsed_cas_cache) > 256:
                    parsed_cas_cache.clear()
                res = parse_cas_all_nodes(read_blob(m_sha), rel_path=d["model"])
                parsed_cas_cache[m_sha] = res if res.get("valid") else None
            geom = parsed_cas_cache[m_sha]
            if not geom:
                skipped_unparsed += 1
                continue

            role = infer_strat_role(d["type"], d["skeleton"])
            if m_sha not in mesh_entries:
                mesh_entries[m_sha] = {
                    "msha": m_sha,
                    "m8": m_sha[:8],
                    "key": d["type"],
                    "mp": d["model"].lower(),
                    "strat_role": role,
                    "skels": [d["skeleton"]] if d["skeleton"] else [],
                    "source_cat": "15_stratmap",
                    "skins": [],
                    "_seen_csha": set(),
                }
            elif d["skeleton"] and d["skeleton"] not in mesh_entries[m_sha]["skels"]:
                mesh_entries[m_sha]["skels"].append(d["skeleton"])

            me = mesh_entries[m_sha]
            # Limit to unique texture blobs per mod to keep renders fast & clean
            seen_dsha_this_mod: set[str] = set()
            for fac, tp in d["textures"]:
                d_sha = resolve_file_sha(mod_id, tp)
                if not d_sha:
                    skipped_notex += 1
                    continue
                if d_sha in seen_dsha_this_mod:
                    continue
                seen_dsha_this_mod.add(d_sha)

                csha = hashlib.sha256(f"{m_sha}|{d_sha}".encode()).hexdigest()
                if csha in me["_seen_csha"]:
                    continue
                me["_seen_csha"].add(csha)
                cid = csha[:16]
                skin_seq += 1

                front_p = IMG_DIR / f"{cid}__front.webp"
                back_p = IMG_DIR / f"{cid}__back.webp"
                force_rerender = ("--force" in sys.argv) or (geom.get("node_count", 1) > 1) or ("princess" in (d["skeleton"] or "").lower())
                if cid not in rendered_cids and (force_rerender or not front_p.exists() or not back_p.exists()):
                    try:
                        if d_sha not in tex_cache:
                            if len(tex_cache) > 128:
                                tex_cache.clear()
                            raw_t = read_blob(d_sha)
                            dds_i = raw_t.find(b"DDS ")
                            buf = raw_t[dds_i:] if dds_i >= 0 else raw_t
                            tex_cache[d_sha] = Image.open(io.BytesIO(buf)).convert("RGBA")
                        im0 = tex_cache[d_sha]
                        xforms = get_skel_xforms(d["skeleton"], mod_id)
                        pos = list(geom["positions"])
                        nrm = list(geom["normals"])
                        nb = len(xforms)
                        for vi in range(geom["vertex_count"]):
                            bi = geom["bone_indices"][vi] - 1
                            if 0 <= bi < nb:
                                r0, r1, r2, wp = xforms[bi]
                                vx, vy, vz = pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]
                                pos[vi * 3] = r0[0] * vx + r0[1] * vy + r0[2] * vz + wp[0]
                                pos[vi * 3 + 1] = r1[0] * vx + r1[1] * vy + r1[2] * vz + wp[1]
                                pos[vi * 3 + 2] = r2[0] * vx + r2[1] * vy + r2[2] * vz + wp[2]
                                nx, ny, nz = nrm[vi * 3], nrm[vi * 3 + 1], nrm[vi * 3 + 2]
                                nrm[vi * 3] = r0[0] * nx + r0[1] * ny + r0[2] * nz
                                nrm[vi * 3 + 1] = r1[0] * nx + r1[1] * ny + r1[2] * nz
                                nrm[vi * 3 + 2] = r2[0] * nx + r2[1] * ny + r2[2] * nz
                        uv = geom["uvs"]
                        idxs = geom["indices"]
                        base = bytearray()
                        base.extend(struct.pack("<I", geom["vertex_count"]))
                        base.extend(struct.pack(f"<{len(pos)}f", *pos))
                        base.extend(struct.pack(f"<{len(uv)}f", *uv))
                        base.extend(struct.pack(f"<{len(nrm)}f", *nrm))
                        base.extend(struct.pack("<I", len(idxs)))
                        base.extend(struct.pack(f"<{len(idxs)}I", *idxs))
                        base.extend(bytes([0] * (len(idxs) // 3)))
                        base.extend(struct.pack("<II", *im0.size))
                        base.extend(im0.tobytes())
                        base.extend(struct.pack("<II", 0, 0))
                        for out_p, yaw in ((front_p, 18.0), (back_p, 198.0)):
                            payload = bytes(base) + struct.pack("<IIff", 384, 384, yaw, 8.0)
                            proc = subprocess.run([RENDER_BIN], input=payload, capture_output=True, check=True)
                            Image.frombytes("RGBA", (384, 384), proc.stdout).resize((256, 256), Image.Resampling.LANCZOS).save(out_p, format="WEBP", quality=82)
                        rendered_cids.add(cid)
                    except Exception as exc:
                        errors += 1
                        if errors <= 15:
                            print(f"[ERR] {mod_id}/{d['type']} ({d['model']}): {exc}", file=sys.stderr)
                        continue

                me["skins"].append({
                    "code": f"M2-ST{skin_seq:04d}",
                    "csha": csha,
                    "cid": cid,
                    "mod": mod_id,
                    "fac": fac,
                    "dsha": d_sha,
                    "dp": tp.lower(),
                    "occ": f"`{mod_id}`/{d['type']}(`{fac}`)",
                })

        print(f"  [{mod_id}] meshes={len(mesh_entries)} rendered_cids={len(rendered_cids)} err={errors} elapsed={time.time()-t0:.1f}s")

    out_list = []
    for me in mesh_entries.values():
        me.pop("_seen_csha", None)
        if me["skins"]:
            out_list.append(me)
    out_list.sort(key=lambda x: (x["strat_role"], x["key"]))

    OUT_JSON.write_text(json.dumps(out_list, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    con.close()
    rc = Counter(x["strat_role"] for x in out_list)
    print(f"DONE stratmap.json: {len(out_list)} meshes, {sum(len(x['skins']) for x in out_list)} skins, skipped_unparsed={skipped_unparsed}, skipped_notex={skipped_notex}, err={errors}")
    print("Roles:", dict(rc.most_common()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
