#!/usr/bin/env python3
"""Turn the pictures in art_src/ into the files the e-paper frame downloads.

    pip install pillow
    python calendar/build.py

Reads   art_src/*.png|jpg|jpeg|webp  and  art.csv (file,title,description,fit)
Writes  bin/<id>.bin   480x400, 1 bit/pixel, MSB first, 1 = white   (what the frame draws)
        png/<id>.png   the same pixels, for the gallery page
        art.tsv        list the frame picks from
        art.json       list the gallery page reads
"""
import csv
import json
import re
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 480, 400          # must match ART_W / ART_H in the firmware's layout.h


def fit(img, mode):
    """'contain' (default) keeps the whole picture on white; 'cover' fills the box and crops."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
    img = img.convert("L")
    if mode == "cover":
        return ImageOps.fit(img, (WIDTH, HEIGHT), Image.LANCZOS)
    img = ImageOps.contain(img, (WIDTH, HEIGHT), Image.LANCZOS)
    page = Image.new("L", (WIDTH, HEIGHT), 255)
    page.paste(img, ((WIDTH - img.width) // 2, (HEIGHT - img.height) // 2))
    return page


def atkinson(img):
    """Dither to black/white. Atkinson keeps paper white and line work crisp."""
    px = [float(v) for v in img.getdata()]
    for y in range(HEIGHT):
        for x in range(WIDTH):
            i = y * WIDTH + x
            new = 255.0 if px[i] >= 128 else 0.0
            err = (px[i] - new) / 8
            px[i] = new
            for dx, dy in ((1, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (0, 2)):
                if 0 <= x + dx < WIDTH and y + dy < HEIGHT:
                    px[i + dy * WIDTH + dx] += err
    out = Image.new("L", (WIDTH, HEIGHT))
    out.putdata([int(v) for v in px])
    return out.convert("1", dither=Image.NONE)


def clean(text):
    return " ".join((text or "").split())


def main():
    meta = {}
    if (HERE / "art.csv").exists():
        with open(HERE / "art.csv", newline="", encoding="utf-8") as f:
            meta = {row["file"]: row for row in csv.DictReader(f)}

    (HERE / "bin").mkdir(exist_ok=True)
    (HERE / "png").mkdir(exist_ok=True)
    items, used = [], set()
    for src in sorted((HERE / "art_src").iterdir()):
        if src.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue
        art_id = re.sub(r"[^a-z0-9]+", "-", src.stem.lower()).strip("-") or "art"
        while art_id in used:
            art_id += "-2"
        used.add(art_id)
        row = meta.get(src.name, {})
        with Image.open(src) as im:
            page = fit(im, clean(row.get("fit")) or "contain")
        page = ImageOps.autocontrast(page, cutoff=1).filter(ImageFilter.UnsharpMask(radius=1.2, percent=80))
        bw = atkinson(page)
        bw.save(HERE / "png" / f"{art_id}.png", optimize=True)
        (HERE / "bin" / f"{art_id}.bin").write_bytes(bw.tobytes())
        item = {"id": art_id,
                "title": clean(row.get("title")) or src.stem.replace("-", " ").replace("_", " ").title(),
                "desc": clean(row.get("description"))}
        if len(item["desc"]) > 90:
            print(f"note: {src.name}: description may be cut off on the frame (about 2 lines fit)")
        items.append(item)

    for folder, suffix in (("bin", ".bin"), ("png", ".png")):   # drop outputs of deleted pictures
        for f in (HERE / folder).glob("*" + suffix):
            if f.stem not in used:
                f.unlink()

    (HERE / "art.tsv").write_text(
        "".join(f"{i['id']}\tbin/{i['id']}.bin\t{i['title']}\t{i['desc']}\n" for i in items), encoding="utf-8")
    (HERE / "art.json").write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"built {len(items)} picture(s)")


if __name__ == "__main__":
    main()
