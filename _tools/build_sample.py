import io
import json
import sqlite3
import struct
import subprocess
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, "/home/kiwi/M2TW_Dev/M2EX-Mod-Factory/packages/m2tw-mesh")
from m2tw_mesh.mesh import extract_mesh_geometry_bytes, is_weapon_kit_group

DB_PATH = "/home/kiwi/M2TW_Dev/m2ex-data-vault/db/factory.db"
RENDER_BIN = "/home/kiwi/M2TW_Dev/unit_model_catalog/_tools/tpose_render"
OUT_DIR = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
IMG_DIR = OUT_DIR / "images_sample"
IMG_DIR.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()


def decode_texture_bytes(raw: bytes) -> Image.Image:
    dds_idx = raw.find(b"DDS ")
    if dds_idx != -1 and dds_idx <= 128:
        return Image.open(io.BytesIO(raw[dds_idx:])).convert("RGBA")
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def read_blob(sha: str) -> bytes:
    vault = cur.execute("SELECT vault FROM blobs WHERE sha256=?", (sha,)).fetchone()[0]
    root = (
        "/home/kiwi/M2TW_Dev/asset-vault/objects"
        if vault == "media"
        else "/home/kiwi/M2TW_Dev/m2ex-data-vault/objects"
    )
    return Path(f"{root}/{sha[:2]}/{sha}").read_bytes()


def resolve_file(mod_id: str, rel_path: str) -> str | None:
    p = rel_path.replace("\\", "/").lower()
    row = cur.execute(
        "SELECT sha256 FROM files WHERE mod_id=? AND (lower(rel_path)=? OR lower(rel_path)=?) LIMIT 1",
        (mod_id, p, "data/" + p),
    ).fetchone()
    return row[0] if row else None


def is_excluded_for_naked_tpose(grp: str, item_name: str) -> bool:
    if is_weapon_kit_group(grp):
        return True
    g = grp.lower()
    n = item_name.lower()
    if g in ("morda",) or n.startswith("mask"):
        return True
    if any(k in n for k in ("knife", "dagger", "sword", "axe", "spear", "bow", "mace", "halberd", "lance", "gun", "musket", "pistol", "javelin", "pike", "arrow", "bolt", "shield", "quiver")):
        return True
    return False


def render_model_pair(
    mesh_bytes: bytes,
    tex_bytes: bytes,
    out_front: Path,
    out_back: Path,
    yaw_front: float = 12.0,
    yaw_back: float = 192.0,
    pitch: float = 6.0,
    w: int = 320,
    h: int = 320,
):
    g = extract_mesh_geometry_bytes(mesh_bytes)
    if not g.get("valid"):
        raise RuntimeError(f"Invalid mesh: {g.get('error')}")
    pos = g["positions"]
    uv = g["uvs"]
    nrm = g["normals"]
    vcount = g["vertex_count"]

    indices: list[int] = []
    kept_groups: list[str] = []
    stripped_weapons: list[str] = []
    for grp, items in g["groups"].items():
        if not items:
            continue
        if is_excluded_for_naked_tpose(grp, items[0]["name"]):
            stripped_weapons.append(f"`{grp}` ({', '.join(it['name'] for it in items)})")
            continue
        kept_groups.append(f"`{grp}`: {items[0]['name']}" + (f" (+{len(items)-1} 變體)" if len(items) > 1 else ""))
        indices.extend(items[0]["indices"])

    uv_scaled = list(uv)
    if indices:
        body_u_max = max(uv_scaled[i * 2] for i in indices)
        if body_u_max <= 0.51:
            for i in range(0, len(uv_scaled), 2):
                uv_scaled[i] *= 2.0

    im = decode_texture_bytes(tex_bytes)
    tw, th = im.size
    tex_raw = im.tobytes()

    base = bytearray()
    base.extend(struct.pack("<I", vcount))
    base.extend(struct.pack(f"<{len(pos)}f", *pos))
    base.extend(struct.pack(f"<{len(uv_scaled)}f", *uv_scaled))
    base.extend(struct.pack(f"<{len(nrm)}f", *nrm))
    base.extend(struct.pack("<I", len(indices)))
    base.extend(struct.pack(f"<{len(indices)}I", *indices))
    base.extend(struct.pack("<II", tw, th))
    base.extend(tex_raw)

    ss = 2
    for out_path, yaw in [(out_front, yaw_front), (out_back, yaw_back)]:
        payload = bytes(base) + struct.pack("<IIff", w * ss, h * ss, yaw, pitch)
        proc = subprocess.run([RENDER_BIN], input=payload, capture_output=True, check=True)
        out_im = Image.frombytes("RGBA", (w * ss, h * ss), proc.stdout)
        out_im.resize((w, h), Image.Resampling.LANCZOS).save(out_path)

    return kept_groups, stripped_weapons


samples = [
    ("001", "vanilla@m2tw", "dismounted_feudal_knights", "england", "西歐文化圈 · 步兵", 12.0, 192.0, 6.0),
    ("002", "rocss_m2ex@1.00", "shield_maiden", None, "女性獨立 · 女戰士", 12.0, 192.0, 6.0),
    ("003", "vanilla@m2tw", "mount_barded_horse", "england", "戰馬坐騎 · 重裝戰馬", 45.0, 225.0, 8.0),
]

md_lines = [
    "# M2TW 全模組兵模與戰馬圖鑑（範本）",
    "",
    "> **圖鑑規格**：每筆條目皆以 **純 Mesh + 皮膚（無武裝）T-pose 正面／背面雙視角** 呈現，並附上組合敘述、出處、可對應骨架、動作與武裝清單，方便快速比對外觀與套用至新模組。",
    "",
]

for idx, mod_id, key, prefer_faction, cat_label, yf, yb, pitch in samples:
    dj = cur.execute(
        """
        SELECT c.doc_json FROM mod_record_refs m
        JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.mod_id=? AND m.kind='modeldb' AND m.record_key=? LIMIT 1
        """,
        (mod_id, key),
    ).fetchone()[0]
    d = json.loads(dj)
    mesh_path = d["meshes"][0]
    m_sha = resolve_file(mod_id, mesh_path)

    fts = d.get("faction_textures", [])
    ft = next((x for x in fts if prefer_faction and x.get("faction") == prefer_faction), fts[0])
    faction = ft.get("faction", "default")
    tex_path = ft.get("diffuse_path", "")
    t_sha = resolve_file(mod_id, tex_path)

    stem = f"{mod_id.replace('@', '_')}__{key}__{faction}"
    front_png = IMG_DIR / f"{stem}__front.png"
    back_png = IMG_DIR / f"{stem}__back.png"
    kept_groups, stripped_weapons = render_model_pair(
        read_blob(m_sha), read_blob(t_sha), front_png, back_png,
        yaw_front=yf, yaw_back=yb, pitch=pitch
    )

    skels = d.get("skeletons", [])
    skel_summary = []
    for sk in skels:
        srow = cur.execute(
            """
            SELECT c.doc_json FROM mod_record_refs m
            JOIN config_records c ON m.record_sha256 = c.record_sha256
            WHERE m.mod_id=? AND m.kind='skeleton' AND lower(m.record_key)=? LIMIT 1
            """,
            (mod_id, sk.lower()),
        ).fetchone()
        if srow:
            sd = json.loads(srow[0])
            slots = sd.get("slots", {})
            slot_names = list(slots.keys())
            preview = ", ".join(f"`{s}`" for s in slot_names[:10])
            if len(slot_names) > 10:
                preview += f" 等共 **{len(slot_names)}** 項"
            skel_summary.append(f"**`{sk}`**：{preview}")
        else:
            skel_summary.append(f"**`{sk}`**（見共用骨架庫）")

    edu_rows = cur.execute(
        """
        SELECT DISTINCT m.record_key, c.doc_json FROM mod_record_refs m
        JOIN config_records c ON m.record_sha256 = c.record_sha256
        WHERE m.mod_id=? AND m.kind='edu'
        """,
        (mod_id,),
    ).fetchall()
    used_by = []
    for ek, edj in edu_rows:
        ed = json.loads(edj)
        if any(am.lower() == key.lower() for am in ed.get("armour_models", [])) or ed.get("mount", "").lower() == key.lower():
            dk = ed.get("dictionary", "")
            ut = cur.execute(
                """
                SELECT c.doc_json FROM mod_record_refs m
                JOIN config_records c ON m.record_sha256 = c.record_sha256
                WHERE m.mod_id=? AND m.kind='unit_text' AND lower(m.record_key)=? LIMIT 1
                """,
                (mod_id, dk.lower()),
            ).fetchone()
            uname = json.loads(ut[0]).get("name", "").strip() if ut else dk
            used_by.append(f"`{ek}`（{uname}）")

    att_tex = d.get("att_textures", [])
    fac_att = [x for x in d.get("faction_attachments", []) if x.get("faction") == faction]

    md_lines.extend([
        f"## No.{idx}｜`{key}`（`{faction}`）",
        f"**分類**：{cat_label} ｜ **出處**：`{mod_id}`",
        "",
        "| 正面 T-pose（無武裝） | 背面 T-pose（無武裝） |",
        "|:---:|:---:|",
        f"| ![{key} front](images_sample/{front_png.name}) | ![{key} back](images_sample/{back_png.name}) |",
        "",
        "| 項目 | 詳細資料 |",
        "|:---|:---|",
        f"| **出處** | 模組 `{mod_id}` · `modeldb`: `{key}` · 派系皮膚：`{faction}` |",
        f"| **資產路徑** | Mesh: `{mesh_path}`<br>皮膚: `{tex_path}` |",
        f"| **組合敘述** | 純素體／甲冑渲染，子網格包含：{', '.join(kept_groups)}。<br>引用兵種：{', '.join(used_by[:6]) if used_by else '（戰馬／共用坐騎或僅供 modeldb 調用）'} |",
        f"| **可對應骨架** | {', '.join(f'`{s}`' for s in skels) if skels else '無'} |",
        f"| **動作清單** | {'<br>'.join(skel_summary) if skel_summary else '無'} |",
        f"| **武裝清單** | **Mesh 內建武裝組（已隱藏）**：{', '.join(stripped_weapons) if stripped_weapons else '無'}<br>**配件貼圖**：{', '.join(f'`{a}`' for a in att_tex[:6]) + (' ...' if len(att_tex) > 6 else '') if att_tex else '無'}"
        + (f"（派系專用：`{fac_att[0].get('att_diffuse_path')}`）" if fac_att else "")
        + " |",
        "",
        "---",
        "",
    ])

(OUT_DIR / "SAMPLE_範本.md").write_text("\n".join(md_lines), encoding="utf-8")
print("Updated SAMPLE_範本.md with front & back views!")
