#!/usr/bin/env python3
"""Screening noise study of a twin's site: who hears what, in which operating case, with which mitigation.

Reads equipment positions, the building footprint and the fence line from twins/<id>/out/scene.js, then
computes outdoor sound levels on a grid and at receivers 50 to 600 m beyond the fence.

Method (ISO 9613-2 in octave bands, simplified where noted):
  level = sound power - spreading (20 lg d + 11) - air absorption (10 C, 70% RH)
          + D_omega (eq. 11) - the larger of ground effect and barrier loss - foliage loss
  Barriers: path-difference formula for the path over the top, single edge for walls and double edge for
    buildings and berm crests, capped at 20 and 25 dB, plus the two paths around the ends. A path around
    an end that crosses another barrier is dropped. Where several barriers sit on one path the largest
    loss is used; losses are not added.
  Ground: ISO 9613-2 alternative method for soft ground, applied to every band.
  Foliage: ISO 9613-2 Annex A, straight-line path length through the belt.
  Courtyard: sources below the roofline of a courtyard get +3 dB for reflections between the facing walls.
  Layouts (one at a time, combined with the mitigations): as built; "far", plant mirrored to the side away from the
    nearest homes, across the building (reference designs) or the middle of the fenced campus (real sites); "inner",
    the ground-level plant in a central yard closed in by hall-height blocks; "courtyard", generation in a walled
    west yard (reference designs only). Real sites compute a moved layout alone and with every mitigation.
Not modelled: directivity, wind and temperature gradients beyond the standard's downwind assumption,
terrain, reflections off single facades, tonal or low-frequency penalties, ventilation openings in
courtyard walls. Source levels and spectra are in KINDS below with their confidence.

Run:  python3 tools/noise.py [twin-id] [--reuse]        (standard library only)
Writes data/noise-<twin-id>.js for viz/noise.html (tools read it through tools/noise_data.py).
"""
import json
import math
import os
import sys
from multiprocessing import Pool

import noise_data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
TWIN = _ARGS[0] if _ARGS else "gb300-nvl72-hall"
REUSE = "--reuse" in sys.argv          # keep results already in data/noise-<id>.js for cases and variants that exist there; only when the twin's inputs have not changed

BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000]
AW = [-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1]
CW = [-0.8, -0.2, 0.0, 0.0, 0.0, -0.2, -0.8, -3.0]
ALPHA = [0.1, 0.4, 1.0, 1.9, 3.7, 9.7, 32.8, 117.0]          # dB/km, ISO 9613-1 at 10 C and 70% RH
FOL_SHORT = [0, 0, 1, 1, 1, 1, 2, 3]                         # dB for 10 to 20 m of dense foliage
FOL_PER_M = [0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.09, 0.12]  # dB/m for 20 to 200 m
LAM = [340.0 / f for f in BANDS]
RX_H = 1.5                                                   # receiver height, m

# Relative octave-band shapes (unweighted dB), scaled so each source's A-weighted total matches its rating.
# Generic templates are estimates. The two filed model shapes are identified below.
SHAPES = {
    "engine": [8, 6, 2, 0, -2, -5, -10, -16],
    "exhaust": [12, 10, 4, 0, -4, -8, -14, -20],
    "fan": [4, 3, 1, 0, -1, -4, -8, -14],
    "turbine": [6, 4, 2, 0, -1, -2, -2, -6],
    "hum": [-4, 8, 4, 2, -6, -12, -18, -24],
    # Filed model-input shapes (unweighted Lw relative to 500 Hz), Coal City study Table 6.
    # Chiller is discharge ONLY; omitted inlet/casing spectra are a coverage gap, not zero.
    # These are not measurements of an operating campus; generator levels are derived from silencer data.
    "chiller_cc": [-3, 4, -1, 0, 1, -3, -7, -12],      # Munters 2 MW air-cooled chiller discharge
    "gen_cc": [11, 10, 0, 0, -1, -4, -2, -3],          # Caterpillar 3516E, walk-in enclosure and critical-grade silencer
}

# Sound power per unit, dB(A) re 1 pW. "std" and "quiet" are scenario inputs, including estimates.
# parts: (height above grade in m, spectrum shape, dB relative to the unit total).
KINDS = json.load(open(os.path.join(ROOT, "data", "noise_sources.json")))


def spectrum(shape, lwa):
    rel = SHAPES[shape]
    a = 10 * math.log10(sum(10 ** ((r + w) / 10) for r, w in zip(rel, AW)))
    return [lwa - a + r for r in rel]


# ---------------------------------------------------------------- site geometry from the twin
TWINS = os.environ.get("NOISE_TWINS") or os.path.join(ROOT, "twins")   # tools/site_model.py points this at its own inputs
SCENES = os.environ.get("NOISE_SCENES") or TWINS                       # the 3D scenes, when they sit in another folder
js = open(os.path.join(SCENES, TWIN, "out", "scene.js")).read()
T = json.loads(js[js.index("{"):js.rindex("}") + 1])
TIX = {t["key"]: i for i, t in enumerate(T["types"])}
CFG = json.load(open(os.path.join(TWINS, TWIN, "noise.json")))
for _k, _v in CFG.get("kind_overrides", {}).items():          # a site's own source level, e.g. roof exhaust fans instead of chillers
    KINDS[_k] = dict(KINDS[_k], **_v)
KEYS = CFG["keys"]
GR, GT = CFG["gas_recip"], CFG["gas_turbine"]


def boxes(role):
    """Parts for a role (gen, mgen, chiller, xfmr, wall, fence) through the twin's key map in noise.json."""
    ids = {TIX[k] for k in KEYS[role] if k in TIX}
    return [p for p in T["parts"] if p[0] in ids]


def bbox(parts):
    return (min(p[1] - p[4] / 2 for p in parts), min(p[3] - p[6] / 2 for p in parts),
            max(p[1] + p[4] / 2 for p in parts), max(p[3] + p[6] / 2 for p in parts))


BX0, BZ0, BX1, BZ1 = bbox(boxes("wall"))
BH = max(p[2] + p[5] / 2 for p in boxes("wall"))
FX0, FZ0, FX1, FZ1 = bbox(boxes("fence"))
rect = lambda x0, z0, x1, z1: [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
HALL = [tuple(p) for p in CFG["building_poly"]] if CFG.get("building_poly") else rect(BX0, BZ0, BX1, BZ1)

DIESEL_IT = [(p[1], p[3]) for p in boxes("gen")]
DIESEL_MECH = [(p[1], p[3]) for p in boxes("mgen")]
CHILLERS = [(p[1], p[3]) for p in boxes("chiller")]
DRYCOOLERS = [(p[1], p[3]) for p in boxes("drycooler")] if "drycooler" in KEYS else []
XFMRS = [(p[1], p[3]) for p in boxes("xfmr")]
YZ0, YZ1 = BZ0 + 4, BZ1 - 4                                  # west yard used for generation
GAS_X = (min(x for x, _ in DIESEL_IT) if DIESEL_IT else BX0) - 19   # a second strip west of the diesel sets
spread = lambda n, pad: [(GAS_X, YZ0 + pad + i * (YZ1 - YZ0 - 2 * pad) / max(1, n - 1)) for i in range(n)] if n > 1 else [(GAS_X, (YZ0 + YZ1) / 2)]
GAS_RECIP = spread(GR["units"], min(5, (YZ1 - YZ0) / 4))
GAS_TURB = spread(GT["units"], min(10, (YZ1 - YZ0) / 4))
if CFG.get("turbine_key"):                                   # a real site: turbines where they are, all running
    GAS_TURB = [(p[1], p[3]) for p in T["parts"] if p[0] == TIX.get(CFG["turbine_key"])]
PLACE = CFG.get("place", {})                                 # positions traced from a photo, used instead of the scene's
DIESEL_IT, CHILLERS, GAS_TURB = ([tuple(p) for p in PLACE.get(k, was)] for k, was in (("gen", DIESEL_IT), ("chiller", CHILLERS), ("turbine", GAS_TURB)))
HOFF = CFG.get("height_offset", {})                         # e.g. roof-mounted units: kind -> metres above grade
SCREENS = [dict(kind="wall", pts=[(p[1] - p[4] / 2, p[3] - p[6] / 2), (p[1] + p[4] / 2, p[3] - p[6] / 2), (p[1] + p[4] / 2, p[3] + p[6] / 2), (p[1] - p[4] / 2, p[3] + p[6] / 2)], h=p[5], e=max(p[4], p[6]) if min(p[4], p[6]) > 2 else 0.0)
           for p in T["parts"] if p[0] == TIX.get(CFG.get("screen_key", "-"), -1)]
SCREENS = [dict(kind="wall", pts=[b["pts"][0], b["pts"][2]] if min(abs(b["pts"][2][0] - b["pts"][0][0]), abs(b["pts"][2][1] - b["pts"][0][1])) < 2 else b["pts"], h=b["h"], e=0.0) for b in SCREENS]
# Walls and berms checked against photos. They replace the scene's thin walls. A bent wall stays one line, so sound cannot
# slip through its corners or the joints between pieces.
CHECKED = json.load(open(os.path.join(ROOT, "research", "datasets", "barriers.json")))["sites"].get(TWIN)
if CHECKED:
    SCREENS = [b for b in SCREENS if len(b["pts"]) > 2] + [
        dict(kind="wall", pts=[tuple(p) for p in b["pts"]], h=b["h"], e=0.0, id=b["id"], **({"open": True} if len(b["pts"]) > 2 else {}))
        for b in CHECKED["barriers"] if b["in_model"] and b.get("pts")]
HOMES = [(p[1], p[3], T["groups"][p[9]] if p[9] >= 0 else "Home") for p in T["parts"] if p[0] == TIX.get(CFG.get("homes_key", "-"), -1)]
MECH_IN_YARD = spread(len(DIESEL_MECH), min(11, (YZ1 - YZ0) / 4)) if DIESEL_MECH else []   # where the mechanical sets go in the courtyard layout
CX0 = GAS_X - 7                                              # west edge of the generation yard
MG = bbox(boxes("mgen")) if DIESEL_MECH else None

IS_SITE = bool(HOMES) or bool(CFG.get("real_site"))           # a real site (homes mapped or not); otherwise a reference design
WHATIF = "" if IS_SITE else "What-if: "
MODES = [
    dict(id="grid", label="Normal running on the grid", desc="Chillers at full fan speed and transformers. No generators."),
    dict(id="test", label="Monthly test of one diesel generator", desc="Normal running plus the IT generator nearest the west fence."),
    dict(id="outage", label="Utility outage on diesel", desc=CFG["diesel_desc"]),
    dict(id="gas_recip", label=WHATIF + "on-site gas engines as prime power", desc="%d of %d gas engine sets of %g MW running day and night, plus chillers. Diesel sets off. Not part of the design: an option some operators now use while waiting for the grid." % (GR["running"], GR["units"], GR["mw"])),
    dict(id="gas_turbine", label=WHATIF + "on-site gas turbines as prime power", desc="%d of %d gas turbine packages of about %g MW running day and night, plus chillers. Diesel sets off. Not part of the design: an option some operators now use while waiting for the grid." % (GT["running"], GT["units"], GT["mw"])),
]
for m_ in MODES:
    m_.update(CFG.get("mode_labels", {}).get(m_["id"], {}))
_has = dict(grid=True, test=bool(DIESEL_IT), outage=bool(DIESEL_IT or DIESEL_MECH), gas_recip=GR["running"] > 0, gas_turbine=GT["running"] > 0)
MODES = [m_ for m_ in MODES if (m_["id"] in CFG["modes"] if CFG.get("modes") else _has[m_["id"]])]   # only the cases that apply here

# Mitigations stack on top of the site as built (or the reference design as drawn). Any combination can be chosen;
# every combination is computed. "base" is the known configuration with nothing added.
MITIGATIONS = [
    dict(id="quiet", label="Quieter equipment", desc="Screening scenario using the quiet sound powers in the source table. The change depends on equipment selection. A quieter transformer is assumed."),
    dict(id="night", label="Night fan-speed setback on coolers", desc="Cooling fans slowed to about 83% speed at night: -4 dB on chillers and coolers, as filed for 115 roof fans at Chantilly Premier, Fairfax County (91 to 87 dB(A)). Needs enough cooling capacity at night temperatures."),
    dict(id="wall", label="6 m walls around equipment yards", desc="Closed 6 m walls 4 m out from each group of ground-level generators, coolers and transformers; a 3 m screen around roof-mounted units."),
    dict(id="berm", label="5 m earth berm on the fence line", desc="Earth berm along all four sides. Needs a strip about 22 m wide at 2:1 slopes."),
    dict(id="veg", label="30 m evergreen tree belt", desc="Dense evergreen planting 30 m deep outside the fence on all four sides."),
]
LAYOUTS = [
    dict(id="courtyard", label="Courtyard for the generators", desc="All generation moved into the west yard and closed in by blocks as tall as the hall, open to the sky. Sources below the roofline get +3 dB for reflections. Moving the generators can make some places louder, mainly far out on the west side; the note below the boxes says where."),
    dict(id="far", label="Plant on the far side", desc="Generators, coolers and transformers on the side of the building nearest the homes are moved to the opposite side, mirrored across the building, so the hall stands between them and the homes. The other side gets louder."),
    dict(id="inner", label="Halls outside, plant inside", desc="The halls form a ring around a central yard open to the sky; generators, transformers and ground-level coolers sit in the yard, so a hall is in the way on every side. Sources below the roofline get +3 dB for reflections. Coolers in an enclosed yard can re-breathe their own hot air; real designs need spacing or tall discharge stacks."),
]
_court_ok = bool(DIESEL_IT) and all(x < BX0 for x, _ in DIESEL_IT) and not IS_SITE
_avail = CFG.get("mitigations") or [v for v in CFG.get("variants", []) if v != "base"] or ["quiet", "wall", "berm", "veg"] + (["courtyard"] if _court_ok else [])
_avail = [x for x in _avail if x != "night"] + (["night"] if CHILLERS and not CFG.get("no_night") else [])
_lay = [x for x in CFG.get("layouts", ["courtyard", "far", "inner"]) if x != "courtyard" or "courtyard" in _avail]
_avail = [x for x in _avail if x != "courtyard"]
MITIGATIONS = [x for x in MITIGATIONS if x["id"] in _avail]
LAYOUTS = [x for x in LAYOUTS if x["id"] in _lay]
BASE_LABEL = CFG.get("base_label") or ("As built (known and estimated configuration)" if IS_SITE else "As designed (reference design)")
VARIANTS = []
# Reference designs: every layout with every combination of mitigations. Real sites run for hours per variant, so a
# moved layout there is computed alone and with every mitigation together ("layout_combos": "all" in noise.json for all).
_FULL = not IS_SITE or CFG.get("layout_combos") == "all"
for _lo in [None] + LAYOUTS:
    for _n in range(1 << len(MITIGATIONS)):
        if _lo and _lo["id"] != "courtyard" and not _FULL and _n not in (0, (1 << len(MITIGATIONS)) - 1):
            continue
        _on = [x for i, x in enumerate(MITIGATIONS) if _n >> i & 1] + ([_lo] if _lo else [])
        VARIANTS.append(dict(id="+".join(x["id"] for x in _on) or "base", label=" + ".join(x["label"] for x in _on) or BASE_LABEL,
                             desc=" ".join(x["desc"] for x in _on) or "Nothing added: the configuration in the table of what is known and assumed."))
flags = lambda variant: set(variant.split("+")) - {"base"}


# ---------------------------------------------------------------- layouts: where the plant goes
# Reference designs are one building, so the layouts work on it. On real sites the model's building is only the main
# hall (the others are screens), so the layouts work on the whole campus inside the fence.
RX0, RZ0, RX1, RZ1 = (FX0, FZ0, FX1, FZ1) if IS_SITE else (BX0, BZ0, BX1, BZ1)
BCX, BCZ = (RX0 + RX1) / 2, (RZ0 + RZ1) / 2


def _home_side():
    """Side of the building (campus, on real sites) facing the nearest home; reference designs: west, the generator side."""
    if not HOMES:
        return CFG.get("home_side", "W")
    hx, hz, _ = min(HOMES, key=lambda h: math.hypot(max(RX0 - h[0], 0, h[0] - RX1), max(RZ0 - h[1], 0, h[1] - RZ1)))
    gaps = dict(W=RX0 - hx, E=hx - RX1, S=RZ0 - hz, N=hz - RZ1)
    return CFG.get("home_side") or max(gaps, key=gaps.get)


HOME_SIDE = _home_side()


def _mirror(pts):
    """Points on the home side of the building's centre line, mirrored to the far side and kept inside the fence."""
    out = []
    for x, z in pts:
        if HOME_SIDE == "W" and x < BCX:
            x = min(2 * BCX - x, FX1 - 3)
        elif HOME_SIDE == "E" and x > BCX:
            x = max(2 * BCX - x, FX0 + 3)
        elif HOME_SIDE == "S" and z < BCZ:
            z = min(2 * BCZ - z, FZ1 - 3)
        elif HOME_SIDE == "N" and z > BCZ:
            z = max(2 * BCZ - z, FZ0 + 3)
        out.append((x, z))
    return out


GROUND_COOL = not HOFF.get("chiller", 0.0)                   # coolers at grade move with the plant; roof units stay on the roof
DRY_HEIGHT = HOFF.get("drycooler", HOFF.get("chiller", 0.0))
DRY_AT_GRADE = not DRY_HEIGHT
_NEED = (150 * (len(DIESEL_IT) + len(DIESEL_MECH)) + 100 * len(XFMRS) + 200 * (GR["units"] + GT["units"])
         + 60 * (len(CHILLERS) * GROUND_COOL + len(DRYCOOLERS) * DRY_AT_GRADE))   # yard area in m2: unit plus service clearance, rough
_W, _H = BX1 - BX0, BZ1 - BZ0
_dmax = max(10.0, min(_W, _H) / 2 - 20)
_d = _dmax
for _i in range(200):                                        # inset of the central yard so it holds the plant, within limits
    _t = 15 + (_dmax - 15) * (1 - _i / 199)
    if (_W - 2 * _t) * (_H - 2 * _t) >= _NEED:
        _d = _t
        break
INNER = (BX0 + _d, BZ0 + _d, BX1 - _d, BZ1 - _d)
RING = 30.0                                                  # real sites: depth of the ring of hall-height blocks around the yard
if IS_SITE:                                                  # a yard in the middle of the campus, sized for the plant, inside the fence
    _fw, _fh = FX1 - FX0, FZ1 - FZ0
    _yw = min(_fw - 2 * (RING + 10), max(40.0, math.sqrt(_NEED * _fw / _fh)))
    _yh = min(_fh - 2 * (RING + 10), max(40.0, _NEED / max(1.0, _yw)))
    _yw, _yh = max(20.0, _yw), max(20.0, _yh)
    INNER = (BCX - _yw / 2, BCZ - _yh / 2, BCX + _yw / 2, BCZ + _yh / 2)
INNER_AREA = max(0.0, (INNER[2] - INNER[0]) * (INNER[3] - INNER[1]))
INNER_FITS = INNER_AREA >= _NEED * 0.999


def _yard_slots(n):
    """n positions on an even grid inside the central yard, 5 m in from its walls."""
    if n <= 0:
        return []
    x0, z0, x1, z1 = INNER[0] + 5, INNER[1] + 5, INNER[2] - 5, INNER[3] - 5
    w, h = max(1.0, x1 - x0), max(1.0, z1 - z0)
    cols = max(1, round(math.sqrt(n * w / h)))
    rows = math.ceil(n / cols)
    return [(x0 + (i % cols + 0.5) * w / cols, z0 + (i // cols + 0.5) * h / rows) for i in range(n)]


def plant(variant):
    """Positions of every source group for a variant's layout."""
    f = flags(variant)
    P = dict(diesel=list(DIESEL_IT), mech=MECH_IN_YARD if "courtyard" in f else list(DIESEL_MECH), chiller=list(CHILLERS), dry=list(DRYCOOLERS),
             xfmr=list(XFMRS), recip=list(GAS_RECIP), turb=list(GAS_TURB))
    if "far" in f:
        P = {k: _mirror(v) if k != "dry" or DRY_AT_GRADE else v for k, v in P.items()}
    if "inner" in f:
        keys = ["diesel", "mech", "recip", "turb", "xfmr"]
        keys += [key for key, at_grade in (("chiller", GROUND_COOL), ("dry", DRY_AT_GRADE)) if at_grade]
        slots = iter(_yard_slots(sum(len(P[k]) for k in keys)))
        for k in keys:
            P[k] = [next(slots) for _ in P[k]]
    return P


def in_yard(variant):
    f = flags(variant)
    return "courtyard" in f or "inner" in f


if IS_SITE:
    for _x in LAYOUTS:
        if _x["id"] == "far":
            _x["desc"] = "Generators, coolers and transformers in the half of the campus nearest the homes (%s side) are moved to the other half, mirrored across the middle of the fenced site, so the distance and the other halls stand between them and the homes. The other side gets louder." % dict(W="west", E="east", N="north", S="south")[HOME_SIDE]
            if DRYCOOLERS and not DRY_AT_GRADE:
                _x["desc"] = _x["desc"].replace("coolers", "ground-level coolers") + " Roof units stay in place."
        if _x["id"] == "inner":
            _x["desc"] = "Generators, transformers and ground-level coolers gathered into one yard in the middle of the campus, closed in by a ring of buildings as tall as the halls (%d m deep), open to the sky. The halls already on the site stay where they are; this shows what enclosing the plant does, not a redrawn campus. Sources below the roofline get +3 dB for reflections; roof units stay on the roofs." % RING
if INNER_FITS is False:
    for _x in LAYOUTS:
        if _x["id"] == "inner":
            _x["desc"] += " The plant needs about %s m2 of yard and the ring leaves %s m2, so this site would need larger halls or fewer units; the result shows the noise benefit only." % (format(round(_NEED, -2), ",.0f"), format(round(INNER_AREA, -2), ",.0f"))
for _v in VARIANTS:                                          # descriptions again, now that the layouts' text is final
    if flags(_v["id"]) & {x["id"] for x in LAYOUTS}:
        _v["desc"] = " ".join(x["desc"] for x in MITIGATIONS + LAYOUTS if x["id"] in flags(_v["id"]))


def cluster(pts, gap=30.0):
    """Group nearby positions (single linkage within gap metres); returns bounding boxes."""
    groups = []
    for p in pts:
        hit = [g for g in groups if any(math.hypot(p[0] - q[0], p[1] - q[1]) <= gap for q in g)]
        merged = [p] + [q for g in hit for q in g]
        groups = [g for g in groups if g not in hit] + [merged]
    return [(min(x for x, _ in g), min(z for _, z in g), max(x for x, _ in g), max(z for _, z in g)) for g in groups]


def ring(x0, z0, x1, z1, h, off=4.0):
    c = rect(x0 - off, z0 - off, x1 + off, z1 + off)
    return [dict(kind="wall", pts=[c[i], c[(i + 1) % 4]], h=h, e=0.0) for i in range(4)]


WOODS = [rect(*r) for r in CFG.get("woods_rects", [])]       # woodland from OpenStreetMap, dense foliage in every layout


def layout(variant):
    f = flags(variant)
    P = plant(variant)
    if "inner" in f and IS_SITE:                             # the main hall stays; a ring of hall-height blocks closes in the yard
        x0, z0, x1, z1 = INNER
        o = RING
        barriers = [dict(kind="building", pts=HALL, h=BH, e=1.0)] + [dict(kind="building", pts=rect(*r), h=BH, e=1.0) for r in
                    ((x0 - o, z0 - o, x1 + o, z0), (x0 - o, z1, x1 + o, z1 + o), (x0 - o, z0, x0, z1), (x1, z0, x1 + o, z1))]
    elif "inner" in f:                                       # four blocks of halls around the central yard
        x0, z0, x1, z1 = INNER
        barriers = [dict(kind="building", pts=rect(*r), h=BH, e=1.0) for r in
                    ((BX0, BZ0, BX1, z0), (BX0, z1, BX1, BZ1), (BX0, z0, x0, z1), (x1, z0, BX1, z1))]
    else:
        barriers = [dict(kind="building", pts=HALL, h=BH, e=1.0)]
    barriers += [dict(b) for b in SCREENS]
    veg, court = list(WOODS), in_yard(variant)
    if "wall" in f:
        groups = [] if court else [(P["diesel"] + P["mech"], 0.0)]
        groups += [(P["chiller"], HOFF.get("chiller", 0.0)), (P["dry"], DRY_HEIGHT), (P["xfmr"], HOFF.get("xfmr", 0.0)),
                   (P["turb"] if (IS_SITE and CFG.get("turbine_key")) else [], 0.0)]
        for pts, hoff in groups:
            for bb in cluster(pts):
                barriers += ring(*bb, h=(hoff + 3.0) if hoff > 0 else 6.0, off=2.0 if hoff > 0 else 4.0)
    if "berm" in f:
        c = rect(FX0, FZ0, FX1, FZ1)
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            barriers.append(dict(kind="berm", pts=[c[a], c[b]], h=5.0, e=2.0))
    if "veg" in f:
        d = 30.0
        veg += [rect(FX0 - d, FZ0 - d, FX1 + d, FZ0), rect(FX0 - d, FZ1, FX1 + d, FZ1 + d),
                rect(FX0 - d, FZ0, FX0, FZ1), rect(FX1, FZ0, FX1 + d, FZ1)]
    if "courtyard" in f:
        barriers += [dict(kind="building", pts=rect(CX0 - 10, YZ0 - 10, CX0, YZ1 + 10), h=BH, e=1.0),
                     dict(kind="building", pts=rect(CX0, YZ0 - 10, BX0, YZ0), h=BH, e=1.0),
                     dict(kind="building", pts=rect(CX0, YZ1, BX0, YZ1 + 10), h=BH, e=1.0)]
    return barriers, veg, court


def sources(mode, variant):
    f = flags(variant)
    court = in_yard(variant)
    cool_in = "inner" in f and GROUND_COOL                   # coolers in the central yard also get the reflection gain
    dry_in = "inner" in f and DRY_AT_GRADE
    xf_in = "inner" in f
    P = plant(variant)
    grade = "quiet" if "quiet" in f else "std"
    units = [("chiller", p, cool_in) for p in P["chiller"]] + [("drycooler" if "drycooler" in KINDS else "chiller", p, dry_in) for p in P["dry"]] + [("xfmr", p, xf_in) for p in P["xfmr"]]
    if mode == "test" and DIESEL_IT:                         # the same set as built (nearest the west fence), wherever the layout puts it
        i = min(range(len(DIESEL_IT)), key=lambda j: DIESEL_IT[j][0])
        units += [("diesel", P["diesel"][i], court)]
    if mode == "outage":
        units += [("diesel", p, court) for p in P["diesel"]] + [("diesel", p, court) for p in P["mech"]]
    if mode == "gas_recip":
        units += [("gas_recip", p, court) for p in P["recip"][:GR["running"]]]
    if mode == "gas_turbine":
        units += [("gas_turbine", p, court) for p in P["turb"][:GT["running"]]]
    out = []
    night = -4.0 if "night" in f else 0.0
    for kind, (x, z), in_court in units:
        k = KINDS[kind]
        hk = HOFF.get(kind, HOFF.get("chiller", 0.0) if kind == "drycooler" else 0.0)
        for h, shape, rel in k["parts"]:
            lw = spectrum(shape, k[grade] + rel + (3.0 if in_court and h < BH else 0.0) + (night if kind in ("chiller", "drycooler") else 0.0))    # outlets above the roofline get no reflection gain
            out.append((kind, x, z, h + hk, lw))
    return out


# ---------------------------------------------------------------- propagation
def crossings(ax, az, bx, bz, pts, line=False):
    """Parameters t along a->b where the segment crosses the polygon's edges, the single wall segment, or a bent wall (line)."""
    ts = []
    n = len(pts)
    for i in range(n if n > 2 and not line else n - 1):
        (px, pz), (qx, qz) = pts[i], pts[(i + 1) % n]
        rx, rz, sx, sz = bx - ax, bz - az, qx - px, qz - pz
        den = rx * sz - rz * sx
        if abs(den) < 1e-9:
            continue
        t = ((px - ax) * sz - (pz - az) * sx) / den
        u = ((px - ax) * rz - (pz - az) * rx) / den
        lo, hi = (-1e-9 if line and i else 1e-6), (1 + 1e-9 if line and i < n - 2 else 1 - 1e-6)       # a bend blocks; a free end does not
        if 1e-6 < t < 1 - 1e-6 and lo < u < hi:
            ts.append(t)
    return ts


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def side_paths(S, R, pts, others, line=False):
    """Plan lengths of the two routes around a barrier's ends; None where the route is blocked or undefined."""
    hl = hull([S, R] + list(pts))
    if S not in hl or R not in hl:
        if not line or pts[0] == pts[-1]:                    # inside a closed yard: the only way out is over the top
            return []
        walls = [(pts, True)] + [(o[0]["pts"], o[0].get("open", False)) for o in others]
        return [math.dist(S, end) + math.dist(end, R) for end in (pts[0], pts[-1])      # in the bend of a wall: around its free ends
                if not any(crossings(*a, *b, w, bent) for a, b in ((S, end), (end, R)) for w, bent in walls)]
    i, j, n = hl.index(S), hl.index(R), len(hl)
    out = []
    for step in (1, -1):
        chain, k = [S], i
        while k != j:
            k = (k + step) % n
            chain.append(hl[k])
        if len(chain) < 3:
            continue
        legs = list(zip(chain, chain[1:]))
        if any(crossings(a[0], a[1], b[0], b[1], other["pts"], other.get("open", False))
               for a, b in legs for other, left, right, bottom, top in others
               if max(a[0], b[0]) >= left and min(a[0], b[0]) <= right
               and max(a[1], b[1]) >= bottom and min(a[1], b[1]) <= top):
            continue
        out.append(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in legs))
    return out


_GEO = {}        # plan geometry per (source xz, receiver xz, barrier): the parts of one unit and every case share it
_PREP = [None, []]   # the barrier list in use (held, so ids stay unique) and, per barrier, its plan box and the others


def _prepare(barriers):
    if _PREP[0] is not barriers:
        _PREP[0] = barriers
        boxes = [(b, min(p[0] for p in b["pts"]), max(p[0] for p in b["pts"]),
                  min(p[1] for p in b["pts"]), max(p[1] for p in b["pts"])) for b in barriers]
        _PREP[1] = [(*entry, [other for other in boxes if other[0] is not entry[0]]) for entry in boxes]
        _GEO.clear()
    return _PREP[1]


def _plan(sx, sz, rx, rz, b, others):
    """Crossing parameters and the plan lengths around the ends; the same for every source height."""
    key = (sx, sz, rx, rz, id(b))
    g = _GEO.get(key)
    if g is None:
        ts = crossings(sx, sz, rx, rz, b["pts"], b.get("open", False))
        g = (min(ts), max(ts), side_paths((sx, sz), (rx, rz), b["pts"], others, b.get("open", False))) if ts else False
        _GEO[key] = g
    return g


def barrier_loss(sx, sz, sh, rx, rz, dp, d3, b, others):
    g = _plan(sx, sz, rx, rz, b, others)
    if not g:
        return None
    t1, t2, plan_sides = g
    if b["e"] > 0 and len(b["pts"]) == 2:                    # berm crest
        t1, t2 = max(0.0, t1 - b["e"] / 2 / dp), min(1.0, t2 + b["e"] / 2 / dp)
    H = b["h"]
    e = (t2 - t1) * dp
    d1, d2 = math.hypot(t1 * dp, H - sh), math.hypot((1 - t2) * dp, H - RX_H)
    z = d1 + e + d2 - d3
    if H <= sh + (RX_H - sh) * t1 and H <= sh + (RX_H - sh) * t2:
        z = -z                                               # the edge is below the line of sight
    cap = 25.0 if e > 0.1 else 20.0
    sides = [math.hypot(L, sh - RX_H) - d3 for L in plan_sides]
    loss = []
    kmet = math.exp(-math.sqrt(d1 * d2 * d3 / (2 * z)) / 2000) if z > 0 else 1.0
    for i in range(8):
        lam = LAM[i]
        c3 = 1.0 if e <= 0.1 else (1 + (5 * lam / e) ** 2) / (1 / 3 + (5 * lam / e) ** 2)
        top = min(cap, 10 * math.log10(max(1.0, 3 + 20 / lam * c3 * z * kmet)))
        energy = 10 ** (-top / 10)
        for zs in sides:
            energy += 10 ** (-min(20.0, 10 * math.log10(max(1.0, 3 + 20 / lam * zs))) / 10)
        loss.append(max(0.0, -10 * math.log10(energy)))
    return loss


def clip_len(ax, az, bx, bz, r):
    """Length of segment a->b inside an axis-aligned rectangle (Liang-Barsky)."""
    x0, z0, x1, z1 = r[0][0], r[0][1], r[2][0], r[2][1]
    t0, t1, dx, dz = 0.0, 1.0, bx - ax, bz - az
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dz, az - z0), (dz, z1 - az)):
        if abs(p) < 1e-12:
            if q < 0:
                return 0.0
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    return max(0.0, t1 - t0) * math.hypot(dx, dz)


# Propagation methods offered on the page. "iso" is the default used everywhere; the others are computed for the
# as-modelled layout only.
METHODS = {
    "iso": dict(label="ISO 9613-2, simplified ground (eq. 10) with D_omega", ground="alt", G=None, adj=0.0),
    "lbnl": dict(label="LBNL wind-study settings: ISO 9613-2 general ground, G = 0.5, +2 dB, loudest hour", ground="gen", G=0.5, adj=2.0),
    "hard": dict(label="Worst case: ISO 9613-2 general ground, hard ground G = 0", ground="gen", G=0.0, adj=0.0),
}


def agr_general(hs, hr, dp, G):
    """ISO 9613-2 7.3.1 and Table 3: ground attenuation per octave band, same G for source, receiver and middle regions."""
    e50 = 1 - math.exp(-dp / 50)
    a = lambda h: 1.5 + 3.0 * math.exp(-0.12 * (h - 5) ** 2) * e50 + 5.7 * math.exp(-0.09 * h * h) * (1 - math.exp(-2.8e-6 * dp * dp))
    b = lambda h: 1.5 + 8.6 * math.exp(-0.09 * h * h) * e50
    c = lambda h: 1.5 + 14.0 * math.exp(-0.46 * h * h) * e50
    d = lambda h: 1.5 + 5.0 * math.exp(-0.9 * h * h) * e50
    def region(h):
        return [-1.5, -1.5 + G * a(h), -1.5 + G * b(h), -1.5 + G * c(h), -1.5 + G * d(h), -1.5 * (1 - G), -1.5 * (1 - G), -1.5 * (1 - G)]
    q = 0.0 if dp <= 30 * (hs + hr) else 1 - 30 * (hs + hr) / dp
    am = [-3 * q] + [-3 * q * (1 - G)] * 7
    s_, r_ = region(hs), region(hr)
    return [s_[i] + r_[i] + am[i] for i in range(8)]


def path_terms(rx, rz, src, barriers, veg, method="iso"):
    """Octave-band terms for one source part at one receiver (ISO 9613-2, as described in the module docstring)."""
    kind, sx, sz, sh, lw = src
    dp = max(1.0, math.hypot(rx - sx, rz - sz))
    d3 = math.hypot(dp, sh - RX_H)
    div = 20 * math.log10(d3) + 11
    ground = max(0.0, 4.8 - (sh + RX_H) / dp * (17 + 300 / dp))
    # ISO 9613-2 7.3.2: with the alternative ground method (eq. 10), D_omega (eq. 11) must be added
    dom = 10 * math.log10(1 + (dp ** 2 + (sh - RX_H) ** 2) / (dp ** 2 + (sh + RX_H) ** 2))
    screen = None
    for b, x0, x1, z0, z1, others in _prepare(barriers):
        if max(sx, rx) < x0 or min(sx, rx) > x1 or max(sz, rz) < z0 or min(sz, rz) > z1:
            continue
        loss = barrier_loss(sx, sz, sh, rx, rz, dp, d3, b, others)
        if loss:
            screen = loss if screen is None else [max(a, c) for a, c in zip(screen, loss)]
    df = min(200.0, sum(clip_len(sx, sz, rx, rz, r) for r in veg))
    atm = [ALPHA[i] * d3 / 1000 for i in range(8)]
    M = METHODS[method]
    if M["ground"] == "gen":                       # general method: per-band ground term (may be negative); no D_omega
        ag = agr_general(sh, RX_H, dp, M["G"])
        gb = [max(ag[i], screen[i]) if screen else ag[i] for i in range(8)]
        dom = 0.0
    else:
        gb = [max(ground, screen[i] if screen else 0.0) for i in range(8)]
    fol = [0.0 if df < 10 else FOL_SHORT[i] if df < 20 else FOL_PER_M[i] * df for i in range(8)]
    lp = [lw[i] + dom + M["adj"] - div - atm[i] - gb[i] - fol[i] for i in range(8)]
    screened = bool(screen) and any(screen[i] > ground for i in range(8))
    return dict(kind=kind, h=sh, d=d3, lw=lw, dom=dom, div=div, atm=atm, gb=gb, fol=fol, df=df, lp=lp, screened=screened)


def level(rx, rz, srcs, barriers, veg, method="iso"):
    """Returns (dBA, dBC, {kind: dBA}) at a receiver."""
    _GEO.clear()
    by_kind, a_sum, c_sum = {}, 0.0, 0.0
    for src in srcs:
        lp = path_terms(rx, rz, src, barriers, veg, method)["lp"]
        a_e = sum(10 ** ((lp[i] + AW[i]) / 10) for i in range(8))
        c_e = sum(10 ** ((lp[i] + CW[i]) / 10) for i in range(8))
        a_sum += a_e
        c_sum += c_e
        by_kind[src[0]] = by_kind.get(src[0], 0.0) + a_e
    db = lambda e: round(10 * math.log10(e), 1) if e > 0 else 0.0
    return db(a_sum), db(c_sum), {k: db(v) for k, v in by_kind.items()}


def dba(bands):
    return 10 * math.log10(sum(10 ** ((bands[i] + AW[i]) / 10) for i in range(8)))


def breakdown(rx, rz, srcs, barriers, veg):
    """Step-by-step A-weighted chain for the loudest single source part at a receiver, for the page's worked example."""
    _GEO.clear()
    terms = [path_terms(rx, rz, s, barriers, veg) for s in srcs]
    if not terms:
        return None
    top = max(terms, key=lambda t: dba(t["lp"]))
    lw = top["lw"]
    s0 = dba(lw)
    s1 = s0 - top["div"]
    s2 = dba([lw[i] - top["div"] - top["atm"][i] for i in range(8)])
    s3 = dba([lw[i] - top["div"] - top["atm"][i] - top["gb"][i] for i in range(8)])
    s4 = dba([lw[i] - top["div"] - top["atm"][i] - top["gb"][i] - top["fol"][i] for i in range(8)])
    s5 = s4 + top["dom"]
    total = 10 * math.log10(sum(10 ** (dba(t["lp"]) / 10) for t in terms))
    r = lambda v: round(v, 1)
    return dict(kind=top["kind"], h=r(top["h"]), d=round(top["d"]), lwa=r(s0), spread=r(s0 - s1), air=r(s1 - s2),
                ground_or_barrier=r(s2 - s3), screened=top["screened"], foliage=r(s3 - s4), foliage_m=round(top["df"]),
                reflection=r(top["dom"]), part=r(s5), parts=len(srcs), total=r(total))


XC, ZC = (FX0 + FX1) / 2, (FZ0 + FZ1) / 2
DIST = [50, 150, 300, 600]
RECEIVERS = ([dict(id="W%d" % d, side="West (generator side)", d=d, x=FX0 - d, z=ZC) for d in DIST]
             + [dict(id="E%d" % d, side="East (chiller side)", d=d, x=FX1 + d, z=ZC) for d in DIST]
             + [dict(id="N%d" % d, side="North", d=d, x=XC, z=FZ1 + d) for d in DIST]
             + [dict(id="S%d" % d, side="South", d=d, x=XC, z=FZ0 - d) for d in DIST])
PROFILE_D = list(range(0, 2001, 20))                         # metres beyond the fence, along each side's centre line
PROFILE_DIRS = {"W": (-1, 0, FX0, ZC), "E": (1, 0, FX1, ZC), "N": (0, 1, XC, FZ1), "S": (0, -1, XC, FZ0)}
CELL, PAD = CFG.get("cell", 12.0), CFG.get("pad", 336.0)
GX0, GZ0 = FX0 - PAD, FZ0 - PAD
NX, NZ = int((FX1 - FX0 + 2 * PAD) / CELL) + 1, int((FZ1 - FZ0 + 2 * PAD) / CELL) + 1


GCH = "".join(chr(c) for c in range(35, 127) if c != 92)        # grid levels packed one character per cell, GLO to GLO+90 dB(A)
GLO = 20


def run(job):
    mode, variant, method = job if len(job) == 3 else (job[0], job[1], "iso")
    barriers, veg, _ = layout(variant)
    srcs = sources(mode, variant)
    L = lambda x, z: level(x, z, srcs, barriers, veg, method)
    rec = []
    for r in RECEIVERS:
        a, c, kinds = L(r["x"], r["z"])
        top = max(kinds, key=kinds.get) if kinds else "none"
        rec.append(dict(id=r["id"], dba=a, dbc=c, top=top, by_kind=kinds))
    grid = "".join(GCH[max(0, min(len(GCH) - 1, round(L(GX0 + (i + 0.5) * CELL, GZ0 + (j + 0.5) * CELL)[0]) - GLO))] for j in range(NZ) for i in range(NX))
    steps = {r["id"]: breakdown(r["x"], r["z"], srcs, barriers, veg) for r in RECEIVERS} if method == "iso" else {}
    prof = {side: [round(L(x0 + dx * dd, z0 + dz * dd)[0], 1) for dd in PROFILE_D] for side, (dx, dz, x0, z0) in PROFILE_DIRS.items()}
    homes = [round(L(hx, hz)[0], 1) for hx, hz, _ in HOMES]
    home_kinds = [L(hx, hz)[2] for hx, hz, _ in HOMES[:3]]
    key = mode + "|" + variant + ("" if method == "iso" else "@" + method)
    return key, dict(receivers=rec, grid=grid, steps=steps, profiles=prof, homes=homes, home_kinds=home_kinds)


def _energies(rx, rz, srcs, barriers, veg, method):
    """A- and C-weighted energy of each source part at one point (the terms level() sums)."""
    _GEO.clear()
    out, terms, adj = [], {}, METHODS[method]["adj"]
    for src in srcs:
        # sources at one position differ only in sound power, so the path is worked out once and lp summed in path_terms()'s order
        t = terms.get(src[1:4]) or terms.setdefault(src[1:4], path_terms(rx, rz, src, barriers, veg, method))
        lw = src[4]
        lp = [lw[i] + t["dom"] + adj - t["div"] - t["atm"][i] - t["gb"][i] - t["fol"][i] for i in range(8)]
        out.append((sum(10 ** ((lp[i] + AW[i]) / 10) for i in range(8)), sum(10 ** ((lp[i] + CW[i]) / 10) for i in range(8))))
    return out


def _combine(E, idx, kinds):
    """level()'s sum for one case: the same parts in the same order, so the result is identical."""
    by_kind, a_sum, c_sum = {}, 0.0, 0.0
    for i in idx:
        a_e, c_e = E[i]
        a_sum += a_e
        c_sum += c_e
        by_kind[kinds[i]] = by_kind.get(kinds[i], 0.0) + a_e
    db = lambda e: round(10 * math.log10(e), 1) if e > 0 else 0.0
    return db(a_sum), db(c_sum), {k: db(v) for k, v in by_kind.items()}


def run_group(job):
    """All operating cases of variants that share a geometry, for a band of grid rows or for the listening points.
    The geometry is worked out once per source position and shared by every case; levels match run() exactly."""
    variants, method, modes, part = job
    barriers, veg, _ = layout(variants[0])
    modes = [(m, v) for v in variants for m in modes]
    per_mode = {(m, v): sources(m, v) for m, v in modes}
    U, at, idx = [], {}, {}
    for m, srcs in per_mode.items():
        idx[m] = []
        for s_ in srcs:
            k = (s_[0], s_[1], s_[2], s_[3], tuple(s_[4]))
            if k not in at:
                at[k] = len(U)
                U.append(s_)
            idx[m].append(at[k])
    kinds = [s_[0] for s_ in U]
    pt = lambda x, z: _energies(x, z, U, barriers, veg, method)
    out = {m: {} for m in modes}
    if part[0] == "rows":
        cells = {m: [] for m in modes}
        for j in range(part[1], part[2]):
            for i in range(NX):
                E = pt(GX0 + (i + 0.5) * CELL, GZ0 + (j + 0.5) * CELL)
                for m in modes:
                    cells[m].append(GCH[max(0, min(len(GCH) - 1, round(_combine(E, idx[m], kinds)[0]) - GLO))])
        for m in modes:
            out[m]["grid"] = "".join(cells[m])
        return variants, method, part, out
    rec_e = [pt(r["x"], r["z"]) for r in RECEIVERS]
    prof_e = {side: [pt(x0 + dx * dd, z0 + dz * dd) for dd in PROFILE_D] for side, (dx, dz, x0, z0) in PROFILE_DIRS.items()}
    home_e = [pt(hx, hz) for hx, hz, _ in HOMES]
    for m in modes:
        rec = []
        for r, E in zip(RECEIVERS, rec_e):
            a, c, kk = _combine(E, idx[m], kinds)
            rec.append(dict(id=r["id"], dba=a, dbc=c, top=max(kk, key=kk.get) if kk else "none", by_kind=kk))
        out[m] = dict(receivers=rec,
                      steps={r["id"]: breakdown(r["x"], r["z"], per_mode[m], barriers, veg) for r in RECEIVERS} if method == "iso" else {},
                      profiles={side: [round(_combine(E, idx[m], kinds)[0], 1) for E in es] for side, es in prof_e.items()},
                      homes=[round(_combine(E, idx[m], kinds)[0], 1) for E in home_e],
                      home_kinds=[_combine(E, idx[m], kinds)[2] for E in home_e[:3]])
    return variants, method, part, out


def run_all(jobs, workers=None):
    """jobs: (mode, variant[, method]) as run() takes them. Groups them by variant, splits the grid into row bands so
    every core stays busy, and returns {key: result} as run() would."""
    want = {}
    for j in jobs:
        mode, variant, method = j if len(j) == 3 else (j[0], j[1], "iso")
        want.setdefault((variant, method), []).append(mode)
    # quieter units and slower fans change only sound power, so those variants are computed together
    same = {}
    for (v, mt), ms in want.items():
        same.setdefault((frozenset(flags(v) - {"quiet", "night"}), mt, tuple(ms)), []).append(v)
    same = [(tuple(vs), mt, ms) for (_, mt, ms), vs in same.items()]
    n = workers or os.cpu_count() or 4
    # Smaller bands keep the worker pool busy when some scenarios have many more screened paths.
    bands = max(1, min(NZ, -(-24 * n // max(1, len(same)))))
    edges = [round(NZ * k / bands) for k in range(bands + 1)]
    tasks = [(vs, mt, ms, ("rows", edges[k], edges[k + 1])) for vs, mt, ms in same for k in range(bands) if edges[k + 1] > edges[k]]
    tasks += [(vs, mt, ms, ("points",)) for vs, mt, ms in same]
    parts = {}
    with Pool(n) as pool:
        for done_n, (vs, mt, part, out) in enumerate(pool.imap_unordered(run_group, tasks), 1):
            for v in vs:
                parts[(v, mt, part)] = {m: r for (m, v_), r in out.items() if v_ == v}
            if done_n % max(1, len(tasks) // 20) == 0 or done_n == len(tasks):
                print("  %d/%d pieces" % (done_n, len(tasks)), flush=True)
    results = {}
    for j in jobs:
        m, v, mt = j if len(j) == 3 else (j[0], j[1], "iso")
        if True:
            r = dict(parts[(v, mt, ("points",))][m])
            r["grid"] = "".join(parts[(v, mt, ("rows", edges[k], edges[k + 1]))][m]["grid"] for k in range(bands) if edges[k + 1] > edges[k])
            results[m + "|" + v + ("" if mt == "iso" else "@" + mt)] = dict(receivers=r["receivers"], grid=r["grid"], steps=r["steps"], profiles=r["profiles"], homes=r["homes"], home_kinds=r["home_kinds"])
    return results


if __name__ == "__main__":
    jobs = [(m["id"], v["id"]) for m in MODES for v in VARIANTS] + [(m["id"], "base", mt) for m in MODES for mt in METHODS if mt != "iso"]
    old = noise_data.load(ROOT, TWIN)["results"] if REUSE and noise_data.exists(ROOT, TWIN) else {}
    key_of = lambda j: j[0] + "|" + j[1] + ("@" + j[2] if len(j) == 3 else "")
    kept = {key_of(j): old[key_of(j)] for j in jobs if key_of(j) in old}
    jobs = [j for j in jobs if key_of(j) not in kept]
    print("%s: %d cases to compute, %d kept from the last run" % (TWIN, len(jobs), len(kept)), flush=True)
    results = run_all(jobs) if jobs else {}
    results = {**kept, **results}
    geometry = {}
    for v in VARIANTS:
        barriers, veg, court = layout(v["id"])
        geometry[v["id"]] = dict(barriers=barriers, veg=veg,
                                 sources={m["id"]: sorted({(k, round(x, 1), round(z, 1)) for k, x, z, _, _ in sources(m["id"], v["id"])}) for m in MODES})
    limits_path = os.path.join(ROOT, "data", "noise_limits.json")
    ref = json.load(open(limits_path)) if os.path.exists(limits_path) else {}
    out = dict(
        twin=TWIN, title=T["title"], is_site=IS_SITE, modes=MODES, variants=VARIANTS, mitigations=MITIGATIONS, layouts=LAYOUTS, home_side=HOME_SIDE, base_label=BASE_LABEL, kinds=KINDS, receivers=RECEIVERS,
        grid=dict(x0=GX0, z0=GZ0, nx=NX, nz=NZ, cell=CELL, chars=GCH, lo=GLO), site=dict(building=[BX0, BZ0, BX1, BZ1], fence=[FX0, FZ0, FX1, FZ1], height=BH),
        geometry=geometry, results=results, profile_d=PROFILE_D, methods={k: v["label"] for k, v in METHODS.items()}, homes=[dict(x=round(hx, 1), z=round(hz, 1), label=lb) for hx, hz, lb in HOMES], site_note=CFG.get("site_note", ""), rotation_deg=CFG.get("rotation_deg", 0.0),
        roads=CFG.get("roads", []), woods=CFG.get("woods", []), config=CFG.get("config", []), default_mode=CFG.get("default_mode"),
        default_limit=CFG.get("default_limit"), ordinance=CFG.get("ordinance"),
        limits=ref.get("limits", []), context=ref.get("cases", []),
        reference_levels=ref.get("reference_levels", []), places=ref.get("places", []), measurement_note=ref.get("measurement_note", ""),
        provenance=[
            dict(item="Propagation equations and tables", value="ISO 9613-2:1996: spreading, Table 2 air absorption at 10 C and 70% humidity, eq. 10 ground effect with eq. 11 D_omega, eq. 14 barrier loss, Annex A Table A.1 foliage",
                 source="Checked against the text of the standard on 2026-11-16 (a copy filed in South Dakota PUC docket EL19-003)", confidence="confirmed"),
            dict(item="Equipment positions, building and fence", confidence="estimate",
                 **(CFG.get("positions") or dict(value="From the twin's 3D model (scene.js)", source="The twin's design script; see each twin's confidence tags for which positions are published and which are estimated"))),
            dict(item="Source sound power per unit",
                 value="See the equipment table for standard and quiet scenarios.",
                 source="Catalogue averages, filed model inputs and engineering estimates. Equipment selection and site overrides affect the assumed sound power.",
                 confidence="estimate"),
            dict(item="Frequency spectra",
                 value="The generic chiller borrows the Munters discharge shape. The transformer uses an assumed broadband hum. Site overrides can use other templates.",
                 source="Coal City July Table 6 and October Table 7 supply model inputs for chiller discharge and silenced generators. The transformer spectrum is an engineering estimate.",
                 confidence="estimate"),
            dict(item="Tree belts and screening (cross-check)", value="FHWA noise barrier and vegetation guidance; USDA Forest Service attenuation per metre of dense planting", source="FHWA Noise Barrier Design Handbook; USDA Forest Service (confirmed pages read). The model itself uses the ISO 9613-2 Annex A values", confidence="confirmed"),
            dict(item="Day-night limits", value="55 dB(A) Ldn equals a steady 48.6 dB(A) for a source running around the clock", source="Raylan data center noise report filed with the Kentucky PSC, case 2026-00115 (confirmed)", confidence="confirmed"),
            dict(item="Listener", value="1.5 m above flat, soft ground", source="ISO 9613-2 convention for a person standing outdoors", confidence="confirmed"),
            dict(item="Weather", value="Light wind from source to listener (the standard's downwind case), 10 C, 70% humidity", source="ISO 9613-2; this is the louder-than-average case", confidence="confirmed"),
            dict(item="Courtyard reflections", value="+3 dB for sources below the roofline of an enclosed courtyard", source="Engineering judgement", confidence="estimate"),
            dict(item="Layouts", value="Plant on the far side: plant on the home side of the building's centre line mirrored to the other side (home side: %s). Halls outside: the building outline kept, the halls a ring around a central yard of %s m2 holding the ground-level plant on an even grid" % (HOME_SIDE, format(round(INNER_AREA, -2), ",.0f")),
                 source="What-if layouts for comparison, not proposals; real ones need access, fuel, cooling airflow and fire separation", confidence="estimate"),
            dict(item="Gas plant for the prime-power cases", value="%d of %d gas engines of %g MW, or %d of %d turbines of about %g MW, in a strip west of the generators" % (GR["running"], GR["units"], GR["mw"], GT["running"], GT["units"], GT["mw"]),
                 source="Sized to the twin's peak load; not part of any reference design", confidence="estimate"),
        ],
        method=[
            "ISO 9613-2 in octave bands from 63 Hz to 8 kHz: spreading, air absorption at 10 C and 70% humidity, soft ground, "
            "barrier loss over the top and around the ends, and Annex A foliage loss. The standard assumes a light wind towards the receiver.",
            "Checked against the text of ISO 9613-2:1996 (2026-11-16): Table 2 air absorption and Annex A Table A.1 foliage values match. The D_omega ground-reflection term of equation (11), which the alternative ground method requires, was missing before that check and is now included (about +3 dB at every receiver). Foliage path length is the straight line through the belt; the standard's 5 km curved path differs from it by under 1 m in height at these distances. The foliage values give less for a tree belt than the FHWA highway figure quoted below.",
            "Receivers are 1.5 m above flat ground. Buildings and berms are treated as double-edge barriers, walls as single-edge.",
            "Several barriers on one path are not added: the largest loss is used. Sources below the roofline of a courtyard get 3 dB for reflections.",
            "Not modelled: directivity, terrain, tonal and low-frequency penalties, openings in courtyard walls for air and access.",
            "Octave-band shapes are typical ones, not from datasheets, so the dB(C) figures and the barrier results at low frequency are rougher than the dB(A) totals.",
        ],
    )
    if CFG.get("imagery_review"):
        out["imagery_review"] = {**CFG["imagery_review"], "overlay": T["equipment_overlay"]}
    noise_data.write(ROOT, TWIN, out)
    stale = os.path.join(ROOT, "data", "noise-%s.json" % TWIN)      # the old duplicate copy, if a checkout still has one
    if os.path.exists(stale):
        os.remove(stale)
    print("wrote data/noise-%s.js: %d cases, grid %d x %d" % (TWIN, len(results), NX, NZ))
    ids = ["W150", "W300", "E150", "E300"]
    print("%-12s %-24s " % ("case", "variant") + " ".join("%6s" % i for i in ids) + "   loudest source at W150")
    for m in MODES:
        for v in VARIANTS[:1] + [x for x in VARIANTS if "+" not in x["id"] and x["id"] != "base"] + VARIANTS[-1:]:
            r = {x["id"]: x for x in results[m["id"] + "|" + v["id"]]["receivers"]}
            print("%-12s %-24s " % (m["id"], v["id"][:24]) + " ".join("%6.1f" % r[i]["dba"] for i in ids) + "   " + r["W150"]["top"])
