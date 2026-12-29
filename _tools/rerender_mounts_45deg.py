#!/usr/bin/env python3
"""Re-render all mount.json thumbnails uniformly at hero 3/4 side angle.

Matches `hospital_knights_horse_lod0.mesh` (`0009a302a321f94c__front.webp`):
  - front: yaw = 45.0 deg, pitch = 8.0 deg
  - back:  yaw = 225.0 deg, pitch = 8.0 deg
"""

from __future__ import annotations

import io
import json
import sqlite3
import struct
import subprocess
import sys
import time
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MOUNT_JSON = ROOT / "static" / "data" / "rigs" / "mount.json"
IMG_DIR = ROOT / "static" / "images"
RENDER_BIN = str(ROOT / "_tools" / "tpose_render")
DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import extract_mesh_geometry_bytes  # noqa: E402


def read_blob(cur: sqlite3.Cursor, sha: str) -> bytes:
    row = cur.execute("SELECT vault FROM blobs WHERE sha256=?", (sha,)).fetchone()
    if not row:
        raise FileNotFoundError(f"Blob not found: {sha}")
    vroot = "/home/kiwi/M2TW_Dev/asset-vault/objects" if row[0] == "media" else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
    return Path(f"{vroot}/{sha[:2]}/{sha}").read_bytes()


def load_dds(cur: sqlite3.Cursor, sha: str) -> Image.Image:
    raw = read_blob(cur, sha)
    idx = raw.find(b"DDS ")
    if idx < 0:
        raise ValueError(f"No DDS header in blob {sha[:12]}")
    return Image.open(io.BytesIO(raw[idx:])).convert("RGBA")


def pick_best_variant(items: list[dict], uv: list[float], im: Image.Image) -> dict:
    """Pick the submesh variant that best matches the texture (fewest pure-black/transparent samples)."""
    if len(items) == 1:
        return items[0]
    tw, th = im.size
    px = im.load()
    best_item = items[0]
    best_score = (-1.0, -1)
    for it in items:
        idxs = it["indices"]
        tris = len(idxs) // 3
        if tris == 0:
            continue
        step = max(1, tris // 120)
        good = 0
        total = 0
        for t in range(0, tris, step):
            i0, i1, i2 = idxs[t * 3], idxs[t * 3 + 1], idxs[t * 3 + 2]
            u = ((uv[i0 * 2] + uv[i1 * 2] + uv[i2 * 2]) / 3.0) % 1.0
            v = ((uv[i0 * 2 + 1] + uv[i1 * 2 + 1] + uv[i2 * 2 + 1]) / 3.0) % 1.0
            x = min(tw - 1, max(0, int(u * (tw - 1))))
            y = min(th - 1, max(0, int(v * (th - 1))))
            r, g, b, a = px[x, y]
            total += 1
            if a >= 96 and (r + g + b) > 24:
                good += 1
        cov = (good / total) if total else 0.0
        score = (round(cov, 3), tris)
        if score > best_score:
            best_score = score
            best_item = it
    return best_item


def build_base_payload(geom: dict, im0: Image.Image, im1: Image.Image | None) -> bytearray:
    pos = geom["positions"]
    uv = list(geom["uvs"])
    nrm = geom["normals"]
    indices: list[int] = []
    tslots: list[int] = []
    scaled: set[int] = set()
    has_t1 = im1 is not None
    for grp, items in geom["groups"].items():
        if not items:
            continue
        if len(items) > 1 and any(k in grp.lower() for k in ("barding", "bardatura", "harnais", "attach")):
            chosen = pick_best_variant(items, uv, im0)
        else:
            chosen = items[0]
        idxs = chosen["indices"]
        slot = 0
        if has_t1:
            u_min = min(uv[i * 2] for i in idxs)
            u_max = max(uv[i * 2] for i in idxs)
            if u_min >= 0.49:
                slot = 1
                for i in set(idxs):
                    if i not in scaled:
                        uv[i * 2] = (uv[i * 2] - 0.5) * 2.0
                        scaled.add(i)
            elif u_max <= 0.51:
                for i in set(idxs):
                    if i not in scaled:
                        uv[i * 2] *= 2.0
                        scaled.add(i)
        indices.extend(idxs)
        tslots.extend([slot] * (len(idxs) // 3))

    payload = bytearray()
    payload.extend(struct.pack("<I", geom["vertex_count"]))
    payload.extend(struct.pack(f"<{len(pos)}f", *pos))
    payload.extend(struct.pack(f"<{len(uv)}f", *uv))
    payload.extend(struct.pack(f"<{len(nrm)}f", *nrm))
    payload.extend(struct.pack("<I", len(indices)))
    payload.extend(struct.pack(f"<{len(indices)}I", *indices))
    payload.extend(bytes(tslots))
    payload.extend(struct.pack("<II", *im0.size))
    payload.extend(im0.tobytes())
    if im1 is not None:
        payload.extend(struct.pack("<II", *im1.size))
        payload.extend(im1.tobytes())
    else:
        payload.extend(struct.pack("<II", 0, 0))
    return payload


def main() -> int:
    mounts = json.loads(MOUNT_JSON.read_text(encoding="utf-8"))
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = con.cursor()

    tex_cache: dict[str, Image.Image] = {}
    t0 = time.time()
    rendered_combos = 0
    errors = 0

    for mi, m in enumerate(mounts, 1):
        msha = m.get("msha")
        if not msha:
            continue
        try:
            geom = extract_mesh_geometry_bytes(read_blob(cur, msha))
        except Exception as exc:
            errors += 1
            print(f"[ERR mesh {mi}/{len(mounts)}] {m['key']} ({msha[:12]}): {exc}", file=sys.stderr)
            continue

        for s in m.get("skins") or []:
            dsha = s.get("dsha")
            asha = s.get("asha") or ""
            cid = s.get("cid")
            if not dsha or not cid:
                continue
            try:
                if dsha not in tex_cache:
                    if len(tex_cache) > 128:
                        tex_cache.clear()
                    tex_cache[dsha] = load_dds(cur, dsha)
                im0 = tex_cache[dsha]
                im1 = None
                if asha:
                    if asha not in tex_cache:
                        tex_cache[asha] = load_dds(cur, asha)
                    im1 = tex_cache[asha]

                base = build_base_payload(geom, im0, im1)
                for suffix, yaw in (("__front.webp", 45.0), ("__back.webp", 225.0)):
                    payload = bytes(base) + struct.pack("<IIff", 512, 512, yaw, 8.0)
                    proc = subprocess.run([RENDER_BIN], input=payload, capture_output=True, check=True)
                    img = Image.frombytes("RGBA", (512, 512), proc.stdout).resize((256, 256), Image.Resampling.LANCZOS)
                    img.save(IMG_DIR / f"{cid}{suffix}", format="WEBP", quality=85)
                rendered_combos += 1
            except Exception as exc:
                errors += 1
                print(f"[ERR skin {mi}/{len(mounts)}] {m['key']} ({cid}): {exc}", file=sys.stderr)

        if mi % 25 == 0 or mi == len(mounts):
            print(f"[{mi}/{len(mounts)}] combos={rendered_combos} err={errors} elapsed={time.time()-t0:.1f}s")

    con.close()
    print(f"DONE mounts={len(mounts)} combos={rendered_combos} err={errors} elapsed={time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
