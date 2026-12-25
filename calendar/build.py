#!/usr/bin/env python3
"""Build the pictures the e-paper frame downloads.

    pip install pillow
    python calendar/build.py            # rebuild the pictures listed in birds.csv
    python calendar/build.py --birds    # first refresh that list from recent sightings near you

Writes  bin/<id>.g2    480x360, 2 bits/pixel (0 black .. 3 white), MSB first   (what the frame draws)
        art.tsv        list the frame picks from
        birds.csv      the birds behind it (with --birds)
        CREDITS.md     who drew each plate
"""
import argparse
import csv
import datetime as dt
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 480, 360          # must match ART_W / ART_H in the firmware's layout.h

# birds seen around here
PLACE, LAT, LON, RADIUS_KM = "Ancaster", 43.218, -79.987, 25
DAYS, BIRDS = 7, 40

PLATES = "https://raw.githubusercontent.com/arnegiacomo/fugleramme/main/assets/artwork/classic/"
ARTISTS = {"audubon": "J. J. Audubon", "gould": "John Gould", "vonwright": "the von Wright brothers",
           "fuertes": "L. A. Fuertes", "dresser": "H. E. Dresser", "dekay": "J. E. DeKay",
           "keulemans": "J. G. Keulemans", "wilson": "Alexander Wilson"}


def get(url, limit=8_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": "calendar-frame/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"unexpectedly large download: {url}")
    return data


def refresh_birds():
    """Most-reported birds near you lately (iNaturalist) that have a plate."""
    plates = json.loads(get(PLATES + "manifest.json"))
    query = {"lat": LAT, "lng": LON, "radius": RADIUS_KM, "iconic_taxa": "Aves", "verifiable": "true",
             "d1": str(dt.date.today() - dt.timedelta(days=DAYS)), "per_page": BIRDS * 2}
    found = json.loads(get("https://api.inaturalist.org/v1/observations/species_counts?"
                           + urllib.parse.urlencode(query)))["results"]
    rows = []
    for item in found:
        taxon = item["taxon"]
        slug = re.sub(r"[^a-z]+", "-", taxon["name"].lower()).strip("-")
        plate = plates.get(f"birds/{slug}.webp")
        if not plate:
            continue
        rows.append({"id": slug, "name": taxon.get("preferred_common_name") or taxon["name"],
                     "scientific": taxon["name"], "count": item["count"], "artist": plate.get("source", ""),
                     "original": plate.get("url", "")})
        if len(rows) == BIRDS:
            break
    if not rows:
        raise SystemExit("no birds found; keeping the previous list")
    with open(HERE / "birds.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} local birds listed")


def plate_path(slug):
    """The downloaded plate (cached, not committed)."""
    assert re.fullmatch(r"[a-z]+(-[a-z]+)+", slug), slug
    path = HERE / "birds_cache" / f"{slug}.webp"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        data = get(f"{PLATES}birds/{slug}.webp")
        Image.open(io.BytesIO(data)).verify()
        path.write_bytes(data)
    return path


def fit(img):
    """The whole picture, as large as it goes, centred on white."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
    img = ImageOps.contain(img.convert("L"), (WIDTH, HEIGHT), Image.LANCZOS)
    page = Image.new("L", (WIDTH, HEIGHT), 255)
    page.paste(img, ((WIDTH - img.width) // 2, (HEIGHT - img.height) // 2))
    return page


def four_greys(page):
    """Dither to the panel's four shades and pack them, four pixels to a byte."""
    page = ImageOps.autocontrast(page, cutoff=1)
    page = page.point(lambda v: 255 if v >= 232 else round(255 * (v / 255) ** 1.15))  # clean paper, firmer ink
    palette = Image.new("P", (1, 1))
    palette.putpalette([v for grey in (0, 85, 170, 255) for v in (grey, grey, grey)])
    levels = page.convert("RGB").quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG).tobytes()
    return bytes((levels[i] << 6) | (levels[i + 1] << 4) | (levels[i + 2] << 2) | levels[i + 3]
                 for i in range(0, len(levels), 4))


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_credits():
    lines = ["# Picture credits", "",
             "Bird plates: digital restorations from [Fugleramme](https://github.com/arnegiacomo/fugleramme),",
             "[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Changed here: resized and reduced",
             "to four greys (shared under the same licence). Sighting counts:",
             "[iNaturalist](https://www.inaturalist.org).", ""]
    for b in read_csv(HERE / "birds.csv"):
        artist = ARTISTS.get(b["artist"], b["artist"].title())
        lines.append(f"- {b['name']}: after {artist} ([original]({b['original']}))")
    (HERE / "CREDITS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--birds", action="store_true", help="refresh birds.csv from recent sightings")
    if ap.parse_args().birds:
        refresh_birds()

    (HERE / "bin").mkdir(exist_ok=True)
    period = "this week" if DAYS == 7 else f"in the last {DAYS} days"
    rows = []
    for b in read_csv(HERE / "birds.csv"):
        with Image.open(plate_path(b["id"])) as im:
            (HERE / "bin" / f"{b['id']}.g2").write_bytes(four_greys(fit(im)))
        times = "once" if b["count"] == "1" else f"{int(b['count'])} times"
        desc = f"{b['scientific']} · Seen {times} {period}"   # the frame shows what follows the dot on its own
        rows.append((b["id"], b["name"], desc))

    used = {r[0] for r in rows}
    for f in (HERE / "bin").glob("*.g2"):   # drop birds no longer listed
        if f.stem not in used:
            f.unlink()

    (HERE / "art.tsv").write_text("".join(f"{i}\tbin/{i}.g2\t{name}\t{desc}\n" for i, name, desc in rows),
                                  encoding="utf-8")
    write_credits()
    print(f"built {len(rows)} picture(s)")


if __name__ == "__main__":
    main()
