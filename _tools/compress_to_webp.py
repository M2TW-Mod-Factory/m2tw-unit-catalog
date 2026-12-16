from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image

ROOT = Path("/home/kiwi/M2TW_Dev/unit_model_catalog")
IMG_DIR = ROOT / "static" / "images"
DOCS_DIR = ROOT / "docs"


def convert_one(png_path: Path) -> bool:
    webp_path = png_path.with_suffix(".webp")
    try:
        if not webp_path.exists():
            with Image.open(png_path) as im:
                im.save(webp_path, "WEBP", quality=82, method=4)
        png_path.unlink()
        return True
    except Exception:
        return False


def main():
    pngs = sorted(IMG_DIR.glob("*.png"))
    print(f"Converting {len(pngs)} PNGs to WebP (quality=82)...")
    done = 0
    ok = 0
    with ProcessPoolExecutor(max_workers=4) as ex:
        for res in ex.map(convert_one, pngs, chunksize=200):
            done += 1
            if res:
                ok += 1
            if done % 5000 == 0 or done == len(pngs):
                print(f"WebP progress: {done}/{len(pngs)} (ok={ok})")

    print("Updating .md image links (.png -> .webp)...")
    updated_md = 0
    for md in DOCS_DIR.rglob("*.md"):
        t = md.read_text(encoding="utf-8")
        if ".png)" in t:
            md.write_text(t.replace(".png)", ".webp)"), encoding="utf-8")
            updated_md += 1
    print(f"Done! Updated {updated_md} markdown files.")


if __name__ == "__main__":
    main()
