"""One reference list of every part, building and power source at every modeled site, kept for review.

    python3 tools/site_components.py build                    refresh the list from the saved models, keeping your review
    python3 tools/site_components.py build --twins ../datacenterdigitaltwins/twins
                                                              also reread the parts inside the reference designs
    python3 tools/site_components.py changes                  what your review changed that the noise models do not have yet
    python3 tools/site_components.py check                    stop if the list is out of date or uses an unknown type

Files: research/datasets/component-types.csv lists the types. research/datasets/site-components.csv has one row per group
of equipment, building, wall, design part, or thing seen but not modeled. Ids such as C1 match the aerial photo labels.

To review, edit only the last five columns: reviewed_type (an id from component-types.csv), reviewed_count, review_status
(open, confirmed, changed, remove or recheck), review_note and reviewed_on. To add something missing, add a row with
origin "observed". Rebuilding keeps both. A row whose place moved after a model change goes back to "recheck".
A review never changes a noise model by itself. Use "changes" to see what to put in the model inputs, then run them again.
"""
import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noise_data
import noise_pages

ROOT = Path(__file__).resolve().parents[1]
TYPES = ROOT / "research/datasets/component-types.csv"
OUT = ROOT / "research/datasets/site-components.csv"
REVIEW = ("reviewed_type", "reviewed_count", "review_status", "review_note", "reviewed_on")
STATUS = ("open", "confirmed", "changed", "remove", "recheck")
FIELDS = ("site", "place", "id", "type", "name", "count", "count_is", "origin", "in_noise_model", "runs", "sound_power_dba",
          "x_m", "z_m", "lat", "lon", "width_m", "depth_m", "height_m", "confidence", "photo_date", "evidence") + REVIEW
LETTER = {"chiller": "C", "drycooler": "D", "xfmr": "X", "diesel": "G", "gas_recip": "E", "gas_turbine": "T"}
PAD, MOST = 5, 8          # outline margin in meters; most outlines per kind on one photo
# Model kind, then words in its name or the input's label, to a type. First match wins.
TYPE_RULES = [
    ("diesel", r"gas engine", "gas_engine_generator"), ("diesel", r"", "diesel_generator"),
    ("gas_recip", r"", "gas_engine_generator"), ("gas_turbine", r"", "gas_turbine"),
    ("xfmr", r"substation", "substation_transformer"), ("xfmr", r"", "pad_transformer"), ("drycooler", r"roof chiller", "air_cooled_chiller"),
    ("drycooler", r"roof unit", "air_cooled_chiller"), ("drycooler", r"", "dry_cooler"),
    ("chiller", r"turbine", "gas_turbine"), ("chiller", r"cooling tower", "cooling_tower"), ("chiller", r"container|mining fan", "mining_container"),
    ("chiller", r"fan bank", "wall_fan_bank"), ("chiller", r"exhaust fan", "roof_exhaust_fan"), ("chiller", r"condenser", "condenser_group"),
    ("chiller", r"", "air_cooled_chiller"),
]
# Which line of the site's equipment table backs each kind.
EVIDENCE = {"chiller": r"chiller|fan|cooling|container|roof unit|turbine", "drycooler": r"chiller group|cooling unit", "diesel": r"generator",
            "xfmr": r"^transformer", "gas_turbine": r"turbine", "gas_recip": r"engine"}
# Part codes in the twins project's parts lists.
PARTS = {
    "air_cooled_chiller": "chiller fiz htchiller ltchiller", "dry_cooler": "drycooler", "cdu": "cdu coolskid", "crah": "crah fanwall", "pump": "pump hydromod",
    "pipe_loop": "chw_r chw_s ht_r ht_s lt_r lt_s man_r man_s tcs_r tcs_s hydroframe", "thermal_tank": "hydro tank", "water_treatment": "skid.liquid",
    "aisle_containment": "contain containment itpod smartrun", "diesel_generator": "gen mgen", "gas_turbine": "turbine", "exhaust_stack": "stack",
    "fuel_tank": "gentank", "ups": "ups fups mechups mups", "battery_storage": "battery", "pad_transformer": "xfmr mxfmr stepdown",
    "switchgear": "rmu mvgear ats", "low_voltage_gear": "swbd mswbd msb pdu rpp dist", "busway": "busway tapoff feed feeder duct",
    "rack_power": "busbar hbusbar pshelf hshelf", "cable_tray": "tray fibertray", "modular_data_center": "pmod ptmod mptmod svcmod auxmod",
    "compute_rack": "frame hframe", "network_rack": "netrack suprack mmr", "server_tray": "compute hcompute nvswitch hswitch oob cartridge blank vcm",
    "data_center_building": "wall", "noise_wall": "screen roofscreen",
    "building_part": "column crate dock door future genframe light partition skid slab upper zone_elec zone_hall zone_mech zone_office zone_supp",
}
PART_TYPE = {code: t for t, codes in PARTS.items() for code in codes.split()}
NESTED = {"fan"}            # already counted inside the chiller


def types():
    with open(TYPES, newline="", encoding="utf-8") as f:
        return {r["type"]: r for r in csv.DictReader(f)}


def read():
    if not OUT.exists():
        return []
    with open(OUT, newline="", encoding="utf-8-sig") as f:
        return [{k: r.get(k) or "" for k in FIELDS} for r in csv.DictReader(f)]


def grouped(points, reach):
    """Units joined into groups wherever the next one is within reach."""
    left, out = list(points), []
    while left:
        group = [left.pop()]
        for p in group:
            group += [q for q in left if math.dist(p, q) <= reach]
            left = [q for q in left if math.dist(p, q) > reach]
        out.append(group)
    return out


def groups(d):
    """The model's equipment in a few readable groups per kind, with stable ids: [(id, kind, points)]."""
    units, out = {}, []
    for rows in d["geometry"]["base"]["sources"].values():
        for kind in sorted({q[0] for q in rows}):
            found = [tuple(q[1:3]) for q in rows if q[0] == kind]
            units[kind] = max(units.get(kind, []), found, key=len)
    for kind in sorted(units):
        reach = 24                                 # meters; widened until the groups are few enough to read
        while len(found := grouped(units[kind], reach)) > MOST:
            reach *= 1.25
        for n, group in enumerate(sorted(found, key=lambda g: (-len(g), min(g))), 1):
            out.append((LETTER[kind] + str(n), kind, group))
    return out


def barriers(tid):
    """Walls and other barriers checked against photos, by id. See research/datasets/barriers.json."""
    found = json.loads((ROOT / "research/datasets/barriers.json").read_text(encoding="utf-8"))["sites"].get(tid, {})
    return {b["id"]: b for b in found.get("barriers", [])}


def blocks(d):
    """Buildings and walls in the model: [(id, is_wall, points, height)]."""
    out, counts = [], {"B": 0, "W": 0}
    for b in d["geometry"]["base"]["barriers"]:
        letter = "W" if "id" in b or len(b["pts"]) == 2 else "B"
        counts[letter] += 1
        out.append((b.get("id") or letter + str(counts[letter]), letter == "W", b["pts"], b["h"]))
    return out


def inputs(tid):
    """Named equipment rows and buildings from the site's input file, where it has one, turned to match the saved model."""
    p = ROOT / "research/sites" / (tid + ".json")
    if not p.exists():
        return [], []
    s, named = json.loads(p.read_text()), []
    a = math.radians(-s.get("rotation_deg", 0.0))
    turn = lambda q: (q[0] * math.cos(a) - q[1] * math.sin(a), q[0] * math.sin(a) + q[1] * math.cos(a))
    for key in ("cooling", "roof", "gens", "transformers"):
        for r in s.get(key, []):
            if not isinstance(r, dict) or "label" not in r:
                continue
            pts = r.get("points") or [[r["from"][i] + (r["to"][i] - r["from"][i]) * n / max(1, r["count"] - 1) for i in (0, 1)] for n in range(r["count"])]
            named += [(turn(q), r["label"]) for q in pts]
    return named, [(b["name"], [turn(q) for q in b["poly"]]) for b in s["buildings"]]


def center(points):
    xs, zs = [p[0] for p in points], [p[1] for p in points]
    return (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2, max(xs) - min(xs), max(zs) - min(zs)


def model_rows(tid, photo):
    d = noise_data.load(ROOT, tid)
    place = "%s, %s" % noise_pages.SITES[tid][:2] if tid in noise_pages.SITES else d["title"].split(":")[0] + " (reference design)"
    (named, buildings), checked = inputs(tid), barriers(tid)
    config = [c for c in d.get("config") or [] if c.get("element")]
    fence, rows = d["site"]["fence"], []

    def row(points, **more):
        x, z, w, h = center(points)
        r = {"site": tid, "place": place, "x_m": round(x), "z_m": round(z), "width_m": round(w), "depth_m": round(h), "origin": "model", "in_noise_model": "yes", **more}
        if photo:
            a = math.radians(photo["rot"])
            east, north = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
            r["lat"] = round(photo["lat"] + north / 110540, 5)
            r["lon"] = round(photo["lon"] + east / (111320 * math.cos(math.radians(photo["lat"]))), 5)
            r["photo_date"] = photo["photos"][-1]["date"]
        rows.append(r)

    for gid, kind, points in groups(d):
        spec, (x, z, _, _) = d["kinds"][kind], center(points)
        letter = {"C": "cooling", "D": "cooling", "G": "gens", "T": "turbines", "X": "xfmr", "E": "gens"}
        near = min(named, key=lambda q: min(math.dist(q[0], p) for p in points), default=None)
        label = near[1] if near and min(math.dist(near[0], p) for p in points) < 3 else ""
        kind_type = next(t for k, words, t in TYPE_RULES if k == kind and re.search(words, label + " " + spec["name"], re.I))
        modes = [m for m, v in d["geometry"]["base"]["sources"].items() if any(q[0] == kind for q in v)]
        always = d["modes"][0]["id"] in modes
        proof = next((c for c in config if re.search(EVIDENCE[kind], c["element"], re.I)), None)
        side = ("north" if z > fence[3] - (fence[3] - fence[1]) / 3 else "south" if z < fence[1] + (fence[3] - fence[1]) / 3 else "") + \
               ("east" if x > fence[2] - (fence[2] - fence[0]) / 3 else "west" if x < fence[0] + (fence[2] - fence[0]) / 3 else "")
        row(points, id=gid, type=kind_type, name="%s, %s" % (label or spec["name"].split(",")[0].split(" (")[0], side or "center"), count=len(points),
            count_is="sound sources in the model, which can each stand for several units", runs="normal operation" if always else "outage or test" if kind == "diesel" else "when on-site power runs",
            sound_power_dba=spec["std"], confidence=(proof or {}).get("basis") or spec.get("confidence", ""),
            evidence="Site total: %s %s. %s" % (proof["element"], proof.get("count") or "", proof.get("note") or "") if proof else "Published reference design" if tid not in noise_pages.SITES else "")
    for bid, wall, points, height in blocks(d):
        x, z, _, _ = center(points)
        inside = fence[0] - 20 <= x <= fence[2] + 20 and fence[1] - 20 <= z <= fence[3] + 20
        hit = min(buildings, key=lambda b: math.dist(center(b[1])[:2], (x, z)), default=None)
        name = hit[0] if hit and math.dist(center(hit[1])[:2], (x, z)) < 15 else ""
        known = checked.get(bid, {})
        kind = known.get("type", "noise_wall") if wall else "power_plant_building" if re.search("power plant|plant annex|condenser", name, re.I) else "support_building" if re.search("control|office", name, re.I) \
            else "data_center_building" if inside else "other_building"
        row(points, id=bid, type=kind, name=known.get("name") or name or ("Wall or screen" if wall else "Building on the site" if inside else "Nearby building"), count=1, count_is="actual",
            runs="", height_m=height, confidence="reported" if known.get("height_basis") == "reported" else "estimate",
            evidence=("Height %s. Line %s. %s" % (known["height_basis"], known["position_basis"], known["note"])).strip() if known else "Drawn in the noise model because it blocks or reflects sound")
    for bid, b in checked.items():
        if not b["in_model"]:
            row(b.get("pts") or [[(fence[0] + fence[2]) / 2, (fence[1] + fence[3]) / 2]], id=bid, type=b["type"], name=b["name"], count=1, count_is="actual", runs="",
                height_m=b["h"], confidence=b["status"], evidence=("Line %s. %s" % (b["position_basis"], b["note"])).strip(), origin="observed", in_noise_model="no")
    return rows


def design_rows(folder, places):
    """Every part in the reference designs, from the twins project's parts lists."""
    rows = []
    for tid in sorted(set(noise_data.twins(ROOT)) - set(noise_pages.SITES)):
        n = 0
        with open(Path(folder) / tid / "out/parts.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["layer"] in ("site", "detail") or r["instances"] == "0" or r["type"] in NESTED:
                    continue
                n += 1
                info = json.loads(r["info_json"] or "{}")
                rows.append({"site": tid, "place": places[tid], "id": "P%d" % n, "type": PART_TYPE.get(r["type"] + "." + r["layer"]) or PART_TYPE.get(r["type"], "unknown"),
                             "name": r["label"], "count": r["instances"], "count_is": "pieces drawn in the design model", "origin": "design", "in_noise_model": "no",
                             "confidence": info.get("confidence", ""), "evidence": info.get("spec", "")})
    return rows


def build(twins=None):
    photos = json.loads((ROOT / "research/datasets/site-imagery.json").read_text())["sites"]
    old = read()
    fresh = [r for tid in noise_data.twins(ROOT) for r in model_rows(tid, photos.get(tid))]
    fresh += design_rows(twins, {r["site"]: r["place"] for r in fresh}) if twins else [r for r in old if r["origin"] == "design"]
    fresh += [r for r in old if r["origin"] == "observed" and r["id"][0] != "W"]        # walls come from barriers.json
    before, out = {(r["site"], r["id"]): r for r in old}, []
    for r in fresh:
        r = {k: str(r.get(k, "") if r.get(k) is not None else "") for k in FIELDS}
        prior = before.pop((r["site"], r["id"]), None)
        if prior:
            r.update({k: prior[k] for k in REVIEW})
            moved = r["x_m"] and prior["x_m"] and math.dist([float(r[k]) for k in ("x_m", "z_m")], [float(prior[k]) for k in ("x_m", "z_m")]) > 30
            if prior["review_status"] not in ("", "open") and (moved or r["type"] != prior["type"]):
                r["review_status"] = "recheck"
        r["review_status"] = r["review_status"] or "open"
        out.append(r)
    for r in before.values():                      # a reviewed row the model no longer has is kept, never dropped silently
        if r["review_status"] not in ("", "open"):
            out.append({**r, "in_noise_model": "no", "review_status": "recheck"})
    order = {"model": 0, "observed": 1, "design": 2}
    return sorted(out, key=lambda r: (r["site"], order[r["origin"]], r["id"][0], int(re.sub(r"\D", "", r["id"]) or 0)))


def text(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def problems(rows):
    known, seen = types(), set()
    for r in rows:
        name = "%s %s" % (r["site"], r["id"])
        if (r["site"], r["id"]) in seen:
            yield name + ": id used twice"
        seen.add((r["site"], r["id"]))
        for k in ("type", "reviewed_type"):
            if r[k] and r[k] not in known:
                yield "%s: %s %r is not in component-types.csv" % (name, k, r[k])
        if r["review_status"] not in STATUS:
            yield "%s: review_status %r must be one of %s" % (name, r["review_status"], ", ".join(STATUS))
        if r["origin"] not in ("model", "observed", "design"):
            yield "%s: unknown origin %r" % (name, r["origin"])


def label(r):
    """The name shown on the site, using the reviewed type when there is one."""
    return types()[r["reviewed_type"] or r["type"]]["label"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("build", "changes", "check"))
    p.add_argument("--twins")
    a = p.parse_args()
    rows = build(a.twins) if a.command == "build" else read()
    bad = list(problems(rows))
    if a.command == "check" and text(build()) != text(rows):
        bad.append("out of date: run python3 tools/site_components.py build")
    if bad:
        sys.exit("\n".join(bad))
    if a.command == "build":
        OUT.write_text(text(rows), encoding="utf-8")
        print("wrote", len(rows), "rows for", len({r["site"] for r in rows}), "sites")
    if a.command == "check":
        print("ok:", len(rows), "rows,", sum(r["review_status"] in ("open", "recheck") for r in rows), "still to review")
    if a.command == "changes":
        for r in rows:
            kind, n = r["reviewed_type"] not in ("", r["type"]), r["reviewed_count"] not in ("", r["count"])
            if r["review_status"] in ("remove", "recheck") or kind or n or (r["origin"] == "observed" and r["review_status"] == "confirmed"):
                print(r["site"], r["id"], r["review_status"], "|", r["type"], "->", r["reviewed_type"] or r["type"], "|", r["count"], "->", r["reviewed_count"] or r["count"], "|", r["review_note"])
