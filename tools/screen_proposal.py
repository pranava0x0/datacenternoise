#!/usr/bin/env python3
"""Self-serve & batch ISO 9613-2 data center proposal noise screener (standard library only).

Screens one or many proposed data center sites against a municipal ordinance ruleset
(day/night dB(A), optional C-weighted dB(C) cap, C-A low-frequency flag, tonal penalty,
and required setbacks), matching viz/iso9613.js and tools/noise.py.

Examples:
    python3 tools/screen_proposal.py --it-mw 150 --cooling drycooler --home-dist 250 --night-dba 45
    python3 tools/screen_proposal.py --batch proposals.csv --out results.csv
    python3 tools/screen_proposal.py --batch proposals.json --out results.json
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000]
AW = [-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1]
CW = [-0.8, -0.2, 0.0, 0.0, 0.0, -0.2, -0.8, -3.0]
ALPHA = [0.1, 0.4, 1.0, 1.9, 3.7, 9.7, 32.8, 117.0]
FOL_SHORT = [0, 0, 1, 1, 1, 1, 2, 3]
FOL_PER_M = [0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.09, 0.12]
LAM = [340.0 / f for f in BANDS]
RX_H = 1.5
FT_PER_M = 3.28084

SHAPES = {
    "engine": [8, 6, 2, 0, -2, -5, -10, -16],
    "exhaust": [12, 10, 4, 0, -4, -8, -14, -20],
    "fan": [4, 3, 1, 0, -1, -4, -8, -14],
    "turbine": [6, 4, 2, 0, -1, -2, -2, -6],
    "hum": [-4, 8, 4, 2, -6, -12, -18, -24],
    "chiller_cc": [-3, 4, -1, 0, 1, -3, -7, -12],
    "gen_cc": [11, 10, 0, 0, -1, -4, -2, -3],
}

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "data" / "noise_sources.json"

def _load_kinds():
    raw = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    kinds = {}
    for k, v in raw.items():
        kinds[k] = dict(
            name=v["name"],
            std=v["std"],
            quiet=v["quiet"],
            parts=[tuple(p) for p in v["parts"]],
            confidence=v.get("confidence", "estimate"),
        )
    # Water-cooled cooling tower cell (~2 MW): clearly tagged estimate not in noise_sources.json
    kinds["tower"] = dict(
        name="Water-cooled cooling tower cell (~2 MW)",
        std=94, quiet=88,
        parts=[(4.0, "fan", 0.0)],
        confidence="estimate",
    )
    return kinds

KINDS = _load_kinds()

METHODS = {
    "iso": dict(ground="alt", G=None, adj=0.0),
    "lbnl": dict(ground="gen", G=0.5, adj=2.0),
    "hard": dict(ground="gen", G=0.0, adj=0.0),
}


def spectrum(shape, lwa):
    rel = SHAPES.get(shape, SHAPES["chiller_cc"])
    a = 10.0 * math.log10(sum(10.0 ** ((r + w) / 10.0) for r, w in zip(rel, AW)))
    return [lwa - a + r for r in rel]


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def add_bbox(b):
    xs = [p[0] for p in b["pts"]]
    zs = [p[1] for p in b["pts"]]
    return dict(b, x0=min(xs), x1=max(xs), z0=min(zs), z1=max(zs))


def ring(x0, z0, x1, z1, h, off=4.0):
    c = rect(x0 - off, z0 - off, x1 + off, z1 + off)
    return [add_bbox(dict(kind="wall", pts=[c[i], c[(i + 1) % 4]], h=h, e=0.0)) for i in range(4)]


def crossings(ax, az, bx, bz, pts):
    ts = []
    n = len(pts)
    edges = n if n > 2 else 1
    rx, rz = bx - ax, bz - az
    for i in range(edges):
        (px, pz), (qx, qz) = pts[i], pts[(i + 1) % n]
        sx, sz = qx - px, qz - pz
        den = rx * sz - rz * sx
        if abs(den) < 1e-9:
            continue
        t = ((px - ax) * sz - (pz - az) * sx) / den
        u = ((px - ax) * rz - (pz - az) * rx) / den
        if 1e-6 < t < 1 - 1e-6 and 1e-6 < u < 1 - 1e-6:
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


def side_paths(S, R, pts, others):
    hl = hull([S, R] + list(pts))
    if S not in hl or R not in hl:
        return []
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
        if any(crossings(a[0], a[1], b[0], b[1], o["pts"]) for a, b in legs for o in others):
            continue
        out.append(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in legs))
    return out


def barrier_loss(sx, sz, sh, rx, rz, dp, d3, b, others):
    ts = crossings(sx, sz, rx, rz, b["pts"])
    if not ts:
        return None
    t1, t2 = min(ts), max(ts)
    if b["e"] > 0 and len(b["pts"]) == 2:
        t1 = max(0.0, t1 - b["e"] / 2 / dp)
        t2 = min(1.0, t2 + b["e"] / 2 / dp)
    H = b["h"]
    e = (t2 - t1) * dp
    d1, d2 = math.hypot(t1 * dp, H - sh), math.hypot((1 - t2) * dp, H - RX_H)
    z = d1 + e + d2 - d3
    if H <= sh + (RX_H - sh) * t1 and H <= sh + (RX_H - sh) * t2:
        z = -z
    cap = 25.0 if e > 0.1 else 20.0
    sides = [math.hypot(L, sh - RX_H) - d3 for L in side_paths((sx, sz), (rx, rz), b["pts"], others)]
    loss = []
    for i in range(8):
        lam = LAM[i]
        c3 = 1.0 if e <= 0.1 else (1 + (5 * lam / e) ** 2) / (1 / 3 + (5 * lam / e) ** 2)
        kmet = math.exp(-math.sqrt(d1 * d2 * d3 / (2 * z)) / 2000) if z > 0 else 1.0
        top = min(cap, 10 * math.log10(max(1.0, 3 + 20 / lam * c3 * z * kmet)))
        energy = 10 ** (-top / 10)
        for zs in sides:
            energy += 10 ** (-min(20.0, 10 * math.log10(max(1.0, 3 + 20 / lam * zs))) / 10)
        loss.append(max(0.0, -10 * math.log10(energy)))
    return loss


def clip_len(ax, az, bx, bz, r):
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


def agr_general(hs, hr, dp, G):
    e50 = 1 - math.exp(-dp / 50)
    a = lambda h: 1.5 + 3.0 * math.exp(-0.12 * (h - 5) ** 2) * e50 + 5.7 * math.exp(-0.09 * h * h) * (1 - math.exp(-2.8e-6 * dp * dp))
    b = lambda h: 1.5 + 8.6 * math.exp(-0.09 * h * h) * e50
    c = lambda h: 1.5 + 14.0 * math.exp(-0.46 * h * h) * e50
    d = lambda h: 1.5 + 5.0 * math.exp(-0.9 * h * h) * e50
    region = lambda h: [-1.5, -1.5 + G * a(h), -1.5 + G * b(h), -1.5 + G * c(h), -1.5 + G * d(h), -1.5 * (1 - G), -1.5 * (1 - G), -1.5 * (1 - G)]
    q = 0.0 if dp <= 30 * (hs + hr) else 1 - 30 * (hs + hr) / dp
    s_, r_ = region(hs), region(hr)
    return [s_[i] + r_[i] + (-3 * q if i == 0 else -3 * q * (1 - G)) for i in range(8)]


def path_terms(rx, rz, src, barriers, veg, method="iso"):
    kind, sx, sz, sh, lw = src
    dp = max(1.0, math.hypot(rx - sx, rz - sz))
    d3 = math.hypot(dp, sh - RX_H)
    div = 20 * math.log10(d3) + 11
    ground = max(0.0, 4.8 - (sh + RX_H) / dp * (17 + 300 / dp))
    dom = 10 * math.log10(1 + (dp ** 2 + (sh - RX_H) ** 2) / (dp ** 2 + (sh + RX_H) ** 2))
    screen = None
    for b in barriers:
        if max(sx, rx) < b["x0"] or min(sx, rx) > b["x1"] or max(sz, rz) < b["z0"] or min(sz, rz) > b["z1"]:
            continue
        loss = barrier_loss(sx, sz, sh, rx, rz, dp, d3, b, [o for o in barriers if o is not b])
        if loss:
            screen = loss if screen is None else [max(a, c) for a, c in zip(screen, loss)]
    df = min(200.0, sum(clip_len(sx, sz, rx, rz, r) for r in veg))
    M = METHODS.get(method, METHODS["iso"])
    atm = [ALPHA[i] * d3 / 1000 for i in range(8)]
    if M["ground"] == "gen":
        ag = agr_general(sh, RX_H, dp, M["G"])
        gb = [max(ag[i], screen[i]) if screen else ag[i] for i in range(8)]
        dom = 0.0
    else:
        gb = [max(ground, screen[i] if screen else 0.0) for i in range(8)]
    fol = [0.0 if df < 10 else FOL_SHORT[i] if df < 20 else FOL_PER_M[i] * df for i in range(8)]
    lp = [lw[i] + dom + M["adj"] - div - atm[i] - gb[i] - fol[i] for i in range(8)]
    return lp


def level_at(rx, rz, srcs, barriers, veg, method="iso"):
    a_sum, c_sum = 0.0, 0.0
    by_kind = {}
    for src in srcs:
        lp = path_terms(rx, rz, src, barriers, veg, method)
        a_e = sum(10 ** ((lp[i] + AW[i]) / 10) for i in range(8))
        c_e = sum(10 ** ((lp[i] + CW[i]) / 10) for i in range(8))
        a_sum += a_e
        c_sum += c_e
        by_kind[src[0]] = by_kind.get(src[0], 0.0) + a_e
    db = lambda e: round(10 * math.log10(e), 1) if e > 0 else 0.0
    dba, dbc = db(a_sum), db(c_sum)
    top = max(by_kind, key=by_kind.get) if by_kind else None
    return dict(dba=dba, dbc=dbc, ca_gap=round(dbc - dba, 1), top=top,
                by_kind={k: db(v) for k, v in by_kind.items()})


def _place_line(n, x_base, z0, z1, dir_sign, col_step=12, x_clamp=None):
    if n <= 0:
        return []
    pts_count = min(n, 16)
    gain_db = 10.0 * math.log10(n / pts_count)
    n_cols = 2 if pts_count > 8 else 1
    per_col = math.ceil(pts_count / n_cols)
    pts = []
    for i in range(pts_count):
        col = i // per_col
        row = i % per_col
        frac = row / (per_col - 1) if per_col > 1 else 0.5
        x = x_base + (-col * col_step if dir_sign < 0 else col * col_step)
        if x_clamp is not None:
            x = max(x_clamp[0], min(x_clamp[1], x))
        z = z0 + frac * (z1 - z0)
        pts.append((x, z, gain_db))
    return pts


def build_proposal_site(cfg):
    it_mw = max(1.0, float(cfg.get("it_mw", 50)))
    footprint_m2 = max(500.0, float(cfg.get("footprint_m2") or round(it_mw * 333)))
    buildings = max(1, min(12, int(cfg.get("buildings") or (1 if it_mw <= 25 else 2 if it_mw <= 80 else 3 if it_mw <= 200 else 6))))
    height_m = max(6.0, min(35.0, float(cfg.get("height_m", 13))))
    fence_margin_m = max(10.0, min(200.0, float(cfg.get("fence_margin_m", 35))))
    cooling = cfg.get("cooling", "chiller")
    mode = cfg.get("mode", "grid")
    layout = cfg.get("layout", "standard")
    mit = dict(quiet=False, night=False, wall=False, berm=False, veg=False, courtyard=False, wall_height_m=6.0, berm_height_m=5.0)
    mit.update(cfg.get("mitigations") or {})

    cols = math.ceil(math.sqrt(buildings))
    rows = math.ceil(buildings / cols)
    area_each = footprint_m2 / buildings
    bw = math.sqrt(area_each * 1.6)
    bd = area_each / bw
    gap = 22.0
    total_w = cols * bw + (cols - 1) * gap
    total_d = rows * bd + (rows - 1) * gap

    bldgs = []
    if layout == "inner":
        yard_w = max(76.0, total_w * 0.65)
        yard_d = max(56.0, total_d * 0.60)
        p_sum = yard_w + yard_d
        shell_t = (-p_sum + math.sqrt(p_sum * p_sum + 4.0 * footprint_m2)) / 4.0
        bldgs = [
            (-yard_w / 2 - shell_t, -yard_d / 2 - shell_t, -yard_w / 2, yard_d / 2 + shell_t),
            (yard_w / 2, -yard_d / 2 - shell_t, yard_w / 2 + shell_t, yard_d / 2 + shell_t),
            (-yard_w / 2, yard_d / 2, yard_w / 2, yard_d / 2 + shell_t),
            (-yard_w / 2, -yard_d / 2 - shell_t, yard_w / 2, -yard_d / 2),
        ]
    else:
        for i in range(buildings):
            r, c = i // cols, i % cols
            x0 = -total_w / 2 + c * (bw + gap)
            z0 = -total_d / 2 + r * (bd + gap)
            bldgs.append((x0, z0, x0 + bw, z0 + bd))
    bx0, bz0 = min(b[0] for b in bldgs), min(b[1] for b in bldgs)
    bx1, bz1 = max(b[2] for b in bldgs), max(b[3] for b in bldgs)

    cool_load = it_mw * 1.15
    n_chiller = n_dry = n_tower = 0
    if cooling == "chiller":
        n_chiller = max(2, math.ceil(cool_load / 1.1))
    elif cooling == "drycooler":
        n_dry = max(2, math.ceil(cool_load / 1.0))
    elif cooling == "hybrid":
        n_chiller = max(1, math.ceil(cool_load * 0.5 / 1.1))
        n_dry = max(1, math.ceil(cool_load * 0.5 / 1.0))
    elif cooling == "tower":
        n_tower = max(2, math.ceil(cool_load / 2.0))
    if cfg.get("chiller_count") not in (None, ""):
        n_chiller = max(0, int(cfg["chiller_count"]))
    if cfg.get("drycooler_count") not in (None, ""):
        n_dry = max(0, int(cfg["drycooler_count"]))
    if cfg.get("tower_count") not in (None, ""):
        n_tower = max(0, int(cfg["tower_count"]))

    n_xfmr = int(cfg["xfmr_count"]) if cfg.get("xfmr_count") not in (None, "") else max(2, math.ceil(it_mw / 2.5))
    n_diesel = int(cfg["gen_count"]) if cfg.get("gen_count") not in (None, "") else max(2, math.ceil(it_mw / 2.5) + 1)
    n_gas_recip = max(1, math.ceil(it_mw / 3.3))
    n_gas_turb = max(1, math.ceil(it_mw / 6.0))

    inner_half_w = max(76.0, total_w * 0.65) / 2
    inner_half_d = max(56.0, total_d * 0.60) / 2
    col_step = 6 if layout == "inner" else 12
    x_clamp = (-inner_half_w + 4, inner_half_w - 4) if layout == "inner" else None

    cool_pts = []
    east_x = (bx0 - 16) if layout == "far" else (6 if layout == "inner" else bx1 + 12)
    cool_dir = -1 if layout == "far" else 1
    west_x = (bx0 - 32) if layout == "far" else (-8 if layout == "inner" else bx0 - 16)
    pz0 = (-inner_half_d + 6) if layout == "inner" else (bz0 + 4)
    pz1 = (inner_half_d - 6) if layout == "inner" else (bz1 - 4)
    if n_chiller > 0:
        cool_pts += [("chiller", x, z, g) for x, z, g in _place_line(n_chiller, east_x, pz0, pz1, cool_dir, col_step, x_clamp)]
    if n_dry > 0:
        cool_pts += [("drycooler", x, z, g) for x, z, g in _place_line(n_dry, east_x + ((12 if layout == "inner" else 14) * cool_dir if n_chiller > 0 else 0), pz0, pz1, cool_dir, col_step, x_clamp)]
    if n_tower > 0:
        cool_pts += [("tower", x, z, g) for x, z, g in _place_line(n_tower, east_x, pz0, pz1, cool_dir, col_step, x_clamp)]
    xfmr_pts = [("xfmr", x, z, g) for x, z, g in _place_line(n_xfmr, 0 if layout == "inner" else bx0 - 6, pz0, pz1, -1, col_step, x_clamp)]

    gen_pts = []
    if mode == "test" and n_diesel > 0:
        gen_pts.append(("diesel", west_x, (pz0 + pz1) / 2, 0.0))
    elif mode == "outage" and n_diesel > 0:
        gen_pts += [("diesel", x, z, g) for x, z, g in _place_line(n_diesel, west_x, pz0, pz1, -1, col_step, x_clamp)]
    elif mode == "gas_recip":
        gen_pts += [("gas_recip", x, z, g) for x, z, g in _place_line(n_gas_recip, west_x - (4 if layout == "inner" else 8), pz0, pz1, -1, col_step, x_clamp)]
    elif mode == "gas_turbine":
        gen_pts += [("gas_turbine", x, z, g) for x, z, g in _place_line(n_gas_turb, west_x - (4 if layout == "inner" else 8), pz0, pz1, -1, col_step, x_clamp)]

    all_equip = cool_pts + xfmr_pts + gen_pts
    ex0 = min([bx0] + [p[1] for p in all_equip]) - 8
    ex1 = max([bx1] + [p[1] for p in all_equip]) + 8
    ez0 = min([bz0] + [p[2] for p in all_equip]) - 8
    ez1 = max([bz1] + [p[2] for p in all_equip]) + 8
    fence = (ex0 - fence_margin_m, ez0 - fence_margin_m, ex1 + fence_margin_m, ez1 + fence_margin_m)

    barriers = [add_bbox(dict(kind="building", pts=rect(*b), h=height_m, e=1.0)) for b in bldgs]
    veg = []
    wall_h = max(2.0, float(mit.get("wall_height_m", 6.0)))
    berm_h = max(2.0, float(mit.get("berm_height_m", 5.0)))

    if mit.get("wall"):
        if cool_pts:
            barriers += ring(min(p[1] for p in cool_pts), min(p[2] for p in cool_pts),
                             max(p[1] for p in cool_pts), max(p[2] for p in cool_pts), wall_h, 4.0)
        if not mit.get("courtyard") and gen_pts:
            barriers += ring(min(p[1] for p in gen_pts), min(p[2] for p in gen_pts),
                             max(p[1] for p in gen_pts), max(p[2] for p in gen_pts), wall_h, 4.0)
    if mit.get("courtyard") and gen_pts:
        gx0 = min(p[1] for p in gen_pts) - 6
        gz0, gz1 = bz0 - 4, bz1 + 4
        barriers += [
            add_bbox(dict(kind="building", pts=rect(gx0 - 8, gz0 - 8, gx0, gz1 + 8), h=height_m, e=1.0)),
            add_bbox(dict(kind="building", pts=rect(gx0, gz0 - 8, bx0, gz0), h=height_m, e=1.0)),
            add_bbox(dict(kind="building", pts=rect(gx0, gz1, bx0, gz1 + 8), h=height_m, e=1.0)),
        ]
    if mit.get("berm"):
        c = rect(*fence)
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            barriers.append(add_bbox(dict(kind="berm", pts=[c[a], c[b]], h=berm_h, e=2.0)))
    if mit.get("veg"):
        d = 30.0
        veg += [
            rect(fence[0] - d, fence[1] - d, fence[2] + d, fence[1]),
            rect(fence[0] - d, fence[3], fence[2] + d, fence[3] + d),
            rect(fence[0] - d, fence[1], fence[0], fence[3]),
            rect(fence[2], fence[1], fence[2] + d, fence[3]),
        ]

    grade = "quiet" if mit.get("quiet") else "std"
    night_adj = -4.0 if mit.get("night") else 0.0
    lw_override = cfg.get("lw_override") or {}
    srcs = []
    for kind, x, z, cluster_gain in all_equip:
        k = KINDS[kind]
        in_court = (layout == "inner") or (bool(mit.get("courtyard")) and kind in ("diesel", "gas_recip", "gas_turbine"))
        base_lw = float(lw_override[kind]) if lw_override.get(kind) not in (None, "") else k[grade]
        for h, shape, rel in k["parts"]:
            refl = 3.0 if in_court and h < height_m else 0.0
            cool_adj = night_adj if kind in ("chiller", "drycooler", "tower") else 0.0
            lw = spectrum(shape, base_lw + rel + cluster_gain + refl + cool_adj)
            srcs.append((kind, x, z, h, lw))

    installed_gen = gen_pts if mode in ("gas_recip", "gas_turbine") else [
        ("diesel", x, z, g) for x, z, g in _place_line(n_diesel, west_x, pz0, pz1, -1, col_step, x_clamp)
    ]
    return dict(fence=fence, barriers=barriers, veg=veg, srcs=srcs,
                installed_equip=cool_pts + installed_gen,
                counts=dict(chiller=n_chiller, drycooler=n_dry, tower=n_tower, xfmr=n_xfmr,
                            diesel=n_diesel, gas_recip=n_gas_recip, gas_turbine=n_gas_turb))


def evaluate_ordinance(receiver_levels, ordinance=None):
    """Compare supplied receiver data with custom rules; no receivers means indeterminate.

    Generator exemptions apply only to the generator contribution. This does not evaluate
    a real ordinance's adoption, test schedule, notice, baseline study or audit requirements.
    """
    rule = dict(day_dba=60.0, night_dba=50.0, max_dbc=None, max_ca_gap=15.0,
                tonal_penalty=0.0, setback_m=None, mode="grid", gen_test_rule="daytime_only")
    rule.update(ordinance or {})
    finite = lambda v: type(v) in (int, float) and math.isfinite(v)
    for key in ("day_dba", "night_dba", "max_ca_gap", "tonal_penalty"):
        if not finite(rule[key]):
            raise ValueError("Ordinance field must be finite: " + key)
    for key in ("max_dbc", "setback_m"):
        if rule[key] is not None and not finite(rule[key]):
            raise ValueError("Ordinance field must be finite or null: " + key)
    exempt = ((rule["mode"] == "outage" and rule["gen_test_rule"] in ("exempt", "daytime_only"))
              or (rule["mode"] == "test" and rule["gen_test_rule"] == "exempt"))
    daytime = rule["mode"] == "test" and rule["gen_test_rule"] in ("daytime_only", "capped")
    check_setback = rule["setback_m"] is not None and rule.get("measurement_point") != "fence"
    pen = rule["tonal_penalty"]
    rounded = lambda v: math.floor((v + pen) * 10 + 0.5) / 10 if finite(v) else None
    rows = []
    for receiver in receiver_levels or []:
        row = dict(receiver)
        dba = receiver.get("non_exempt_dba" if exempt else "dba")
        dbc = receiver.get("non_exempt_dbc" if exempt else "dbc")
        eff = rounded(dba)
        distance = receiver.get("equip_dist_m")
        if distance is None:
            distance = receiver.get("dist_m")
        incomplete = (eff is None or (not daytime and rule["max_dbc"] is not None and not finite(dbc))
                      or (check_setback and not finite(distance)))
        row.update(eff_dba=rounded(receiver.get("dba")),
                   fail_day=eff is not None and eff > rule["day_dba"],
                   fail_night=not daytime and eff is not None and eff > rule["night_dba"],
                   fail_dbc=not daytime and rule["max_dbc"] is not None and finite(dbc) and dbc > rule["max_dbc"],
                   fail_setback=check_setback and finite(distance) and distance < rule["setback_m"],
                   lf_flag=finite(receiver.get("ca_gap")) and receiver["ca_gap"] >= rule["max_ca_gap"],
                   incomplete=incomplete)
        rows.append(row)
    counts = dict(total=len(rows), **{name: sum(r[field] for r in rows) for name, field in (
        ("over_day", "fail_day"), ("over_night", "fail_night"), ("over_dbc", "fail_dbc"),
        ("over_setback", "fail_setback"), ("lf_flagged", "lf_flag"), ("incomplete", "incomplete"))})
    failed = any(counts[k] for k in ("over_day", "over_night", "over_dbc", "over_setback"))
    verdict = False if failed else True if rows and not counts["incomplete"] else None
    return dict(pass_ordinance=verdict, evaluation_status="insufficient_data" if verdict is None else "fail" if failed else "pass",
                gen_exempt=exempt, daytime_only_run=daytime, counts=counts, receivers=rows)


def screen_proposal(cfg, ordinance=None, method="iso"):
    site = build_proposal_site(cfg)
    f = site["fence"]
    cx, cz = (f[0] + f[2]) / 2, (f[1] + f[3]) / 2
    ord_cfg = dict(day_dba=60.0, night_dba=50.0, max_dbc=None, max_ca_gap=15.0, tonal_penalty=0.0)
    ord_cfg.update(ordinance or {})
    ord_cfg["mode"] = cfg.get("mode", "grid")

    ds = list(range(0, 1501, 25))
    prof_a = {sd: [] for sd in ("W", "E", "N", "S")}
    prof_c = {sd: [] for sd in ("W", "E", "N", "S")}
    for d in ds:
        pts = dict(W=(f[0] - d, cz), E=(f[2] + d, cz), N=(cx, f[3] + d), S=(cx, f[1] - d))
        for sd, (rx, rz) in pts.items():
            lv = level_at(rx, rz, site["srcs"], site["barriers"], site["veg"], method)
            prof_a[sd].append(lv["dba"])
            prof_c[sd].append(lv["dbc"])

    def sb(prof, lim):
        k = len(prof)
        while k > 0 and prof[k - 1] <= lim:
            k -= 1
        return None if k == len(prof) else ds[k]

    pen = float(ord_cfg["tonal_penalty"])
    sb_night = {sd: sb(prof_a[sd], ord_cfg["night_dba"] - pen) for sd in ("W", "E", "N", "S")}
    worst_night = None if any(v is None for v in sb_night.values()) else max(sb_night.values())

    home_dist = float(cfg.get("home_dist_m", 150.0))
    receiver_dist = 0.0 if ord_cfg.get("measurement_point") == "fence" else home_dist
    pts_home = dict(W=(f[0] - receiver_dist, cz), E=(f[2] + receiver_dist, cz), N=(cx, f[3] + receiver_dist), S=(cx, f[1] - receiver_dist))
    home_levels = {sd: level_at(rx, rz, site["srcs"], site["barriers"], site["veg"], method) for sd, (rx, rz) in pts_home.items()}
    loudest_side = max(home_levels, key=lambda sd: home_levels[sd]["dba"])
    loudest = home_levels[loudest_side]
    loudest_dbc_side = max(home_levels, key=lambda sd: home_levels[sd]["dbc"])
    max_dbc = home_levels[loudest_dbc_side]["dbc"]
    max_ca_gap = max(lv["ca_gap"] for lv in home_levels.values())
    eff_dba = round(loudest["dba"] + pen, 1)
    non_exempt = [s for s in site["srcs"] if s[0] != "diesel"]
    receivers = []
    for side, (x, z) in pts_home.items():
        ne = level_at(x, z, non_exempt, site["barriers"], site["veg"], method)
        distance = min((math.hypot(x - p[1], z - p[2]) for p in site["installed_equip"]), default=receiver_dist)
        receivers.append(dict(label=side, **home_levels[side], dist_m=math.floor(receiver_dist + 0.5),
                              equip_dist_m=math.floor(distance + 0.5), non_exempt_dba=ne["dba"], non_exempt_dbc=ne["dbc"]))
    verdict = evaluate_ordinance(receivers, ord_cfg)

    return dict(
        name=cfg.get("name", "Proposed site"),
        it_mw=float(cfg.get("it_mw", 50)),
        cooling=cfg.get("cooling", "chiller"),
        mode=cfg.get("mode", "grid"),
        home_dist_m=home_dist,
        measurement_point=ord_cfg.get("measurement_point", "property_line"),
        receiver_dist_m=receiver_dist,
        loudest_side=loudest_side,
        loudest_dbc_side=loudest_dbc_side,
        dba=loudest["dba"],
        eff_dba=eff_dba,
        dbc=max_dbc,
        ca_gap=max_ca_gap,
        lf_flag=max_ca_gap >= ord_cfg["max_ca_gap"],
        setback_night_m=worst_night,
        setback_night_ft=round(worst_night * FT_PER_M) if worst_night is not None else None,
        pass_ordinance=verdict["pass_ordinance"],
        evaluation_status=verdict["evaluation_status"],
        ordinance_counts=verdict["counts"],
        gen_exempt=verdict["gen_exempt"],
        daytime_only_run=verdict["daytime_only_run"],
        receivers=verdict["receivers"],
        top_source=loudest["top"],
        counts=site["counts"],
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description="ISO 9613-2 data center proposal noise screener.")
    ap.add_argument("--name", default="Proposed site")
    ap.add_argument("--it-mw", type=float, default=50.0)
    ap.add_argument("--footprint-m2", type=float, default=None)
    ap.add_argument("--buildings", type=int, default=None)
    ap.add_argument("--cooling", choices=["chiller", "drycooler", "hybrid", "tower"], default="chiller")
    ap.add_argument("--mode", choices=["grid", "test", "outage", "gas_recip", "gas_turbine"], default="grid")
    ap.add_argument("--layout", choices=["standard", "far", "inner"], default="standard")
    ap.add_argument("--home-dist", type=float, default=150.0, help="Nearest home distance from fence in metres")
    ap.add_argument("--night-dba", type=float, default=50.0)
    ap.add_argument("--day-dba", type=float, default=60.0)
    ap.add_argument("--setback-m", type=float, default=None)
    ap.add_argument("--measurement-point", choices=["property_line", "home", "fence"], default="property_line")
    ap.add_argument("--gen-test-rule", choices=["daytime_only", "exempt", "capped", "full_limits"], default="daytime_only")
    ap.add_argument("--max-dbc", type=float, default=None)
    ap.add_argument("--tonal-penalty", type=float, default=0.0)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--night", action="store_true")
    ap.add_argument("--wall", action="store_true")
    ap.add_argument("--berm", action="store_true")
    ap.add_argument("--veg", action="store_true")
    ap.add_argument("--method", choices=["iso", "lbnl", "hard"], default="iso")
    ap.add_argument("--batch", type=Path, help="CSV or JSON file of multiple proposals to screen")
    ap.add_argument("--out", type=Path, help="Output CSV or JSON path")
    args = ap.parse_args(argv)

    ord_cfg = dict(day_dba=args.day_dba, night_dba=args.night_dba, max_dbc=args.max_dbc, tonal_penalty=args.tonal_penalty,
                   setback_m=args.setback_m, measurement_point=args.measurement_point, gen_test_rule=args.gen_test_rule)
    if args.batch:
        if args.batch.suffix.lower() == ".json":
            rows = json.loads(args.batch.read_text())
        else:
            with args.batch.open(newline="") as fh:
                rows = list(csv.DictReader(fh))
        results = [screen_proposal(r, ord_cfg, args.method) for r in rows]
        if args.out:
            if args.out.suffix.lower() == ".json":
                args.out.write_text(json.dumps(results, indent=2) + "\n")
            else:
                fields = [k for k, v in results[0].items() if not isinstance(v, (dict, list))]
                with args.out.open("w", newline="") as fh:
                    w = csv.DictWriter(fh, fieldnames=fields)
                    w.writeheader()
                    for res in results:
                        w.writerow({k: res[k] for k in fields})
        else:
            print(json.dumps(results, indent=2))
        return 0

    cfg = dict(
        name=args.name, it_mw=args.it_mw, footprint_m2=args.footprint_m2, buildings=args.buildings,
        cooling=args.cooling, mode=args.mode, layout=args.layout, home_dist_m=args.home_dist,
        mitigations=dict(quiet=args.quiet, night=args.night, wall=args.wall, berm=args.berm, veg=args.veg),
    )
    res = screen_proposal(cfg, ord_cfg, args.method)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
