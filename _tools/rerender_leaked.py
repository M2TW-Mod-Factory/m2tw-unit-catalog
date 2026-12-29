#!/usr/bin/env python3
"""Targeted re-render of catalog entries that leaked non-body/attachment submeshes.

Uses the updated `is_excluded_for_naked_tpose` rules in `build_full_catalog.py`,
renders ONLY the affected `combo_sha256` entries into `static/images/*.webp`,
and updates the corresponding `catalog_md/*.md` submesh tables in-place.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
CATALOG_ROOT = HERE.parent
IMG_DIR = CATALOG_ROOT / "static" / "images"
MD_ROOT = CATALOG_ROOT / "catalog_md"
DB_PATH = Path("/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db")

sys.path.insert(0, str(HERE))
import build_full_catalog as bfc  # noqa: E402

LEAK_PAT = re.compile(
    r"`(attachments\d*|accesories\d*|accessories\d*|sheath\w*|fodero\w*|nozhn\w*|nozny\w*|holster\w*|scabb?ard\w*|svertok\w*|sumka\w*|flaga?\w*|banner\w*|dao\w*|daoqiao\w*|pole\w*|stirrup\w*|saddle\w*|strap\w*|sling\w*|guige\w*|bandolier\w*|baldric\w*|remen\w*|riemen\w*|correa\w*|courroie\w*|cinghia\w*|passivesword\w*|stquiver\w*|halberd\w*|caimaforshield\w*|nadshield\w*|sword\w*|knife\w*|bow\w*|cloack\w*|primarryactive\w*)`:\s*([^\n,|]+)",
    re.I,
)
BLOCK_COMBO_RE = re.compile(r"\*\*組合 SHA256\*\*：`([0-9a-f]{64})`")


def find_leaked_combos(category_filter: str = "") -> list[tuple[str, Path]]:
    hits: dict[str, Path] = {}
    for md_path in sorted(MD_ROOT.rglob("*.md")):
        if md_path.name == "README.md":
            continue
        if category_filter and md_path.parent.name != category_filter:
            continue
        txt = md_path.read_text(encoding="utf-8", errors="ignore")
        if not LEAK_PAT.search(txt):
            continue
        # Only pick combos inside this md file whose `素體子網格` line contains a leak group
        parts = re.split(r"(?=^## )", txt, flags=re.M)
        for part in parts:
            m_combo = BLOCK_COMBO_RE.search(part)
            if not m_combo:
                continue
            for line in part.splitlines():
                if "**素體子網格**" in line and LEAK_PAT.search(line):
                    hits[m_combo.group(1)] = md_path
                    break
    return list(hits.items())


def lookup_blob_roots(shas: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    if not shas:
        return out
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()
    sha_list = list(shas)
    for i in range(0, len(sha_list), 500):
        chunk = sha_list[i : i + 500]
        ph = ",".join("?" for _ in chunk)
        cur.execute(f"SELECT sha256, vault FROM assets WHERE sha256 IN ({ph})", chunk)
        for sha, vroot in cur.fetchall():
            out[sha] = vroot or "data"
    conn.close()
    return out


def convert_png_to_webp(cid: str, src_dir: Path, dst_dir: Path, quality: int = 82) -> int:
    converted = 0
    for suffix in ("front", "back", "heads"):
        png = src_dir / f"{cid}__{suffix}.png"
        if png.exists():
            webp = dst_dir / f"{cid}__{suffix}.webp"
            with Image.open(png) as im:
                im.save(webp, "WEBP", quality=quality, method=4)
            png.unlink(missing_ok=True)
            converted += 1
    return converted


def _init_worker(img_dir_str: str) -> None:
    bfc.IMG_DIR = Path(img_dir_str)


def _render_and_convert(job: dict, img_dir_str: str, quality: int) -> tuple[str, bool, str, list[str], list[str], int]:
    d = Path(img_dir_str)
    bfc.IMG_DIR = d
    cid = job["combo_sha256"][:16]
    for s in ("front", "back", "heads"):
        (d / f"{cid}__{s}.png").unlink(missing_ok=True)
    cid, ok, msg, kept, stripped = bfc.render_job(job)
    wcnt = 0
    if ok:
        wcnt = convert_png_to_webp(cid, d, d, quality=quality)
    return cid, ok, msg, kept, stripped, wcnt


def update_md_file(md_path: Path, updates: dict[str, tuple[list[str], list[str]]]) -> None:
    txt = md_path.read_text(encoding="utf-8", errors="ignore")
    parts = re.split(r"(?=^## )", txt, flags=re.M)
    changed = False
    new_parts = []
    for part in parts:
        m_combo = BLOCK_COMBO_RE.search(part)
        if m_combo and m_combo.group(1) in updates:
            kept, stripped = updates[m_combo.group(1)]
            kept_str = ", ".join(kept) if kept else "（無）"
            stripped_str = ", ".join(stripped) if stripped else "無"
            part2 = re.sub(
                r"(\| \*\*素體子網格\*\* \| )[^\n]*(\|)",
                lambda m: f"{m.group(1)}{kept_str} {m.group(2)}",
                part,
                count=1,
            )
            part2 = re.sub(
                r"(Mesh 內建：)[^<\n]*",
                lambda m: f"{m.group(1)}{stripped_str}",
                part2,
                count=1,
            )
            if part2 != part:
                changed = True
            new_parts.append(part2)
        else:
            new_parts.append(part)
    if changed:
        md_path.write_text("".join(new_parts), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", default="", help="Only re-render this catalog_md subfolder")
    ap.add_argument("--limit", type=int, default=0, help="Max combos to re-render (0 = all)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--quality", type=int, default=82)
    args = ap.parse_args()

    # Ensure build_full_catalog renders into static/images directly
    bfc.IMG_DIR = IMG_DIR
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    leaked = find_leaked_combos(args.category)
    if args.limit > 0:
        leaked = leaked[: args.limit]
    print(f"Found {len(leaked)} leaked combo entries to re-render (category={args.category or 'ALL'})")
    if not leaked:
        return

    index_data = json.load(open(CATALOG_ROOT / "catalog_index.json", encoding="utf-8"))
    by_combo = {x["combo_sha256"]: x for x in index_data}

    needed_shas: set[str] = set()
    targets: list[tuple[dict, Path]] = []
    for combo_sha, md_path in leaked:
        rec = by_combo.get(combo_sha)
        if not rec:
            continue
        for k in ("mesh_sha256", "diffuse_sha256", "att_sha256"):
            if rec.get(k):
                needed_shas.add(rec[k])
        targets.append((rec, md_path))

    blob_map = lookup_blob_roots(needed_shas)
    jobs = []
    md_by_cid: dict[str, tuple[str, Path]] = {}
    for rec, md_path in targets:
        req_shas = [rec.get("mesh_sha256"), rec.get("diffuse_sha256")]
        if rec.get("att_sha256"):
            req_shas.append(rec["att_sha256"])
        if not all(s and s in blob_map for s in req_shas):
            continue
        job = {
            "combo_sha256": rec["combo_sha256"],
            "mesh_sha256": rec["mesh_sha256"],
            "diffuse_sha256": rec["diffuse_sha256"],
            "att_sha256": rec.get("att_sha256") or "",
            "is_mount": (rec.get("category") == "02_mounts"),
            "blob_map": {s: blob_map[s] for s in req_shas},
        }
        jobs.append(job)
        md_by_cid[rec["combo_sha256"][:16]] = (rec["combo_sha256"], md_path)

    print(f"Prepared {len(jobs)} runnable jobs (missing blob skipped: {len(targets) - len(jobs)})")
    ok_cnt = 0
    err_cnt = 0
    webp_cnt = 0
    md_updates: dict[Path, dict[str, tuple[list[str], list[str]]]] = {}

    img_dir_str = str(IMG_DIR)
    with ProcessPoolExecutor(max_workers=args.workers, initializer=_init_worker, initargs=(img_dir_str,)) as ex:
        futs = [ex.submit(_render_and_convert, j, img_dir_str, args.quality) for j in jobs]
        for idx, fut in enumerate(as_completed(futs), 1):
            cid, ok, msg, kept, stripped, wcnt = fut.result()
            if ok:
                ok_cnt += 1
                webp_cnt += wcnt
                combo_sha, md_path = md_by_cid[cid]
                md_updates.setdefault(md_path, {})[combo_sha] = (kept, stripped)
            else:
                err_cnt += 1
                if err_cnt <= 10:
                    print(f"  [ERR] {cid}: {msg}")
            if idx % 200 == 0 or idx == len(jobs):
                elapsed = time.time() - t0
                print(f"  Progress: {idx}/{len(jobs)} ok={ok_cnt} err={err_cnt} webp={webp_cnt} ({elapsed:.1f}s)", flush=True)

    for md_path, upd in md_updates.items():
        update_md_file(md_path, upd)

    print(f"DONE in {time.time() - t0:.1f}s: ok={ok_cnt}, err={err_cnt}, webp_written={webp_cnt}, md_files_updated={len(md_updates)}")


if __name__ == "__main__":
    main()
