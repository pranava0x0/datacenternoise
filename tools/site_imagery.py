"""Dated aerial photos of each modeled site before, during and after construction.

    python3 tools/site_imagery.py sheet [<id> ...] --out DIR   one contact sheet per site, every photo date on file
    python3 tools/site_imagery.py fetch [<id> ...]             download the dates chosen in the review file
    python3 tools/site_imagery.py index                        rewrite data/site_imagery.js, no network

Photos are USDA NAIP (public domain, 0.3 to 1 m pixels, flown every two or three years), read from the Microsoft
Planetary Computer without an account. A person looks at the contact sheet, then writes the chosen dates in
research/datasets/site-imagery.json with a stage (before, building or running) and what the photo shows. A photo is
evidence of what stood there that day. It cannot show whether equipment was running. sheet and fetch need Pillow.
"""
import argparse
import io
import json
import math
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noise_data
import noise_pages
import site_components

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "research/datasets/site-imagery.json"
OUT = ROOT / "data/site_imagery.js"
PHOTOS = ROOT / "data/aerial"
API = "https://planetarycomputer.microsoft.com/api/"
CREDIT = "USDA NAIP aerial photo, public domain."
STAGES = {"before": "Before", "building": "Under construction", "running": "Built"}
WIDE, CLOSE = 1500, {"running": 1500, "building": 1100, "before": 900}      # most pixels on the longest side
      # meters around an outline; most outlines for one kind of equipment


def get(url, body=None):
    """One request, tried up to four times."""
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"} if body else {})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(3)


def origin(tid):
    """Latitude and longitude of the model's local (0, 0)."""
    own = ROOT / "research/sites" / (tid + ".json")
    d = json.loads(own.read_text()) if own.exists() else json.loads(REVIEW.read_text())["sites"][tid]
    return d["lat"], d["lon"]


def frame(tid, close=False):
    """North-up box in degrees around the model's map, which may be turned; close: only the campus and its edges."""
    d = noise_data.load(ROOT, tid)
    g, a, (lat, lon) = d["grid"], math.radians(d["rotation_deg"] or 0), origin(tid)
    x0, z0, x1, z1 = g["x0"], g["z0"], g["x0"] + g["nx"] * g["cell"], g["z0"] + g["nz"] * g["cell"]
    if close:
        f = d["site"]["fence"]
        x0, z0, x1, z1 = f[0] - 80, f[1] - 80, f[2] + 80, f[3] + 80
    east = [x * math.cos(a) - z * math.sin(a) for x in (x0, x1) for z in (z0, z1)]
    north = [x * math.sin(a) + z * math.cos(a) for x in (x0, x1) for z in (z0, z1)]
    kx, kz = 111320 * math.cos(math.radians(lat)), 110540      # same scale the map page uses
    return {"lat": lat, "lon": lon, "rot": d["rotation_deg"] or 0,
            "bbox": [round(v, 7) for v in (lon + min(east) / kx, lat + min(north) / kz, lon + max(east) / kx, lat + max(north) / kz)],
            "meters": [max(east) - min(east), max(north) - min(north)]}


def dates(bbox):
    """{date: {gsd, items}} for every photo that touches the box."""
    found = json.loads(get(API + "stac/v1/search", json.dumps({"collections": ["naip"], "bbox": bbox, "limit": 200}).encode()))
    out = {}
    for f in sorted(found["features"], key=lambda f: f["properties"]["datetime"]):
        row = out.setdefault(f["properties"]["datetime"][:10], {"gsd": round(f["properties"]["gsd"], 1), "items": []})
        row["items"].append(f["id"])
    return out


def photo(f, items, width):
    """The tiles of one date joined into one north-up picture, and the share of it they cover."""
    from PIL import Image, ImageFilter
    s = width / max(f["meters"])
    size = [round(m * s) for m in f["meters"]]
    base = Image.new("RGBA", size)
    for item in items:
        tile = get(API + "data/v1/item/bbox/%s/%dx%d.png?collection=naip&item=%s&assets=image&asset_bidx=image%%7C1,2,3&resampling=bilinear"
                   % (",".join(map(str, f["bbox"])), *size, item))
        tile = Image.open(io.BytesIO(tile)).convert("RGBA")
        tile.putalpha(tile.getchannel("A").filter(ImageFilter.MinFilter(5)))      # drop the dark rim; tiles overlap
        base.alpha_composite(tile)
    solid = sum(base.getchannel("A").histogram()[128:]) / (size[0] * size[1])
    return base.convert("RGB"), solid, 1 / s


def near(all_dates, day):
    """Tiles of one flight can carry dates a few weeks apart; join those of the same season, the chosen day on top."""
    picked = [d for d in all_dates if d[:4] == day[:4]]
    return [i for d in sorted(picked, key=lambda d: d == day) for i in all_dates[d]["items"]]


def sheet(tid, folder):
    from PIL import Image, ImageDraw
    f, side = frame(tid, close=True), 460
    every = {d: r for d, r in dates(f["bbox"]).items() if d >= "2014"}
    page = Image.new("RGB", (side * 4, (side + 18) * math.ceil(len(every) / 4)), "white")
    draw = ImageDraw.Draw(page)
    for n, (day, row) in enumerate(every.items()):
        im, solid, _ = photo(f, row["items"], side)
        x, y = n % 4 * side, n // 4 * (side + 18)
        page.paste(im, (x, y + 18))
        draw.text((x + 4, y + 3), "%s  %s m  %d%%" % (day, row["gsd"], 100 * solid), fill="black")
    page.save(Path(folder) / (tid + ".jpg"), quality=85)
    return tid, list(every)


def fetch(tid):
    """The newest photo at the size of the noise map, and every chosen photo close up on the campus."""
    chosen, notes = json.loads(REVIEW.read_text())["sites"][tid]["photos"], {}
    wide, close = frame(tid), frame(tid, close=True)
    every = dates(wide["bbox"])
    for p in chosen:
        gsd = every[p["date"]]["gsd"]
        jobs = [("", close, min(CLOSE[p["stage"]], round(max(close["meters"]) / gsd)))] + ([("-map", wide, WIDE)] if p is chosen[-1] else [])
        for suffix, box, width in jobs:
            im, solid, pixel = photo(box, near(every, p["date"]), width)
            path = PHOTOS / tid / (p["date"] + suffix + ".jpg")
            path.parent.mkdir(parents=True, exist_ok=True)
            im.save(path, quality=78, optimize=True, progressive=True)
            notes[p["date"]] = {"camera_m": gsd, "pixel_m": round(max(pixel, gsd), 2), "covered": round(solid, 3)} if not suffix else notes[p["date"]]
    return tid, {**{k: wide[k] for k in ("lat", "lon", "rot", "bbox")}, "close": close["bbox"], "close_m": [round(m, 1) for m in close["meters"]]}, notes


def hull(pts):
    pts = sorted(set(pts))
    def half(row):
        out = []
        for p in row:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]):
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def marks(tid, r):
    """Outlines of the equipment and buildings the model counts, in percent of the close-up photo, with ids from site_components."""
    d, names = noise_data.load(ROOT, tid), {c["id"]: c for c in site_components.read() if c["site"] == tid}
    a, (lat, lon), b = math.radians(r["rot"]), (r["lat"], r["lon"]), r["close"]
    west, north = (b[0] - lon) * 111320 * math.cos(math.radians(lat)), (b[3] - lat) * 110540

    def percent(ring):
        return [[round(100 * (x * math.cos(a) - z * math.sin(a) - west) / r["close_m"][0], 2),
                 round(100 * (north - x * math.sin(a) - z * math.cos(a)) / r["close_m"][1], 2)] for x, z in ring]
    out, pad = [], site_components.PAD
    for gid, kind, points in site_components.groups(d):
        row = names[gid]
        out.append({"id": gid, "kind": kind, "n": len(points), "type": site_components.label(row), "status": row["review_status"],
                    "rings": [percent(hull([(x + i, z + j) for x, z in near for i in (-pad, pad) for j in (-pad, pad)]))
                              for near in sorted(site_components.grouped(sorted(points), 24), key=lambda g: (-len(g), min(g)))]})
    for bid, wall, points, _ in site_components.blocks(d):
        ring = percent(points)
        if not wall and any(0 < x < 100 and 0 < y < 100 for x, y in ring):
            out.append({"id": bid, "kind": "building", "type": site_components.label(names[bid]), "name": names[bid]["name"], "rings": [ring]})
    for bid, b in site_components.barriers(tid).items():
        line = percent(b["pts"]) if b.get("pts") else []
        if any(0 < x < 100 and 0 < y < 100 for x, y in line):
            out.append({"id": bid, "kind": "wall", "type": site_components.label(names[bid]), "name": b["name"], "h": b["h"], "basis": b["height_basis"],
                        "in_model": b["in_model"], "rings": [line]})
    return out


def index():
    sites = {}
    for tid, r in json.loads(REVIEW.read_text())["sites"].items():
        folder = "data/aerial/%s/" % tid
        sites[tid] = {**{k: r[k] for k in ("lat", "lon", "rot", "bbox", "close_m", "fit")}, "map": folder + r["photos"][-1]["date"] + "-map.jpg", "marks": marks(tid, r),
                      "missing": [{"id": c["id"], "type": site_components.label(c), "name": c["name"], "n": c["count"]} for c in site_components.read() if c["site"] == tid and c["origin"] == "observed" and c["review_status"] != "remove"],
                      "photos": [{**{k: p[k] for k in ("date", "stage", "note", "pixel_m")}, "image": folder + p["date"] + ".jpg"} for p in r["photos"]]}
    return "window.SITE_IMAGERY = " + json.dumps({"credit": CREDIT, "stages": STAGES, "sites": sites}, separators=(",", ":"), ensure_ascii=False) + ";\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("sheet", "fetch", "index"))
    p.add_argument("ids", nargs="*")
    p.add_argument("--out", default=".")
    a = p.parse_args()
    ids = a.ids or list(noise_pages.SITES)
    if a.command == "sheet":
        with ThreadPoolExecutor(6) as pool:
            for tid, found in pool.map(lambda t: sheet(t, a.out), ids):
                print(tid, *found)
    if a.command == "fetch":
        with ThreadPoolExecutor(6) as pool:
            done = list(pool.map(fetch, ids))
        review = json.loads(REVIEW.read_text())
        for tid, place, notes in done:
            review["sites"][tid].update(place)
            for p in review["sites"][tid]["photos"]:
                p.update(notes[p["date"]])
                print(tid, p["date"], p["stage"], p["pixel_m"], "m, covers", p["covered"])
        REVIEW.write_text(json.dumps(review, indent=1, ensure_ascii=False) + "\n")
    if a.command in ("fetch", "index"):
        OUT.write_text(index())
