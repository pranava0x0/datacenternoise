#!/usr/bin/env python3
"""Join recorded noise complaints to the national screen, and rank data centers near homes.

    python3 tools/model_complaints.py            writes data/complaint_sites.json and .js
    python3 tools/model_complaints.py --queue    also prints the sites that need a full site model, strongest evidence first

Reads research/datasets/noise-complaints.json (tools/complaint_records.py), data/noise-national.json
(tools/screen_national.py) and the place labels in viz/results-layout.js. Standard library only.

How each complaint site is modeled, best available first:
  full_model    the site has a detailed model here (viz/noise.html); its loudest-home level in normal running is shown
  screened      the complaint's own coordinates fall on a screened campus, so it gets the footprint screen's low, typical and
                high level at the loudest home
  no_home       on a screened campus, but OpenStreetMap shows no home candidate within 1.5 km, so there is no level to report
  no_footprint  the site is located, but no screened building outline is there
  not_located   only a town (or nothing) is known. A town centroid is never matched to a campus.
  general       not one site

The complaint never changes the modeled level, and the level never confirms or refutes the complaint. `fits` says whether the
screen covers what people complained about: it models cooling and transformers at full load, not generators, turbines or
construction, and its constant was fitted to data centers, not to open-air crypto mines.
"""
import json
import math
import os
import re
import statistics
import sys

import noise_data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEAR_M = 500            # "near homes": a home building within this distance of a campus building
BESIDE_M = 150
MATCH_M = 200           # slack around a campus's bounding box when matching a complaint's coordinates
SCREEN_COVERS = {"cooling", "transformers", "unspecified"}
STRENGTH = ("enforcement", "lawsuit", "measurement", "official_complaint", "petition", "resident_report")
# Complaint record -> detailed model in this repository. Reviewed by hand: a shared name is not enough.
FULL_MODELS = {
    "az-chandler-cyrusone": "cyrusone-chandler-az",
    "il-aurora-cyrusone": "cyrusone-aurora-il",
    "in-new-carlisle-aws": "aws-new-carlisle-in",
    "mi-dowagiac-hyperscale": "dowagiac-mi",
    "mi-saline-township-related-oracle": "related-oracle-saline-mi",
    "ma-lowell-markley": "markley-lowell-ma",
    "ny-niagara-falls-us-bitcoin": "us-bitcoin-niagara-falls-ny",
    "ny-north-tonawanda-digipower": "digihost-north-tonawanda-ny",
    "ut-west-jordan-aligned": "aligned-west-jordan-ut",
    "va-compass-leesburg": "compass-leesburg-va",
    "ms-southaven-xai-turbines": "xai-southaven-colonial-hills",
    "nj-dataone-vineland": "dataone-vineland",
    "oh-wilmington-aws": "aws-wilmington-oh",
    "tx-granbury-mara": "marathon-granbury-tx",
    "va-aws-great-oak-manassas": "great-oak-aws-manassas",
    "va-vantage-va2-sterling": "vantage-va2",
}


def load(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return json.load(f)


def places():
    with open(os.path.join(ROOT, "viz", "results-layout.js"), encoding="utf-8") as f:
        return json.loads(re.search(r"const campusPlaces = (.*);", f.read())[1])


def metres(lat1, lon1, lat2, lon2):
    return math.hypot((lat2 - lat1) * 111320, (lon2 - lon1) * 111320 * math.cos(math.radians((lat1 + lat2) / 2)))


def match(rec, campuses):
    """The campus whose bounding box, plus MATCH_M, holds the complaint's own coordinates; the nearest if several do."""
    if rec["location_precision"] not in ("site", "street"):
        return None
    lat, lon = rec["lat"], rec["lon"]
    dy, dx = MATCH_M / 111320, MATCH_M / (111320 * math.cos(math.radians(lat)))
    hits = [c for c in campuses if c["bbox"][0] - dy <= lat <= c["bbox"][2] + dy and c["bbox"][1] - dx <= lon <= c["bbox"][3] + dx]
    return min(hits, key=lambda c: metres(lat, lon, c["lat"], c["lon"]), default=None)


def levels(campus):
    v = [campus.get("home_dba_" + k) for k in ("low", "typical", "high")]
    return v if None not in v else None


def homes(campus):
    return campus["homes_tagged_1500m"] + campus["homes_probable_1500m"]


def fits(rec):
    if rec["facility_type"] == "crypto_mine":
        return "no: the screen was fitted to data centers, not crypto mines"
    if not SCREEN_COVERS & set(rec["noise_source"]):
        return "no: the complaint is about " + " and ".join(rec["noise_source"]) + ", which the screen leaves out"
    left_out = sorted(set(rec["noise_source"]) - SCREEN_COVERS)
    return "partly: the screen leaves out " + " and ".join(left_out) if left_out else "yes"


def site(rec, campuses, full):
    campus = match(rec, campuses)
    twin = FULL_MODELS.get(rec["id"])
    out = {k: rec[k] for k in ("id", "state", "city", "county", "site_name", "operator", "facility_type", "site_status", "class", "evidence",
                               "noise_source", "first_reported", "last_reported", "summary", "measured", "outcome", "resolved", "lat", "lon",
                               "location_precision")}
    out["sources"] = [{k: s[k] for k in ("url", "publisher", "date", "status")} for s in rec["sources"]]
    out["model"] = ("general" if rec["class"] == "general" else "full_model" if twin else "screened" if campus and levels(campus) else "no_home" if campus else
                    "no_footprint" if rec["location_precision"] in ("site", "street") else "not_located")
    out.update(twin=twin, full_model_dba=full.get(twin), campus=campus["osm"][0] if campus else None)
    if campus:
        out.update(home_dba=levels(campus), nearest_home_m=campus.get("nearest_building_home_m"), homes_1500m=homes(campus), fits=fits(rec))
    return out


def near_homes(campuses, labels, by_campus):
    rows = []
    for c in campuses:
        d = c.get("nearest_building_home_m")
        if d is None or d > NEAR_M or not levels(c):
            continue
        key = c["osm"][0]
        state, county, *towns = labels.get(key) or [None, None]
        rows.append({"campus": key, "name": c.get("name"), "operator": c.get("operator"), "state": state, "county": county, "near": towns[0] if towns else None,
                     "lat": c["lat"], "lon": c["lon"], "nearest_home_m": d, "homes_1500m": homes(c), "home_dba": levels(c),
                     "complaints": by_campus.get(key, [])})
    return sorted(rows, key=lambda r: (-r["home_dba"][1], r["nearest_home_m"]))


def compare(sites, campuses):
    """Do campuses with an actual complaint the screen covers read louder than the rest? Descriptive only: reported sites are not a random sample."""
    hit = {s["campus"] for s in sites if s["class"] == "actual" and s["campus"] and s["fits"][:2] != "no"}
    out = {}
    for name, group in (("with_complaint", [c for c in campuses if c["osm"][0] in hit]), ("others", [c for c in campuses if c["osm"][0] not in hit])):
        v = [levels(c)[1] for c in group if levels(c)]
        d = [c["nearest_building_home_m"] for c in group if c.get("nearest_building_home_m") is not None]
        out[name] = {"campuses": len(v), "median_typical_dba": round(statistics.median(v), 1) if v else None,
                     "over_50": sum(x > 50 for x in v), "median_nearest_home_m": round(statistics.median(d)) if d else None}
    return out


def queue(sites):
    """Actual complaints without a detailed model, strongest evidence first. Town-only sites need a location before any modeling."""
    todo = [s for s in sites if s["class"] == "actual" and s["model"] != "full_model" and s["site_status"] != "closed"]
    return sorted(todo, key=lambda s: (min(STRENGTH.index(e) for e in s["evidence"]), -len(s["evidence"]), s["location_precision"] not in ("site", "street"), s["id"]))


def loudest(twin):
    """Highest modeled home in the current site model, normal running. A model with only a generator test has none."""
    results = noise_data.load(ROOT, twin)["results"]
    case = next((results[k] for k in ("grid|base", "gas_turbine|base") if k in results), None)
    return max(case["homes"]) if case and case["homes"] else None


def build():
    complaints, national = load("research", "datasets", "noise-complaints.json"), load("data", "noise-national.json")
    campuses = national["campuses"]
    full = {twin: loudest(twin) for twin in FULL_MODELS.values()}
    sites = [site(r, campuses, full) for r in complaints["records"]]
    by_campus = {}
    for s in sites:
        if s["campus"]:
            by_campus.setdefault(s["campus"], []).append({"id": s["id"], "class": s["class"]})
    near = near_homes(campuses, places(), by_campus)
    count = lambda key: {v: sum(s[key] == v for s in sites) for v in sorted({s[key] for s in sites})}
    return {
        "updated": complaints["updated"], "K": national["K"], "near_m": NEAR_M, "beside_m": BESIDE_M,
        "summary": {"records": len(sites), "class": count("class"), "model": count("model"),
                    "states_with_actual": sorted({s["state"] for s in sites if s["class"] == "actual"}),
                    "campuses_screened": len(campuses), "near_homes": len(near), "beside_homes": sum(r["nearest_home_m"] <= BESIDE_M for r in near),
                    "near_homes_over_50": sum(r["home_dba"][1] > 50 for r in near),
                    "near_homes_with_actual_complaint": sum(any(c["class"] == "actual" for c in r["complaints"]) for r in near)},
        "comparison": compare(sites, campuses),
        "coverage": complaints["coverage"], "sites": sites, "near_homes": near, "model_queue": [s["id"] for s in queue(sites)]}


def main():
    data = build()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for name, body in (("complaint_sites.json", text + "\n"), ("complaint_sites.js", "window.COMPLAINT_SITES = " + text + ";\n")):
        with open(os.path.join(ROOT, "data", name), "w", encoding="utf-8") as f:
            f.write(body)
    print(json.dumps({**data["summary"], "comparison": data["comparison"]}, indent=1))
    if "--queue" in sys.argv:
        by_id = {s["id"]: s for s in data["sites"]}
        for i in data["model_queue"]:
            s = by_id[i]
            print(i, "|", s["model"], "|", ", ".join(s["evidence"]), "|", s["home_dba"] if s["campus"] else "-")


if __name__ == "__main__":
    main()
