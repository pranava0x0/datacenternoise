"""Build data/site_pages.js: what the overview, policy, landing and site pages say about complaints, rules and setbacks.

    python3 tools/noise_pages.py            write the file
    python3 tools/noise_pages.py --metrics  print every number the authored text can use

Reads the saved site models, data/complaint_sites.json, data/noise_limits.json, data/noise_mitigation.js and the
authored actions in research/datasets/noise-policy.json. Nothing is modeled here, and a complaint never changes a level.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noise_areas
import noise_data

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/site_pages.js"
PREFIX = "window.NOISE_PAGES = "
LEVELS = (45, 50, 55)

# Real places with a detailed model: display name, state, operator.
SITES = {
    "great-oak-aws-manassas": ("Great Oak, Manassas", "VA", "Amazon Web Services"),
    "markley-lowell-ma": ("Lowell", "MA", "Markley"),
    "digihost-north-tonawanda-ny": ("North Tonawanda", "NY", "Digihost (crypto mine)"),
    "aligned-west-jordan-ut": ("West Jordan", "UT", "Aligned"),
    "vantage-va2": ("Sterling", "VA", "Vantage"),
    "cyrusone-chandler-az": ("Brittany Heights, Chandler", "AZ", "CyrusOne"),
    "cyrusone-aurora-il": ("Aurora", "IL", "CyrusOne"),
    "dowagiac-mi": ("Dowagiac", "MI", "Hyperscale Data"),
    "marathon-granbury-tx": ("Granbury", "TX", "MARA (bitcoin mine)"),
    "xai-southaven-colonial-hills": ("Southaven", "MS", "xAI"),
    "us-bitcoin-niagara-falls-ny": ("Niagara Falls", "NY", "US Bitcoin (crypto mine)"),
    "compass-leesburg-va": ("Leesburg", "VA", "Compass"),
    "dataone-vineland": ("Vineland", "NJ", "DataOne"),
    "related-oracle-saline-mi": ("Saline Township", "MI", "Related Digital, Oracle"),
    "aws-new-carlisle-in": ("New Carlisle", "IN", "Amazon Web Services"),
    "aws-wilmington-oh": ("Wilmington", "OH", "Amazon Web Services"),
    "aws-salem-township-pa": ("Salem Township", "PA", "Amazon Web Services"),
    "stargate-abilene-tx": ("Abilene", "TX", "Crusoe, Oracle, OpenAI"),
    "martin-santa-clara-ca": ("Santa Clara", "CA", "Martin (proposed)"),
}

# Words neighbors or reporters used, matched in our summaries of the reports.
THEMES = [
    ("constant", "Constant, day and night", r"\b(constant|nonstop|round-the-clock|all-day|all hours|24-hour|day and night|continuously)\b"),
    ("tone", "A hum, whine or drone", r"\b(hum|humming|whine|dron\w*|buzz|high-pitched|screech|pitch)\b"),
    ("sleep", "At night or losing sleep", r"\b(night|sleep|awake|waking|1 a\.m|3 to 7 a\.m|early morning|after dark|late-night)\b"),
    ("vibration", "Vibration or low-frequency sound", r"\b(vibrat\w*|low-frequency)\b"),
]
SOURCES = {"cooling": "Cooling fans and chillers", "construction": "Construction", "generators": "Generators",
           "unspecified": "Not stated", "turbines": "Gas turbines"}
OUTCOMES = {"no": "Still unresolved", "partial": "Partly fixed", "yes": "Resolved", "unknown": "Not reported"}
# Night limits the source table keeps in its notes or its data center column: (level, what it applies to).
NIGHT = {"Henry County, VA": (50, "data centers"), "Divide County, ND": (45, "data centers"),
         "Saline Township, MI": (55, "one project, by court order"), "Columbia County (and state context), GA": (65, "one project's approval"),
         "City of Columbus (proposed Technology Overlay District; not Columbia County), GA": (55, "proposed")}
SHORT = {"City of Columbus (proposed Technology Overlay District; not Columbia County), GA": "Columbus, GA",
         "Columbia County (and state context), GA": "Columbia County, GA", "Moses Lake (Grant County), WA": "Moses Lake, WA"}
FIELDS = ("id", "site_name", "class", "evidence", "noise_source", "first_reported", "last_reported", "summary",
          "measured", "outcome", "resolved", "sources")


def peak(data, key):
    """Loudest modeled home, or the loudest of four points 150 m out where the model has no homes."""
    result = data["results"].get(key)
    if not result:
        return None
    if data["homes"]:
        return max(result["homes"])
    return max(r["dba"] for r in result["receivers"] if r["id"][1:] == "150")


def clear_at(data, key, limit):
    """Farthest side's first 20 m sample past the last one above the limit; None if still above at 2 km."""
    worst = 0
    for levels in data["results"][key]["profiles"].values():
        above = [i for i, v in enumerate(levels) if v > limit]
        if above and above[-1] == len(levels) - 1:
            return None
        worst = max(worst, data["profile_d"][above[-1] + 1] if above else 0)
    return worst


def site_rows(complaints):
    reports = {}
    for r in complaints["sites"]:
        if r["twin"]:
            reports.setdefault(r["twin"], []).append({k: r[k] for k in FIELDS})
    rows = []
    for tid, (place, state, operator) in SITES.items():
        data = noise_data.load(ROOT, tid)
        mode = data.get("default_mode") or data["modes"][0]["id"]
        base = mode + "|base"
        every = "+".join(m["id"] for m in data["mitigations"])
        cuts = {}
        for name, variant in [("quiet", "quiet"), ("night", "night"), ("wall", "wall"), ("berm", "berm"), ("veg", "veg"), ("all", every)]:
            level = peak(data, mode + "|" + variant)
            if level is not None:
                cuts[name] = round(peak(data, base) - level, 1)
        rows.append({
            "twin": tid, "place": place, "state": state, "operator": operator,
            "mode": "gas_turbine" if "turbine" in data["kinds"]["chiller"]["name"].lower() else mode,    # a plant modeled as its only source
            "mode_label": next(m["label"] for m in data["modes"] if m["id"] == mode),
            "top_150": max((r for r in data["results"][base]["receivers"] if r["id"][1:] == "150"), key=lambda r: r["dba"])["top"],
            "peak": peak(data, base), "homes": len(data["homes"]),
            "over": {str(l): sum(v > l for v in data["results"][base]["homes"]) for l in LEVELS} if data["homes"] else None,
            "clear_m": {str(l): clear_at(data, base, l) for l in LEVELS},
            "test": peak(data, "test|base"), "outage": peak(data, "outage|base"),
            "cuts": cuts, "reports": reports.get(tid, []),
        })
    return rows


def metrics(complaints, sites, limits):
    """Every number the pages quote, worked out from the data."""
    heard = [r for r in complaints["sites"] if r["class"] == "actual"]
    count = lambda f: sum(1 for r in heard if f(r))
    grid = [s for s in sites if s["mode"] == "grid"]
    homes = [s for s in grid if s["homes"]]
    m = {
        "heard": len(heard), "heard_states": len({r["state"] for r in heard}),
        "expected": complaints["summary"]["class"]["anticipatory"],
        "crypto": count(lambda r: r["facility_type"] == "crypto_mine"),
        "data_centers": count(lambda r: r["facility_type"] == "data_center"),
        "enforced": count(lambda r: "enforcement" in r["evidence"]),
        "lawsuits": count(lambda r: "lawsuit" in r["evidence"]),
        "campuses": complaints["summary"]["campuses_screened"],
        "near_homes": complaints["summary"]["near_homes"],
        "near_over_50": complaints["summary"]["near_homes_over_50"],
        "beside_homes": complaints["summary"]["beside_homes"],
        "sites": len(sites), "sites_reported": sum(any(r["class"] == "actual" for r in s["reports"]) for s in sites),
        "grid_sites": len(grid), "grid_homes": len(homes),
        "limits": len(limits), "limits_night": sum(l.get("night") is not None for l in limits),
    }
    m["niagara_peak"] = next(s["peak"] for s in sites if s["twin"] == "us-bitcoin-niagara-falls-ny")
    m["measured"] = count(lambda r: "measurement" in r["evidence"])
    m["cooling_top"] = sum(s["top_150"] in ("chiller", "drycooler") for s in grid)
    for source in SOURCES:
        m[source] = count(lambda r: source in r["noise_source"])
    for state in OUTCOMES:
        m["resolved_" + state] = count(lambda r: r["resolved"] == state)
    for key, _, pattern in THEMES:
        m["theme_" + key] = count(lambda r: re.search(pattern, r["summary"], re.I))
    for l in LEVELS:
        m["over_%d" % l] = sum(s["peak"] > l for s in homes)
        known = [s["clear_m"][str(l)] for s in grid]
        m["clear_%d_min" % l] = min(d for d in known if d is not None)
        m["clear_%d_max" % l] = max(d for d in known if d is not None)
        m["clear_%d_beyond" % l] = sum(d is None for d in known)
        for feet in (300, 500, 1000):      # would a flat setback of this many feet be enough on every side?
            m["short_%d_at_%d" % (feet, l)] = sum(d is None or d > feet * 0.3048 for d in known)
    for cut in ("quiet", "night", "wall", "berm", "veg", "all"):
        v = [s["cuts"][cut] for s in homes if cut in s["cuts"] and "quiet" in s["cuts"]]   # sites with the full set of options
        m["cut_%s_min" % cut], m["cut_%s_max" % cut], m["cut_%s_n" % cut] = min(v), max(v), len(v)
    fixed = [s["peak"] - s["cuts"]["all"] for s in homes if "all" in s["cuts"]]      # loudest home with every modeled fix
    m["fixed_n"] = len(fixed)
    for l in (40, 45, 50):
        m["fixed_%d" % l] = sum(round(v, 1) <= l for v in fixed)
    for case in ("test", "outage"):
        v = [round(s[case] - s["peak"], 1) for s in homes if s[case] is not None]
        m[case + "_rise_min"], m[case + "_rise_max"], m[case + "_rise_n"] = min(v), max(v), len(v)
    return m


def barriers():
    """Barrier types, and where each has been seen or reported at the modeled sites."""
    d = json.loads((ROOT / "research/datasets/barriers.json").read_text(encoding="utf-8"))
    where = {}
    for twin, site in d["sites"].items():
        for b in site["barriers"]:
            where.setdefault(b["type"], []).append({"twin": twin, "place": "%s, %s" % SITES[twin][:2], "name": b["name"], "h": b["h"], "basis": b["height_basis"],
                                                    "status": b["status"], "in_model": b["in_model"]})
    return [{**t, "seen": where.get(t["id"], [])} for t in d["types"]]


def build():
    complaints = json.loads((ROOT / "data/complaint_sites.json").read_text())
    limits = json.loads((ROOT / "data/noise_limits.json").read_text())
    options = (ROOT / "data/noise_mitigation.js").read_text()
    options = {o["id"]: o for o in json.loads(options.split("=", 1)[1].strip().rstrip(";"))["items"]}
    authored = json.loads((ROOT / "research/datasets/noise-policy.json").read_text())
    sites = site_rows(complaints)
    m = metrics(complaints, sites, limits["limits"])
    areas = noise_areas.build(sites)
    m["areas"] = len(areas["areas"])
    for v in ("add", "lower", "cap", "keep", "check", "state"):
        m["areas_" + v] = sum(a["verdict"] == v for a in areas["areas"])
    records = {r["id"]: r for r in complaints["sites"]}

    def fill(value):
        """Put the numbers into authored text; an unknown name raises KeyError."""
        if isinstance(value, str):
            return re.sub(r"\{(\w+)\}", lambda x: format(m[x[1]], ",") if isinstance(m[x[1]], int) else str(m[x[1]]), value)
        if isinstance(value, list):
            return [fill(v) for v in value]
        if isinstance(value, dict):
            return {k: fill(v) for k, v in value.items()}
        return value

    actions = fill(authored["actions"])
    for a in actions:
        a["cases"] = [{"id": i, "name": records[i]["site_name"], "place": ", ".join(filter(None, [records[i]["city"], records[i]["state"]])),
                       "url": next(x["url"] for x in records[i]["sources"] if x["status"] == "verified")} for i in a["cases"]]
    rules = fill(authored["setback_rules"])
    for r in rules:
        if r.get("option"):
            r.update(url=options[r["option"]]["url"], confidence=options[r["option"]]["confidence"])
    heard = [r for r in complaints["sites"] if r["class"] == "actual"]
    ids = lambda f: [r["id"] for r in heard if f(r)]
    groups = [
        {"title": "What neighbors describe", "bars": [(label, ids(lambda r: re.search(p, r["summary"], re.I))) for _, label, p in THEMES]},
        {"title": "Where the noise comes from", "bars": [(label, ids(lambda r: k in r["noise_source"])) for k, label in SOURCES.items()]},
        {"title": "Reported outcomes", "bars": [(label, ids(lambda r: r["resolved"] == k)) for k, label in OUTCOMES.items()]},
    ]
    great_oak = noise_data.load(ROOT, "great-oak-aws-manassas")["results"]["grid|base"]
    ladder = []
    for l in limits["limits"]:
        level, scope = NIGHT.get(l["place"], (l.get("night"), "homes"))
        ladder.append({**{k: l.get(k) for k in ("kind", "day", "metric", "note", "citation", "confidence", "url")},
                       "place": SHORT.get(l["place"], l["place"].replace(" (state rule)", "")), "night": level, "scope": scope})
    return {
        "updated": authored["updated"], "metrics": m, "sites": sites, "actions": actions, "setback_rules": rules,
        "groups": groups, "limits": ladder, "example": great_oak["steps"]["W150"],
        "heard": {r["id"]: {"name": r["site_name"], "place": ", ".join(filter(None, [r["city"], r["state"]])), "summary": r["summary"],
                            "url": (source := next((x for x in r["sources"] if x["status"] == "verified"), r["sources"][0]))["url"],
                            "publisher": source["publisher"], "twin": r["twin"]} for r in heard},
        "barriers": barriers(), "areas": areas, "reference_levels": limits["reference_levels"], "measurement_note": limits["measurement_note"],
    }


def text(data):
    return PREFIX + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--metrics", action="store_true")
    if p.parse_args().metrics:
        c = json.loads((ROOT / "data/complaint_sites.json").read_text())
        s = site_rows(c)
        for k, v in metrics(c, s, json.loads((ROOT / "data/noise_limits.json").read_text())["limits"]).items():
            print(k, v)
        for r in s:
            print(r["twin"], r["mode"], r["peak"], r["homes"], r["over"], r["clear_m"], r["test"], r["outage"], r["cuts"], len(r["reports"]))
    else:
        OUT.write_text(text(build()))
        print("wrote", OUT.relative_to(ROOT), OUT.stat().st_size, "bytes")
