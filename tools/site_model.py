#!/usr/bin/env python3
"""Noise models for sites found through complaints: inputs in research/sites/, results in data/noise-<id>.js
and the settings used in twins/<id>/noise.json.

    python3 tools/site_model.py check <id> [...]    counts, distances and problems; runs nothing
    python3 tools/site_model.py run <id> [...]      checks, then runs tools/noise.py on the site
    python3 tools/site_model.py text <id> [...]     same, but keeps the saved levels: for changes to wording only

research/sites/<id>.json uses public records and aerial imagery. The inputs identify estimates and imagery acquisition gaps.
research/sites/<id>-map.json holds homes, roads, woodland and nearby buildings from OpenStreetMap.

Positions are metres east (x) and north (z) of the site's lat/lon. The model turns them by -rotation_deg so the main
building is square to the axes; the map file is already turned. Site fields:
  title, subtitle, lat, lon, rotation_deg, imagery, height_m, fence [[x, z] corners]
  buildings   [{name, poly [[x, z]], h}]           the first is the main building; others only block sound
  cooling     [{label, points [[x, z]] or from/to/count}]              units on the ground
  roof        same; roof_height_m is the roof elevation for these units
  gens, transformers   same as cooling
  screens     [{from, to, h}]                      walls and solid fences seen in the imagery
  not_homes   [[x, z]]                             mapped buildings the imagery shows are not homes
  imagery_review describes a dated reference image used to audit the placements; equipment rows can state position_basis
  kind_overrides, mode_labels, modes, mitigations, default_limit, ordinance, config, notes: as tools/noise.py reads them
"""
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from audit_site_imagery import equipment_points, site_overlay

ROOT = Path(__file__).resolve().parents[1]
SITES = ROOT / "research/sites"
TYPES = ["fence", "wall", "screen", "home", "gen", "chiller", "drycooler", "xfmr"]
BASIS = ("known", "reported", "estimated", "assumed")


def in_poly(q, P):
    c = False
    for (x1, z1), (x2, z2) in zip(P, P[1:] + P[:1]):
        if (z1 > q[1]) != (z2 > q[1]) and q[0] < (x2 - x1) * (q[1] - z1) / (z2 - z1) + x1:
            c = not c
    return c


def poly_dist(q, P):
    """Metres from a point to a polygon, 0 inside."""
    if in_poly(q, P):
        return 0.0
    best = math.inf
    for (ax, az), (bx, bz) in zip(P, P[1:] + P[:1]):
        dx, dz = bx - ax, bz - az
        t = max(0.0, min(1.0, ((q[0] - ax) * dx + (q[1] - az) * dz) / (dx * dx + dz * dz or 1)))
        best = min(best, math.hypot(q[0] - ax - t * dx, q[1] - az - t * dz))
    return best


def box(P):
    xs, zs = [p[0] for p in P], [p[1] for p in P]
    return min(xs), min(zs), max(xs), max(zs)


def cover(P, cell=30.0):
    """Cover a polygon with rectangles, `cell` metres deep."""
    x0, z0, x1, z1 = box(P)
    out, z = [], z0
    while z < z1:
        x, run = x0, None
        while x <= x1 + cell:
            if x <= x1 and in_poly((x + cell / 2, z + cell / 2), P):
                run = x if run is None else run
            elif run is not None:
                out.append([round(run, 1), round(z, 1), round(x, 1), round(z + cell, 1)])
                run = None
            x += cell
        z += cell
    return out


def points(rows):
    """[(x, z, label)] from rows given as points or as an evenly spaced line."""
    out = []
    for r in rows:
        out += [(x, z, "%s %d" % (r["label"], i + 1)) for i, (x, z) in enumerate(equipment_points(r))]
    return out


def model(S, M):
    """The scene and settings tools/noise.py reads, plus facts for the check."""
    a = math.radians(-S.get("rotation_deg", 0.0))
    turn = lambda p: (round(p[0] * math.cos(a) - p[1] * math.sin(a), 1), round(p[0] * math.sin(a) + p[1] * math.cos(a), 1))
    parts, groups = [], []

    def add(kind, x0, z0, x1, z1, y0, y1, label=None):
        if label:
            groups.append(label)
        parts.append([TYPES.index(kind), (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, 0, 0, len(groups) - 1 if label else -1])

    edge = [turn(p) for p in S["fence"]]
    fence = box(edge)
    add("fence", *fence, 0, 2)
    blds = [dict(b, poly=[turn(p) for p in b["poly"]]) for b in S["buildings"]]
    for i, b in enumerate(blds):
        add("screen" if i else "wall", *box(b["poly"]), 0, b.get("h", S["height_m"]), b["name"] if i else None)
    units = {k: [(*turn((x, z)), label) for x, z, label in points(S.get(field, []))]
             for k, field in (("chiller", "cooling"), ("drycooler", "roof"), ("gen", "gens"), ("xfmr", "transformers"))}
    for kind, P in units.items():
        for x, z, label in P:
            add(kind, x - 1.5, z - 1.5, x + 1.5, z + 1.5, 0, 3, label)
    every = [(x, z) for P in units.values() for x, z, _ in P]
    for w in S.get("screens", []):
        # a slanted wall becomes short axis-aligned pieces
        p, q = turn(w["from"]), turn(w["to"])
        n = 1 if min(abs(p[0] - q[0]), abs(p[1] - q[1])) < 3 else max(1, round(math.dist(p, q) / 12))
        for i in range(n):
            s, e = ([p[k] + (q[k] - p[k]) * (i + f) / n for k in (0, 1)] for f in (0, 1))
            if abs(e[0] - s[0]) >= abs(e[1] - s[1]):
                add("screen", min(s[0], e[0]), (s[1] + e[1]) / 2 - .3, max(s[0], e[0]), (s[1] + e[1]) / 2 + .3, 0, w["h"], "Wall")
            else:
                add("screen", (s[0] + e[0]) / 2 - .3, min(s[1], e[1]), (s[0] + e[0]) / 2 + .3, max(s[1], e[1]), 0, w["h"], "Wall")
    skip = [turn(p) for p in S.get("not_homes", [])]
    homes, dropped = [], 0
    reach = max(780, max(map(abs, fence)) + 600)
    for _, kind, x, z in M["homes"]:
        if not (fence[0] - 600 < x < fence[2] + 600 and fence[1] - 600 < z < fence[3] + 600):    # off the map
            continue
        if any(math.dist((x, z), p) < 8 for p in skip) or in_poly((x, z), edge):
            dropped += 1
            continue
        homes.append((round(min([poly_dist((x, z), b["poly"]) for b in blds] + [math.dist((x, z), u[:2]) for k in ("chiller", "gen") for u in units[k]])), kind, x, z))
    homes.sort()
    # nearby buildings block sound as boxes, so leave out slanted ones and any that would swallow a home or a unit
    kept = 0
    for b in M["structures"]:
        x0, z0, x1, z1 = B = box(b["poly"])
        inside = lambda p: x0 - 3 < p[0] < x1 + 3 and z0 - 3 < p[1] < z1 + 3
        if b["area"] < .7 * (x1 - x0) * (z1 - z0) or any(map(inside, every)) or any(inside(h[2:]) for h in homes):
            continue
        if any(x0 < c[2] and x1 > c[0] and z0 < c[3] and z1 > c[1] for c in [box(c["poly"]) for c in blds]):
            continue
        h = float(b["levels"]) * 4 if b.get("levels") else 8.0
        add("screen", *B, 0, h, "Nearby building")
        kept += 1
    for i, (d, kind, x, z) in enumerate(homes):
        add("home", x - 5, z - 5, x + 5, z + 5, 0, 7, "Home %d (%s, %d m from the data center)" % (i + 1, kind, d))
    streets = ("motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified")
    woods = [r for w in M["woods"] for r in cover(w["pts"]) if max(map(abs, r)) < reach]
    w, h = fence[2] - fence[0] + 1200, fence[3] - fence[1] + 1200
    labels = {
        "grid": {"label": "Normal operation: cooling units", "desc": "Cooling units and transformers running; generators off."},
        "outage": {"label": "Outage: all diesel generators", "desc": "All diesel sets running, plus cooling units."},
        "test": {"label": "Test of one diesel generator"},
    }
    for k, v in S.get("mode_labels", {}).items():
        labels.setdefault(k, {}).update(v)
    cfg = {
        "keys": {"gen": ["gen"], "mgen": [], "chiller": ["chiller"], "drycooler": ["drycooler"], "xfmr": ["xfmr"], "wall": ["wall"], "fence": ["fence"]},
        "screen_key": "screen", "homes_key": "home", "height_offset": {"drycooler": S.get("roof_height_m", 0.0)}, "real_site": True,
        "pad": 600.0, "cell": max(14.0, float(round(math.sqrt(w * h / 10000)))),
        "diesel_desc": "All %d diesel sets running, plus cooling units." % len(units["gen"]),
        "gas_recip": {"units": 0, "running": 0, "mw": 3.3}, "gas_turbine": {"units": 0, "running": 0, "mw": 6},
        "mode_labels": labels, "site_note": S["notes"], "rotation_deg": S.get("rotation_deg", 0.0), "kind_overrides": S.get("kind_overrides", {}),
        "woods_rects": woods, "roads": [{"kind": r["kind"], "pts": r["pts"]} for r in M["roads"] if r["kind"] in streets], "woods": [x["pts"] for x in M["woods"]],
        "positions": {"value": "Aerial interpretation and estimated equipment positions", "source": S["imagery"] + ". Inputs: research/sites/" + S["id"] + ".json"},
        "config": S["config"], "default_mode": S.get("default_mode", "grid"), "modes": S.get("modes"), "mitigations": S.get("mitigations"),
        "default_limit": S.get("default_limit"), "ordinance": S["ordinance"],
    }
    if S.get("no_night"):      # turbines have no cooling fans to slow at night
        cfg["no_night"] = True
    scene = {"title": S["title"], "types": [{"key": k} for k in TYPES], "groups": groups, "parts": parts}
    if S.get("imagery_review"):
        cfg["imagery_review"] = S["imagery_review"]
        scene["equipment_overlay"] = site_overlay(S)
    return scene, cfg, {"units": units, "blds": blds, "homes": homes, "dropped": dropped, "nearby": kept, "fence": fence, "edge": edge}


def problems(S, facts):
    out = []
    for kind, P in facts["units"].items():
        for x, z, label in P:
            if kind == "drycooler":
                if not any(in_poly((x, z), b["poly"]) for b in facts["blds"]):
                    out.append(label + " is on a roof but over no building footprint")
            elif any(x0 < x < x1 and z0 < z < z1 for x0, z0, x1, z1 in (box(b["poly"]) for b in facts["blds"])):
                out.append(label + " is inside a modeled building box")
            if not in_poly((x, z), facts["edge"]):
                out.append(label + " is outside the campus edge")
    if facts["homes"] and facts["homes"][0][0] < 10:
        out.append("nearest home is %d m from the site's buildings or equipment: check it is a home" % facts["homes"][0][0])
    for c in S["config"]:
        if c.get("basis") not in BASIS:
            out.append("no basis: " + c["element"])
        if c.get("basis") in ("known", "reported") and not c.get("url"):
            out.append("no source: " + c["element"])
    return out


def load(sid):
    return json.loads((SITES / (sid + ".json")).read_text()), json.loads((SITES / (sid + "-map.json")).read_text())


def ids():
    return sorted(p.stem for p in SITES.glob("*.json") if not p.stem.endswith("-map"))


def main(cmd, which):
    bad = False
    for sid in which or ids():
        S, M = load(sid)
        scene, cfg, facts = model(S, M)
        P = problems(S, facts)
        bad |= bool(P)
        print(sid, {k: len(v) for k, v in facts["units"].items()}, "homes %d (dropped %d), nearest %s m, nearby buildings %d" % (
            len(facts["homes"]), facts["dropped"], [h[0] for h in facts["homes"][:4]], facts["nearby"]), *("\n  PROBLEM " + p for p in P[:12]))
        if cmd != "check" and not P:
            with tempfile.TemporaryDirectory() as tmp:
                d = Path(tmp) / sid
                (d / "out").mkdir(parents=True)
                (d / "out/scene.js").write_text("window.TWIN = " + json.dumps(scene) + ";\n")
                (d / "noise.json").write_text(json.dumps(cfg))
                subprocess.run([sys.executable, str(ROOT / "tools/noise.py"), sid] + (["--reuse"] if cmd == "text" else []), env={**os.environ, "NOISE_TWINS": tmp}, check=True)
                kept = ROOT / "twins" / sid
                kept.mkdir(parents=True, exist_ok=True)
                (kept / "noise.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + "\n")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("check", "run", "text"):
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2:]))
