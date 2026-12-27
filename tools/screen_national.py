#!/usr/bin/env python3
"""National noise screen: which US data centers in OpenStreetMap could be loud enough at the nearest homes to
break a typical residential limit, with cooling at full load (cooling and transformers; no generator tests).

    python3 tools/screen_national.py fetch [k n [r]]  download homes near each data center in 1-degree tiles
        (resumable; run k = 0..n-1 in parallel; r = 1 walks the same tiles in reverse to meet a forward run)
    python3 tools/screen_national.py            run the screen (standard library only)

Inputs, fetched once with the Overpass API (see research/raw/36-national/README.md):
  research/raw/36-national/dc-geom.json     every way, node and relation tagged telecom=data_center or
                                            building=data_center in the US, with geometry
  research/raw/36-national/homes-tiles3/    per 1-degree tile, within 1.5 km of a data center: landuse=residential
                                            areas, buildings tagged as homes, industrial and commercial zones, and
                                            the bounding box of every untagged building (git-ignored, about 300 MB)
Output: data/noise-national.json and .js

Method, a simplified form of tools/noise.py:
  1. An outline with no building tag that encloses a mapped data center building is the property line and is
     dropped; a campus mapped only by property lines is listed but not screened (footprint unknown). Data
     center outlines within 250 m of each other form one campus (a cluster: in Ashburn one campus holds many
     operators). A building outline inside a larger one is a duplicate and is dropped. Nodes without an
     outline are listed but not screened (no footprint).
  2. Continuous sound power from the footprint: Lw = K + 10 lg(footprint m2), with cooling at full fan speed.
     The full site models' unit counts and ratings give 72 to 75 dB(A) per m2 of building (Chandler, Salem,
     Great Oak, Vantage). With K = 74 this screen read 6 to 7 dB above those models at the loudest home (median
     of five cooling models). Great Oak's approximate resident report lacks matched receptor, metric and
     calibration metadata and is not a comparable field measurement. Barriers and woodland in the models explain
     1 to 7 dB of that (tools/screening_test.py); source placement, home sets and area conventions the rest.
     Typical K = 68 is an effective constant fitted end to end (median gap) so the screen matches them; the
     90% interval on the mean gap (summary.fit) shows how far the counts move with five sites.
     High K = 74 is the sound power with no screening credit; low K = 62 is quiet catalogue equipment, 6 dB
     under typical. These are scenarios, not an error band. Multi-storey buildings count once.
  3. That power is spread over points every 20 m along each outline, 10 m above grade, with the shared chiller
     spectral template from the filed Coal City model (not an operating-site measurement). Points on the far side of their own building are left out (about -3 dB,
     standing in for the building's screening; noise.py models that screening as a barrier).
  4. ISO 9613-2 terms as in noise.py: spreading, air absorption, soft ground (eq. 10) with D_omega.
     No barriers, terrain, foliage or reflections; no tonal penalty.
  5. Receivers, three ways of counting a home (each reported separately):
       tagged   buildings tagged as homes (house, apartments ...): the lower bound
       home     tagged homes plus untagged buildings of house size (40 to 500 m2) outside industrial and
                commercial zones and more than 100 m from the campus: the central count. Some of these are
                garages, barns or sheds, so it leans high.
       max      also the nearest edge of each residential zone (points every 25 m): the upper bound
     A home within 40 m of the outline (twice the source spacing) is too close for this screen: it is
     flagged (homes_within_40m) and the next home is scored. Levels are at the home, not the property line most
     limits use, so they read lower than a property-line check would. They are steady levels with no
     tonal penalty, while some ordinances use maximum levels, dB(C) or tonal penalties.
     OpenStreetMap misses some homes, so a campus with none nearby is "unknown", not "clear".
  6. Each campus with a full site model in twins/ is compared numerically with that model; reported observations and independent studies are context only (checks).
Thresholds: 55 dB(A) (a common residential limit, e.g. Loudoun County VA day and night), 50 (New Jersey's
night limit, applied at Vineland; North Tonawanda NY's night limit), 45 (data-center night limits reported
for Phoenix and McPherson County SD).
"""
import json
import math
import os

import noise_data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "research", "raw", "36-national")
BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000]
AW = [-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1]
ALPHA = [0.1, 0.4, 1.0, 1.9, 3.7, 9.7, 32.8, 117.0]
SHAPE = [-3, 4, -1, 0, 1, -3, -7, -12]          # Coal City chiller discharge, as noise.py "chiller_cc"
K = {"low": 62.0, "typical": 68.0, "high": 74.0}
SRC_H, RX_H, STEP = 10.0, 1.5, 20.0
LIMITS = [55, 50, 45]
HOME_TAGS = {"house", "residential", "detached", "semidetached_house", "terrace", "apartments", "bungalow", "dormitory"}


def spectrum(lwa):
    a = 10 * math.log10(sum(10 ** ((r + w) / 10) for r, w in zip(SHAPE, AW)))
    return [lwa - a + r for r in SHAPE]


def proj(lat0, lon0):
    c = math.cos(math.radians(lat0))
    return lambda lat, lon: ((lon - lon0) * 111320 * c, (lat - lat0) * 110540)


def area(P):
    return abs(sum(P[i][0] * P[i - 1][1] - P[i - 1][0] * P[i][1] for i in range(len(P)))) / 2


def seg_dist(p, a, b):
    ax, az, bx, bz = a[0], a[1], b[0], b[1]
    dx, dz = bx - ax, bz - az
    L = dx * dx + dz * dz
    t = 0 if L == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - az) * dz) / L))
    return math.hypot(p[0] - ax - t * dx, p[1] - az - t * dz), (ax + t * dx, az + t * dz)


def inside(p, P):
    x, z, c = p[0], p[1], False
    for i in range(len(P)):
        (x1, z1), (x2, z2) = P[i - 1], P[i]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            c = not c
    return c


def outline_points(P):
    pts = []
    for i in range(len(P)):
        a, b = P[i - 1], P[i]
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) // STEP))
        pts += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return pts


def level(rx, pts, lwa_each, centroids):
    """A-weighted level at receiver rx from equal point sources; points behind their building are dropped."""
    lw = spectrum(lwa_each)
    e = 0.0
    for (x, z), (cx, cz) in zip(pts, centroids):
        if math.hypot(rx[0] - x, rx[1] - z) > math.hypot(rx[0] - cx, rx[1] - cz) + 5:
            continue                                   # far side of its own building: screened, left out
        dp = max(1.0, math.hypot(rx[0] - x, rx[1] - z))
        d3 = math.hypot(dp, SRC_H - RX_H)
        div = 20 * math.log10(d3) + 11
        ground = max(0.0, 4.8 - (SRC_H + RX_H) / dp * (17 + 300 / dp))
        dom = 10 * math.log10(1 + (dp ** 2 + (SRC_H - RX_H) ** 2) / (dp ** 2 + (SRC_H + RX_H) ** 2))
        e += sum(10 ** ((lw[i] + dom - div - ALPHA[i] * d3 / 1000 - ground + AW[i]) / 10) for i in range(8))
    return 10 * math.log10(e) if e > 0 else 0.0


def polys(el):
    """Outer rings of a way or relation as lat/lon lists."""
    if el["type"] == "way" and el.get("geometry"):
        return [[(p["lat"], p["lon"]) for p in el["geometry"]]]
    if el["type"] == "relation":
        return [[(p["lat"], p["lon"]) for p in m["geometry"]] for m in el.get("members", [])
                if m.get("role") == "outer" and m.get("geometry")]
    return []


SERVERS = ["https://overpass.private.coffee/api/interpreter", "https://overpass-api.de/api/interpreter"]
WORK_ZONES = "industrial|commercial|retail|railway|military|construction"
SITE_BUFFER = 100   # m: an untagged building this close to a campus is taken as part of it (guard house, switch room, container)
NEAR_FIELD = 40     # m: twice the source spacing; a closer home is flagged, not scored (the screen is not valid that close)


def tile_query(sites):
    """Overpass query for the homes around a list of (lat, lon, radius m) points. Built from this project's own data
    center coordinates, not the server's tags: a public mirror can lag OpenStreetMap by months and miss new campuses.
    It ends with a count, so a reply cut short by a busy server (no error, just missing elements) can be rejected."""
    ar = ["(around:%d,%.5f,%.5f)" % (r, la, lo) for la, lo, r in sites]
    body = "".join("way%s[landuse=residential];way%s[building~\"^(%s)$\"];way%s[landuse~\"^(%s)$\"];"
                   % (a, a, "|".join(sorted(HOME_TAGS)), a, WORK_ZONES) for a in ar)
    yes = "".join("way%s[building=yes];" % a for a in ar)     # untagged buildings: bounding boxes only
    return "[out:json][timeout:600];(%s);out geom tags;(%s);out bb;out count;" % (body, yes)


def tile_sites(dcs):
    """Data center points by 1-degree tile: centroid and search radius (1.5 km past the campus edge), deduped."""
    tiles = {}
    for el in dcs:
        pts = [(el["lat"], el["lon"])] if el["type"] == "node" else [p for r in polys(el) for p in r]
        if not pts:
            continue
        la, lo = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        half = max(math.hypot((p[0] - la) * 110540, (p[1] - lo) * 111320 * math.cos(math.radians(la))) for p in pts)
        tiles.setdefault((math.floor(la), math.floor(lo)), []).append((la, lo, 1500 + half))
    for k, v in tiles.items():
        v.sort(key=lambda s: -s[2])
        kept = []
        for s in v:      # a point inside a kept circle with room to spare adds nothing
            if not any(math.hypot((s[0] - t[0]) * 110540, (s[1] - t[1]) * 111320 * math.cos(math.radians(s[0])))
                       + s[2] <= t[2] for t in kept):
                kept.append(s)
        tiles[k] = kept
    return tiles


def complete(text):
    """True for a whole reply: it parses and ends with the closing count."""
    try:
        el = json.loads(text)["elements"]
    except ValueError:
        return False
    return bool(el) and el[-1].get("type") == "count" and not json.loads(text).get("remark")


def covered(site, saved):
    """True when a (lat, lon, radius) search circle lies inside one already fetched."""
    return any(math.hypot((site[0] - t[0]) * 110540, (site[1] - t[1]) * 111320 * math.cos(math.radians(site[0])))
               + site[2] <= t[2] + 1 for t in saved)


def fetch(worker=0, workers=1, reverse=0):
    """Homes and residential areas within 1.5 km of a tagged data center, one 1-degree tile at a time. Resumable:
    a tile is fetched again unless its saved reply is complete. Each tile keeps the search circles it was fetched
    with (<tile>.sites.json); data centers added later that fall outside them are fetched into a supplement file
    (<tile>+<n>.json) instead of refetching the whole tile."""
    import subprocess
    import time
    tiles = tile_sites(json.load(open(os.path.join(RAW, "dc-geom.json")))["elements"])
    tdir = os.path.join(RAW, "homes-tiles3")
    os.makedirs(tdir, exist_ok=True)
    order = list(enumerate(sorted(tiles)))
    for n, (a, b) in (order[::-1] if reverse else order):    # a reverse run meets a forward run halfway
        if n % workers != worker:
            continue
        f = os.path.join(tdir, "%d_%d.json" % (a, b))
        sf = os.path.join(tdir, "%d_%d.sites.json" % (a, b))
        saved = [tuple(t) for t in json.load(open(sf))] if os.path.exists(sf) else []
        if os.path.exists(f) and complete(open(f).read()):
            if not os.path.exists(sf):
                raise SystemExit("%s has no %s: record the search circles it was fetched with first" % (f, sf))
            todo = [t for t in tiles[(a, b)] if not covered(t, saved)]
            if not todo:
                continue
            k = 1
            while os.path.exists(os.path.join(tdir, "%d_%d+%d.json" % (a, b, k))):
                k += 1
            f = os.path.join(tdir, "%d_%d+%d.json" % (a, b, k))
        else:
            todo, saved = tiles[(a, b)], []
        q = tile_query(todo)
        ok = False
        for attempt in range(6):
            srv = SERVERS[(worker + attempt + reverse) % len(SERVERS)]
            r = subprocess.run(["curl", "-s", "-m", "620", "-X", "POST", srv, "-H", "User-Agent: dc-noise-screen/1.0",
                                "--data-urlencode", "data=" + q], capture_output=True, text=True)
            if complete(r.stdout):
                tmp = f + ".part"
                open(tmp, "w").write(r.stdout)
                os.replace(tmp, f)
                json.dump(saved + [list(t) for t in todo], open(sf, "w"))
                ok = True
                break
            time.sleep(15 * (attempt + 1))
        print("%d/%d tile %d,%d (%d sites) %s %s" % (n + 1, len(tiles), a, b, len(todo), os.path.basename(f), "ok" if ok else "FAILED"),
              flush=True)


MEASURED = {   # Legacy reports/studies retained as context, not calibrated field validation.
    # Numeric comparison requires matched receptor/state/metric and calibration metadata; none qualify yet.
    "great-oak-aws-manassas": ("Community monitoring chart shows 25-point averages. It provides no matched receiver comparison to isolate a retrofit effect. Facility sound is not isolated, so these averages are not compared with the model. Great Oak community presentation hosted by Prince William County, March 19, 2025, slide 9. https://www.pwcva.gov/assets/2025-03/DCOAG%20Great%20Oak%20Status%20Proposed%20Ordinance%20Levels%20PowerPoint%2020250319.pdf#page=9", None),
    "cyrusone-aurora-il": ("residents' phone readings 63 to 85 dB (unofficial); not compared", None),
    "cyrusone-chandler-az": ("none published", None),
    "aws-new-carlisle-in": ("46.4 dB(A) at 540 m (independent model for residents, reported); not compared with the screen, which has no campus at this site; the full model gives 51.6 at its home 543 m away", None),
    "aws-wilmington-oh": ("no measurement; AWS's own CadnaA study (2026-01-06) is another model, gives only 55 and 60 dB(A) contours and says homes meet 55 at night; not compared", None),
    "related-oracle-saline-mi": ("none; the consent judgment sets 55 dB at all property lines, and the nearest mapped probable homes are 1.75 km away; not compared", None),
    "dowagiac-mi": ("Complaint ¶25 alleges that without adequate mitigation, generators and cooling equipment can cause high community noise levels. It gives no measured home level or receiver location. Allegation only, not compared with the model. W.D. Mich. 1:26-cv-01694, ECF 1, May 26, 2026, pp. 4-5. https://storage.courtlistener.com/recap/gov.uscourts.miwd.120988/gov.uscourts.miwd.120988.1.0.pdf#page=5", None),
    "vantage-va2": ("60 dB(A) at a property line during a generator run (resident, reported); not normal running", None),
    "dataone-vineland": ("over 50 dB(A) at night about 1.6 km away, generators running (county inspection); not compared", None),
}


def site_checks(out, geo):
    """The screen at each real site this project modelled in full (tools/noise.py), next to that model and any
    measurement: the test of whether a footprint-only screen is good enough to count with. The screen is scored at
    the model's own homes, so both compare the same receivers; its level at its own OpenStreetMap homes is kept
    alongside (the two home sets can differ by hundreds of metres)."""
    rows = []
    for sid in sorted(os.listdir(os.path.join(ROOT, "twins"))):
        g = os.path.join(ROOT, "twins", sid, "osm_geom.json")
        if not (os.path.exists(g) and noise_data.exists(ROOT, sid)):
            continue
        G, N = json.load(open(g)), noise_data.load(ROOT, sid)
        c = math.cos(math.radians(G["lat"]))
        def edge(r):      # metres from the twin's centre to the campus bounding box (0 inside it)
            b = r["bbox"]
            return math.hypot(max(b[0] - G["lat"], 0, G["lat"] - b[2]) * 110540, max(b[1] - G["lon"], 0, G["lon"] - b[3]) * 111320 * c)
        near = min(out, key=edge)
        dist = edge(near)
        base = "grid|base" if N["results"].get("grid|base", {}).get("homes") else None    # cooling only; a generator test is not comparable
        full = max(N["results"][base]["homes"]) if base else None
        m = MEASURED.get(sid)
        hit = dist < 150            # the twin's centre on or next to the campus; farther, it is a different site
        at_model = {}
        if hit and id(near) in geo and N.get("homes") and not near.get("parcel_only"):     # footprint unknown: not scored
            lat0, lon0, pts, cents, A, rings = geo[id(near)]
            P = proj(lat0, lon0)
            rot = math.radians(G.get("rotation_deg", 0.0))
            hp = []
            for h in N["homes"]:      # model frame (turned by -rotation) back to lat/lon, then into the campus frame
                x = h["x"] * math.cos(rot) - h["z"] * math.sin(rot)
                z = h["x"] * math.sin(rot) + h["z"] * math.cos(rot)
                q = P(G["lat"] + z / 110540, G["lon"] + x / (111320 * c))
                if not any(inside(q, r) for r in rings):
                    hp.append(q)
            for sc, k in K.items():
                lw_each = k + 10 * math.log10(A) - 10 * math.log10(len(pts))
                at_model[sc] = round(max(level(q, pts, lw_each, cents) for q in hp), 1) if hp else None
        rows.append({"twin": sid, "title": N.get("title"), "full_model_dba": full, "full_model_case": base,
                     "screen_campus": near.get("name") if hit else None, "screen_parcel_only": bool(hit and near.get("parcel_only")), "screen_campus_m": round(dist),
                     "screen_dba": at_model.get("typical"),
                     "screen_range": [at_model.get("low"), at_model.get("high")] if at_model else None,
                     "screen_own_homes_dba": near.get("home_dba_typical") if hit else None,
                     "screen_own_nearest_m": near.get("nearest_building_home_m") if hit else None,
                     "measured": m[0] if m else None, "measured_dba": m[1] if m else None})
    return rows


def main():
    dcs = json.load(open(os.path.join(RAW, "dc-geom.json")))["elements"]
    homes, seen = [], set()
    tdir = os.path.join(RAW, "homes-tiles3")
    for fn in sorted(os.listdir(tdir)):
        if not fn.endswith(".json") or fn.endswith(".sites.json"):
            continue
        for el in json.load(open(os.path.join(tdir, fn)))["elements"]:
            if el.get("type") != "count" and el["id"] not in seen:
                seen.add(el["id"])
                homes.append(el)
    feats, points_only = [], []
    for el in dcs:
        rings = [r for r in polys(el) if len(r) >= 4]
        tags = el.get("tags", {})
        if not rings:
            if el["type"] == "node":
                points_only.append({"id": "node/%d" % el["id"], "lat": el["lat"], "lon": el["lon"], "name": tags.get("name"),
                                    "operator": tags.get("operator")})
            continue
        for r in rings:
            lat = sum(p[0] for p in r) / len(r)
            lon = sum(p[1] for p in r) / len(r)
            feats.append({"osm": "%s/%d" % (el["type"], el["id"]), "ring": r, "lat": lat, "lon": lon, "tags": tags})
    # an outline without a building tag that holds a mapped data center building is the property, not a building:
    # counting it would add its whole area to the sound power and put sources on the property line
    bcell = {}
    for f in feats:
        if "building" in f["tags"]:
            bcell.setdefault((math.floor(f["lat"] * 100), math.floor(f["lon"] * 100)), []).append(f)
    parcels = []
    for f in feats:
        if "building" in f["tags"]:
            continue
        la0, la1 = min(p[0] for p in f["ring"]), max(p[0] for p in f["ring"])
        lo0, lo1 = min(p[1] for p in f["ring"]), max(p[1] for p in f["ring"])
        inner = (g for a in range(math.floor(la0 * 100), math.floor(la1 * 100) + 1)
                 for b in range(math.floor(lo0 * 100), math.floor(lo1 * 100) + 1) for g in bcell.get((a, b), []))
        if any(g is not f and inside((g["lat"], g["lon"]), f["ring"]) for g in inner):
            parcels.append(f)
    dropped = {id(f) for f in parcels}
    feats = [f for f in feats if id(f) not in dropped]
    # a building outline inside a larger building outline is the same building mapped twice (or a part of it):
    # counting both would add its area twice
    nested = []
    ring_a = lambda r: abs(sum(r[i - 1][1] * r[i][0] - r[i][1] * r[i - 1][0] for i in range(len(r))))
    cover = {}     # building outlines by every 0.01-degree cell their bounding box touches
    for g in feats:
        if "building" in g["tags"]:
            la = [p[0] for p in g["ring"]]
            lo = [p[1] for p in g["ring"]]
            for a in range(math.floor(min(la) * 100), math.floor(max(la) * 100) + 1):
                for b in range(math.floor(min(lo) * 100), math.floor(max(lo) * 100) + 1):
                    cover.setdefault((a, b), []).append(g)
    for f in feats:
        if "building" not in f["tags"]:
            continue
        a_f = ring_a(f["ring"])
        for g in cover.get((math.floor(f["lat"] * 100), math.floor(f["lon"] * 100)), []):
            if g is not f and ring_a(g["ring"]) > a_f and sum(inside((f["lat"] + 0.95 * (p[0] - f["lat"]), f["lon"] + 0.95 * (p[1] - f["lon"])), g["ring"])
                                                               for p in f["ring"]) >= 0.8 * len(f["ring"]):   # pulled 5% in: shared edges count
                nested.append(f)
                print("nested outline dropped: %s inside %s" % (f["osm"], g["osm"]))
                break
    dropped = {id(f) for f in nested}
    feats = [f for f in feats if id(f) not in dropped]
    # campuses: union-find on centroid distance
    parent = list(range(len(feats)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    cells = {}
    for i, f in enumerate(feats):
        cells.setdefault((round(f["lat"] * 200), round(f["lon"] * 200)), []).append(i)
    for (a, b), idx in cells.items():
        near = [j for da in (-1, 0, 1) for db in (-1, 0, 1) for j in cells.get((a + da, b + db), [])]
        for i in idx:
            for j in near:
                if j > i:
                    fi, fj = feats[i], feats[j]
                    dx = (fi["lon"] - fj["lon"]) * 111320 * math.cos(math.radians(fi["lat"]))
                    if math.hypot(dx, (fi["lat"] - fj["lat"]) * 110540) < 250:
                        parent[find(i)] = find(j)
    groups = {}
    for i in range(len(feats)):
        groups.setdefault(find(i), []).append(feats[i])
    # receivers indexed on a coarse grid (about 1.1 km cells)
    # kinds: "h" building tagged as a home, "p" probable home (untagged building of house size outside any
    # industrial or commercial zone), "a" edge of a landuse=residential area
    zones = []
    for el in homes:
        if el.get("tags", {}).get("landuse") in WORK_ZONES.split("|"):
            for r in polys(el):
                if len(r) >= 4:
                    zones.append((min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r), r))
    zone_cells = {}
    for z in zones:
        for a in range(math.floor(z[0] * 100), math.floor(z[2] * 100) + 1):
            for b in range(math.floor(z[1] * 100), math.floor(z[3] * 100) + 1):
                zone_cells.setdefault((a, b), []).append(z)

    def in_zone(la, lo):
        return any(z[0] <= la <= z[2] and z[1] <= lo <= z[3] and inside((la, lo), z[4])
                   for z in zone_cells.get((math.floor(la * 100), math.floor(lo * 100)), []))
    rx_cells = {}
    n_prob = 0
    for el in homes:
        tags = el.get("tags", {})
        if "geometry" not in el and tags.get("building") == "yes":   # fetched with out bb: no outline, size only
            b = el["bounds"]
            la, lo = (b["minlat"] + b["maxlat"]) / 2, (b["minlon"] + b["maxlon"]) / 2
            a = (b["maxlat"] - b["minlat"]) * 110540 * (b["maxlon"] - b["minlon"]) * 111320 * math.cos(math.radians(la))
            if 40 <= a <= 500 and not in_zone(la, lo):
                n_prob += 1
                rx_cells.setdefault((round(la * 100), round(lo * 100)), []).append((la, lo, "p", el["id"]))
            continue
        kind = "a" if tags.get("landuse") == "residential" else "h" if tags.get("building") in HOME_TAGS else None
        if not kind:
            continue
        for r in polys(el):
            pts_ = list(r)
            if kind == "a":     # a zone's nearest point can sit mid-edge: add points every 25 m along each edge
                pts_ = []
                for (a1, b1), (a2, b2) in zip(r, r[1:] + r[:1]):
                    n_ = max(1, int(math.hypot((a2 - a1) * 110540, (b2 - b1) * 111320 * math.cos(math.radians(a1))) / 25))
                    pts_ += [(a1 + (a2 - a1) * t / n_, b1 + (b2 - b1) * t / n_) for t in range(n_)]
            for p in pts_:
                rx_cells.setdefault((round(p[0] * 100), round(p[1] * 100)), []).append((p[0], p[1], kind, el["id"]))
    out, geo = [], {}      # geo: campus geometry kept for scoring the site checks at the models' own homes
    for g in groups.values():
        lat0 = sum(f["lat"] for f in g) / len(g)
        lon0 = sum(f["lon"] for f in g) / len(g)
        P = proj(lat0, lon0)
        rings = [[P(a, b) for a, b in f["ring"]] for f in g]
        A = sum(area(r) for r in rings)
        pts, cents = [], []
        for r in rings:
            op = outline_points(r)
            c = (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
            pts += op
            cents += [c] * len(op)
        if not pts or A < 50:
            continue
        cand, close = {}, set()
        lats = [p[0] for f in g for p in f["ring"]]
        lons = [p[1] for f in g for p in f["ring"]]
        dla, dlo = 1600 / 110540, 1600 / (111320 * math.cos(math.radians(lat0)))   # every cell within 1.5 km of the outline
        for ca in range(round((min(lats) - dla) * 100), round((max(lats) + dla) * 100) + 1):
            for cb in range(round((min(lons) - dlo) * 100), round((max(lons) + dlo) * 100) + 1):
                for la, lo, kind, hid in rx_cells.get((ca, cb), []):
                    q = P(la, lo)
                    if any(inside(q, r) for r in rings):
                        continue
                    d = min(seg_dist(q, r[i - 1], r[i])[0] for r in rings for i in range(len(r)))
                    if kind == "h" and d < NEAR_FIELD:     # tagged homes only: untagged buildings this close count as site buildings
                        close.add(hid)
                    if d > 1500 or d < NEAR_FIELD or (kind == "p" and d < SITE_BUFFER):
                        continue
                    key = (kind, hid)
                    if key not in cand or d < cand[key][0]:
                        cand[key] = (d, q)
        names = sorted({f["tags"].get("name") for f in g if f["tags"].get("name")})
        ops = sorted({f["tags"].get("operator") for f in g if f["tags"].get("operator")})
        rec = {"lat": round(lat0, 5), "lon": round(lon0, 5), "buildings": len(g), "footprint_m2": round(A),
               "name": "; ".join(names)[:120] or None, "operator": "; ".join(ops)[:80] or None,
               "bbox": [round(min(lats), 5), round(min(lons), 5), round(max(lats), 5), round(max(lons), 5)],
               "osm": [f["osm"] for f in g][:12], "homes_tagged_1500m": sum(1 for k in cand if k[0] == "h"),
               "homes_probable_1500m": sum(1 for k in cand if k[0] == "p"),
               "res_areas_1500m": sum(1 for k in cand if k[0] == "a")}
        if close:      # homes too close for the screen: flagged so the row is not read as the worst case
            rec["homes_within_40m"] = len(close)
        if not any("building" in f["tags"] for f in g):    # only a property outline: footprint unknown, not screened
            rec["parcel_only"] = True
        elif cand:
            ranked = sorted(cand.items(), key=lambda kv: kv[1][0])
            nearest = ranked[0][1]
            rec["nearest_home_m"] = round(nearest[0])
            rec["nearest_is_area_edge"] = ranked[0][0][0] == "a"
            near_set = ranked[:60]                        # the closest receivers decide the worst case
            tagged = [kv for kv in ranked if kv[0][0] == "h"][:30]
            homes_near = [kv for kv in ranked if kv[0][0] in "hp"][:30]
            rec["nearest_kind"] = {"h": "tagged home", "p": "probable home", "a": "residential area edge"}[ranked[0][0][0]]
            if tagged:
                rec["nearest_tagged_home_m"] = round(tagged[0][1][0])
            if homes_near:
                rec["nearest_building_home_m"] = round(homes_near[0][1][0])
            for sc, k in K.items():
                lw_each = k + 10 * math.log10(A) - 10 * math.log10(len(pts))
                lv = [level(q, pts, lw_each, cents) for _, (d, q) in near_set]
                rec["max_dba_" + sc] = round(max(lv), 1)          # any receiver, area edges included: upper bound
                if homes_near:                                    # tagged and probable home buildings: central
                    rec["home_dba_" + sc] = round(max(level(q, pts, lw_each, cents) for _, (d, q) in homes_near), 1)
                if tagged:                                        # tagged home buildings only: lower bound
                    rec["tagged_dba_" + sc] = round(max(level(q, pts, lw_each, cents) for _, (d, q) in tagged), 1)
                if sc == "typical":
                    home_lv = [level(q, pts, lw_each, cents) for key, (d, q) in ranked if key[0] in "hp" and d < 800]
                    rec["homes_over"] = {str(L): sum(1 for v in home_lv if v > L) for L in LIMITS}
        out.append(rec)
        geo[id(rec)] = (lat0, lon0, pts, cents, A, rings)
    out.sort(key=lambda r: -(r.get("max_dba_typical") or 0))
    known = [r for r in out if "max_dba_typical" in r]
    summary = {"campuses": len(out), "with_footprint_points_only": len(points_only), "with_homes_in_osm_1500m": len(known),
               "with_home_building_1500m": sum(1 for r in known if "home_dba_typical" in r),
               "with_tagged_home_1500m": sum(1 for r in known if "tagged_dba_typical" in r),
               "probable_homes_used": n_prob, "work_zones": len(zones),
               "parcel_outlines_dropped": len(parcels), "nested_outlines_dropped": len(nested),
               "parcel_only_campuses": sum(1 for r in out if r.get("parcel_only"))}
    for sc in K:
        for L in LIMITS:
            summary[f"over_{L}_{sc}"] = sum(1 for r in known if r["max_dba_" + sc] > L)
            summary[f"home_over_{L}_{sc}"] = sum(1 for r in known if r.get("home_dba_" + sc, 0) > L)
            summary[f"tagged_home_over_{L}_{sc}"] = sum(1 for r in known if r.get("tagged_dba_" + sc, 0) > L)
    for lo, hi, lab in ((0, 5000, "under 5,000 m2"), (5000, 20000, "5,000 to 20,000 m2"), (20000, 1e12, "over 20,000 m2")):
        sub = [r for r in known if lo <= r["footprint_m2"] < hi]
        summary["size " + lab] = {"campuses": sum(1 for r in out if lo <= r["footprint_m2"] < hi), "with_homes": sum(1 for r in sub if "home_dba_typical" in r),
                                  **{f"over_{L}": sum(1 for r in sub if r.get("home_dba_typical", 0) > L) for L in LIMITS}}
    checks = site_checks(out, geo)
    # how sure is the fit? a 90% interval on the mean screen-minus-model gap at the cooling sites (t with n - 1
    # degrees of freedom); counts over each limit with K moved to either end
    import statistics
    gaps = [c["screen_dba"] - c["full_model_dba"] for c in checks if c["screen_dba"] is not None and c["full_model_dba"] is not None]
    if len(gaps) >= 3:
        t90 = {2: 2.92, 3: 2.35, 4: 2.13, 5: 2.02, 6: 1.94, 7: 1.89, 8: 1.86, 9: 1.83}.get(len(gaps) - 1, 1.8)
        m, half = statistics.mean(gaps), t90 * statistics.stdev(gaps) / math.sqrt(len(gaps))
        lo, hi = m - half, m + half
        summary["fit"] = {"sites": len(gaps), "mean_gap_db": round(m, 1), "gap_90pct_db": [round(lo, 1), round(hi, 1)],
                          "sd_db": round(statistics.stdev(gaps), 1),
                          "one_campus_90pct_db": round(t90 * statistics.stdev(gaps) * math.sqrt(1 + 1 / len(gaps)), 1),
                          **{f"home_over_{L}": [sum(1 for r in known if r.get("home_dba_typical", -99) - hi > L),
                                                sum(1 for r in known if r.get("home_dba_typical", -99) - lo > L)] for L in LIMITS}}
    fetched = __import__("datetime").date.fromtimestamp(os.path.getmtime(os.path.join(RAW, "dc-geom.json"))).isoformat()
    res = {"generated_from": "OpenStreetMap via Overpass, fetched " + fetched,
           "method": __doc__.split("Method,")[1].split("Thresholds")[0].strip(), "limits": LIMITS, "K": K,
           "summary": summary, "checks": checks, "campuses": out, "points_only": points_only,
           "modelled": noise_data.twins(ROOT)}                                             # twins with noise results, for links
    json.dump(res, open(os.path.join(ROOT, "data", "noise-national.json"), "w"), indent=0)
    open(os.path.join(ROOT, "data", "noise-national.js"), "w").write("window.NATIONAL = " + json.dumps(res) + ";\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["fetch"]:            # fetch [worker workers]: split the tiles over parallel runs, one per server
        fetch(*(int(x) for x in sys.argv[2:5]))
    else:
        main()
