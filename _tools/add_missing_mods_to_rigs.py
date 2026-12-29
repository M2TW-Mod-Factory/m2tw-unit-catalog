"""Incrementally render and append missing Vault mods (`rocex@0.72`, `wars_of_beleriand@1.0`)
into `unit_model_catalog/static/data/rigs/{humanoid,mount,fantasy_nonhuman}.json`.

Uses `tpose_render` + `m2tw_mesh.mesh.is_weapon_kit_group` (including strap/sling stripping).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-atlas")
sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-modeldb")
sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-indexer")
sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-core")

from m2tw_atlas.reskin import decode_texture_bytes
from m2tw_core.cas import object_path
from m2tw_mesh.mesh import extract_mesh_geometry_bytes, is_weapon_kit_group

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
RIG_DIR = ROOT / "static" / "data" / "rigs"
IMG_DIR = ROOT / "static" / "images"
IMG_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
INDEX_DIR = Path("/home/kiwi/M2TW_Dev/m2ex-data-vault/indexes")
MEDIA_OBJ = Path("/home/kiwi/M2TW_Dev/asset-vault/objects")
DATA_OBJ = Path("/home/kiwi/M2TW_Dev/m2ex-data-vault/objects")
RENDER_BIN = "/home/kiwi/M2TW_Dev/unit_model_catalog/_tools/tpose_render"

TARGET_MODS = ["rocex@0.72", "wars_of_beleriand@1.0"]

FEMALE_KW = re.compile(
    r"(female|woman|women|girl|lady|queen|maiden|skaeldmaer|shieldmaiden|melian|haleth|luthien|yavanna|amazzoni|witch|sorceress|valkyrie)",
    re.I,
)
MOUNT_SKEL_PREFIXES = (
    "fs_horse", "fs_heavy_horse", "fs_fast_horse", "fs_camel", "fs_african_elephant",
    "fs_asian_elephant", "fs_forest_elephant", "fs_war_elephant", "fs_warg", "fs_boar",
    "fs_wolf", "fs_bear", "fs_stag", "fs_goat", "fs_chariot", "fs_warwagon",
)
RIDER_SKEL_KW = (
    "sword", "spear", "bow", "crossbow", "musket", "pike", "javelin", "halberd",
    "mace", "two_handed", "2h_", "mtw2_hr_", "mtw2_cr_", "crew", "axe", "lance",
)
NONHUMAN_KW = re.compile(r"(balrog|spider|troll|warg|dragon|werewolf|ent|huorn|golem|daemon|demon|orc|goblin|uruk)", re.I)


def _norm_rel(p: str) -> str:
    s = p.replace("\\", "/").strip().lower()
    if s.startswith("mods/"):
        parts = s.split("/", 2)
        if len(parts) == 3:
            s = parts[2]
    if s.startswith("data/"):
        s = s[5:]
    return s


def _load_cas(sha: str) -> bytes:
    for root in (MEDIA_OBJ, DATA_OBJ):
        p = object_path(root, sha)
        if p.is_file():
            return p.read_bytes()
    raise FileNotFoundError(f"CAS object missing: {sha}")


def _decode_tex(raw: bytes) -> Image.Image:
    im, _ = decode_texture_bytes(raw)
    return im.convert("RGBA")


def _classify_rig(key: str, skels: list[str], mod_id: str) -> tuple[str, str]:
    sk_low = [s.lower() for s in skels]
    has_rider = any(any(rk in s for rk in RIDER_SKEL_KW) for s in sk_low)
    has_mount = any(s.startswith(MOUNT_SKEL_PREFIXES) for s in sk_low)
    if (not has_rider and has_mount) or key.lower().startswith("mount_"):
        return "mount", "nonhuman"
    if mod_id == "wars_of_beleriand@1.0" and NONHUMAN_KW.search(key):
        return "fantasy_nonhuman", "nonhuman"
    if FEMALE_KW.search(key):
        return "humanoid", "female"
    return "humanoid", "male"


def _render_job(job: dict[str, Any]) -> tuple[bool, str, dict[str, Any]]:
    msha = job["msha"]
    m8 = msha[:8]
    csha = job["csha"]
    front_p = IMG_DIR / f"{csha[:16]}__front.webp"
    back_p = IMG_DIR / f"{csha[:16]}__back.webp"
    try:
        mesh_raw = _load_cas(msha)
        g = extract_mesh_geometry_bytes(mesh_raw)
        if not g.get("valid"):
            return False, f"invalid_mesh:{g.get('error')}", {}
        pos = g["positions"]
        uv = list(g["uvs"])
        nrm = g["normals"]
        vcount = g["vertex_count"]

        im0 = _decode_tex(_load_cas(job["dsha"]))
        im1 = None
        if job.get("asha"):
            try:
                im1 = _decode_tex(_load_cas(job["asha"]))
            except (FileNotFoundError, ValueError, OSError):
                im1 = None

        indices: list[int] = []
        tslots: list[int] = []
        scaled_verts: set[int] = set()
        for grp, items in (g.get("groups") or {}).items():
            if not items or is_weapon_kit_group(grp):
                continue
            idxs = items[0].get("indices") or []
            if not idxs:
                continue
            u_min = min(uv[i * 2] for i in idxs)
            u_max = max(uv[i * 2] for i in idxs)
            slot = 0
            if u_min >= 0.49 and im1 is not None:
                slot = 1
                for i in set(idxs):
                    if i not in scaled_verts:
                        uv[i * 2] = (uv[i * 2] - 0.5) * 2.0
                        scaled_verts.add(i)
            elif u_max <= 0.51:
                for i in set(idxs):
                    if i not in scaled_verts:
                        uv[i * 2] *= 2.0
                        scaled_verts.add(i)
            indices.extend(idxs)
            tslots.extend([slot] * (len(idxs) // 3))

        if not indices:
            return False, "empty_indices", {}

        if not (front_p.is_file() and back_p.is_file()):
            base = bytearray()
            base.extend(struct.pack("<I", vcount))
            base.extend(struct.pack(f"<{len(pos)}f", *pos))
            base.extend(struct.pack(f"<{len(uv)}f", *uv))
            base.extend(struct.pack(f"<{len(nrm)}f", *nrm))
            base.extend(struct.pack("<I", len(indices)))
            base.extend(struct.pack(f"<{len(indices)}I", *indices))
            base.extend(bytes(tslots))
            base.extend(struct.pack("<II", *im0.size))
            base.extend(im0.tobytes())
            if im1 is not None:
                base.extend(struct.pack("<II", *im1.size))
                base.extend(im1.tobytes())
            else:
                base.extend(struct.pack("<II", 0, 0))

            w, h, ss = 288, 288, 2
            is_mount = job["rig"] == "mount"
            yf, yb, pitch = (45.0, 225.0, 8.0) if is_mount else (12.0, 192.0, 6.0)
            for out_p, yaw in ((front_p, yf), (back_p, yb)):
                if out_p.is_file():
                    continue
                payload = bytes(base) + struct.pack("<IIff", w * ss, h * ss, yaw, pitch)
                proc = subprocess.run([RENDER_BIN], input=payload, capture_output=True, check=True)
                img = Image.frombytes("RGBA", (w * ss, h * ss), proc.stdout).resize((w, h), Image.Resampling.LANCZOS)
                img.save(out_p, format="WEBP", quality=84)

        entry = {
            "msha": msha,
            "m8": m8,
            "key": job["key"],
            "mp": job["mp"],
            "skels": job["skels"],
            "edu": job["edu"],
            "md": f"{job['key']}__{m8}.md",
            "source_cat": job["source_cat"],
            "entity_type": job["entity_type"],
            "skins": job["skins"],
        }
        return True, "", entry
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}:{exc}", {}


def main() -> None:
    rigs: dict[str, list[dict[str, Any]]] = {}
    existing_mshas: set[str] = set()
    for nm in ("humanoid", "mount", "fantasy_nonhuman", "siege", "weapons"):
        items = json.loads((RIG_DIR / f"{nm}.json").read_text(encoding="utf-8"))
        rigs[nm] = items
        for it in items:
            if it.get("msha"):
                existing_mshas.add(str(it["msha"]).lower())

    print(f"Existing unique mshas in rigs: {len(existing_mshas)}")

    con = sqlite3.connect(DB_PATH)
    jobs: list[dict[str, Any]] = []
    seen_job_msha: set[str] = set()
    next_code = 25000

    for mod_id in TARGET_MODS:
        idx_files = json.loads((INDEX_DIR / f"{mod_id}.json").read_text(encoding="utf-8"))["files"]
        norm_to_sha: dict[str, str] = {}
        for rel, meta in idx_files.items():
            if meta.get("sha256"):
                norm_to_sha[_norm_rel(rel)] = str(meta["sha256"]).lower()

        rows = con.execute(
            "SELECT cr.doc_json FROM mod_record_refs mr "
            "JOIN config_records cr ON mr.record_sha256 = cr.record_sha256 "
            "WHERE mr.mod_id = ? AND cr.kind = 'modeldb'",
            (mod_id,),
        ).fetchall()

        added_mod = 0
        for (doc_str,) in rows:
            doc = json.loads(doc_str)
            meshes = doc.get("meshes") or []
            if not meshes:
                continue
            mp = str(meshes[0])
            msha = norm_to_sha.get(_norm_rel(mp))
            if not msha or msha in existing_mshas or msha in seen_job_msha:
                continue

            ftexs = doc.get("faction_textures") or []
            fatts = {str(a.get("faction") or "").lower(): a for a in (doc.get("faction_attachments") or [])}
            skins: list[dict[str, Any]] = []
            primary_dsha = ""
            primary_asha = ""
            primary_csha = ""

            for ft in ftexs:
                fac = str(ft.get("faction") or "unknown").lower()
                dp = str(ft.get("diffuse_path") or "")
                np_ = str(ft.get("normal_path") or "")
                dsha = norm_to_sha.get(_norm_rel(dp), "")
                if not dsha:
                    continue
                nsha = norm_to_sha.get(_norm_rel(np_), "")
                ap = str((fatts.get(fac) or {}).get("att_diffuse_path") or "")
                asha = norm_to_sha.get(_norm_rel(ap), "") if ap else ""
                csha = hashlib.sha256(f"{msha}|{dsha}|{asha}".encode("utf-8")).hexdigest()
                if not primary_dsha:
                    primary_dsha, primary_asha, primary_csha = dsha, asha, csha
                next_code += 1
                skins.append(
                    {
                        "code": f"M2-{next_code:05d}",
                        "csha": csha,
                        "cid": csha[:16],
                        "mod": mod_id,
                        "fac": fac,
                        "dsha": dsha,
                        "asha": asha,
                        "nsha": nsha,
                        "dp": dp,
                        "occ": f"`{mod_id}`/{doc.get('name', '')}(`{fac}`)",
                        "sub": "",
                        "act": "",
                        "wep": "",
                    }
                )
            if not skins or not primary_dsha:
                continue

            key = str(doc.get("name") or Path(mp).stem)
            skels = [str(s) for s in (doc.get("skeletons") or []) if s]
            rig, etype = _classify_rig(key, skels, mod_id)
            src_cat = (
                "02_mounts"
                if rig == "mount"
                else "03_fantasy_nonhuman"
                if rig == "fantasy_nonhuman"
                else "01_female"
                if etype == "female"
                else "04_fantasy_humanoid"
                if mod_id == "wars_of_beleriand@1.0"
                else "11_other_shared"
            )
            seen_job_msha.add(msha)
            jobs.append(
                {
                    "rig": rig,
                    "entity_type": etype,
                    "source_cat": src_cat,
                    "key": key,
                    "mp": mp,
                    "msha": msha,
                    "dsha": primary_dsha,
                    "asha": primary_asha,
                    "csha": primary_csha,
                    "skels": skels,
                    "edu": f"{mod_id}: {key}",
                    "skins": skins,
                }
            )
            added_mod += 1
        print(f"Queued {added_mod} brand-new LOD0 meshes from {mod_id}")

    con.close()
    print(f"Total render jobs: {len(jobs)}")

    ok = 0
    fail = 0
    fail_reasons: dict[str, int] = {}
    appended_by_rig: dict[str, int] = {}

    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) // 2)) as ex:
        futs = {ex.submit(_render_job, j): j for j in jobs}
        for i, fut in enumerate(as_completed(futs), 1):
            j = futs[fut]
            success, err, entry = fut.result()
            if success:
                rigs[j["rig"]].append(entry)
                ok += 1
                appended_by_rig[j["rig"]] = appended_by_rig.get(j["rig"], 0) + 1
            else:
                fail += 1
                tag = err.split(":", 1)[0]
                fail_reasons[tag] = fail_reasons.get(tag, 0) + 1
            if i % 100 == 0 or i == len(jobs):
                print(f"  progress {i}/{len(jobs)} | ok={ok} fail={fail}", flush=True)

    print(f"Done rendering: ok={ok}, fail={fail}, reasons={fail_reasons}")
    print(f"Appended by rig: {appended_by_rig}")

    manifest: list[dict[str, Any]] = []
    for nm in ("humanoid", "mount", "fantasy_nonhuman", "siege", "weapons"):
        out_txt = json.dumps(rigs[nm], ensure_ascii=False, separators=(",", ":"))
        (RIG_DIR / f"{nm}.json").write_text(out_txt, encoding="utf-8")
        manifest.append(
            {
                "id": nm,
                "meshes": len(rigs[nm]),
                "skins": sum(len(x.get("skins") or []) for x in rigs[nm]),
                "curated": sum(1 for x in rigs[nm] if x.get("curated")),
                "size_kb": max(1, round(len(out_txt.encode("utf-8")) / 1024)),
            }
        )
    (RIG_DIR / "rigs_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print("Updated static/data/rigs/*.json and rigs_manifest.json")


if __name__ == "__main__":
    main()
