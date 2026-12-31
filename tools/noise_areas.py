"""What night and day limits to ask for in each place, worked out from who lives there and the rule in force.

    python3 tools/noise_areas.py        print every place with its recommendation

Inputs: research/datasets/noise-areas.json (rules and home density) and the saved site models. The steps are:
  1. Estimate the usual night sound from how many people live nearby (Federal Transit Administration, Table 4-17).
  2. Pick the limit for that kind of place from LIMITS. Quieter places get lower limits because new sound stands out more.
  3. Compare the rule in force with it.
The estimate is for streets away from highways. Every recommendation says to measure the real background first.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "research/datasets/noise-areas.json"
# Kind of place, estimated usual night sound up to, night limit, day limit.
LIMITS = [
    ("quiet", "Rural or small town", 35, 40, 45),
    ("suburb", "Suburb or town", 45, 45, 50),
    ("city", "Dense city", 99, 50, 55),
]


def usual(density, table):
    """Typical (day, night) sound where this many people live per square mile."""
    return next((day, night) for top, day, night in table if top is None or density <= top)


def kind_for(night):
    return next(row for row in LIMITS if night <= row[2])


def advise(area, table, power):
    """Add the estimate, the limits to ask for, the verdict and one sentence on why."""
    a = dict(area)
    a["slug"] = re.sub(r"[^a-z0-9]+", "-", (a["place"] + " " + a.get("source_level", "")).lower()).strip("-")
    if "density" in a:
        a["usual_day"], a["usual_night"] = usual(a["density"], table)
        kind = kind_for(a["usual_night"])
    else:
        kind = LIMITS[1]
    a["kind"], a["kind_label"], _, a["ask_night"], a["ask_day"] = kind
    night, day = a.get("compare", a.get("night")), a.get("day")
    ask = "%d at night and %d by day" % (a["ask_night"], a["ask_day"])
    s = a["status"]
    if s == "numeric" and night is not None:
        gap = night - a["ask_night"]
        if 1 < gap <= 5 and a["kind"] == "quiet" and night <= 45:
            a["verdict"], a["headline"] = "keep", "Keep %d, and ask for 40 if nights are very quiet" % night
            a["why"] = "This is among the lowest limits we found. Where the measured background is below 35, 45 can still stand out."
        elif gap > 1:
            sound = " To most people, 10 dB more sounds about twice as loud." if gap >= 10 else ""
            a["verdict"], a["headline"] = "lower", "Lower the limit to " + ask
            a["why"] = "The night limit works out %d dB above what we would ask for here.%s" % (gap, sound)
        elif day is not None and day > a["ask_day"] + 5:
            a["verdict"], a["headline"] = "lower", "Keep the night limit and lower the day limit to %d" % a["ask_day"]
            a["why"] = "The night limit is already as low as we would ask for. The day limit is %d dB higher than that." % (day - a["ask_day"])
        else:
            a["verdict"], a["headline"] = "keep", "Keep the limit"
            a["why"] = "The night limit is already about as low as we would ask for."
        if a["verdict"] == "keep" and not (a.get("low_freq") and a.get("tone")):
            missing = [w for k, w in (("tone", "tones"), ("low_freq", "low-frequency sound")) if not a.get(k)]
            a["why"] += " We found no limit for %s, so ask for that next." % " or ".join(missing)
    elif s in ("numeric", "bands"):
        a["verdict"], a["headline"] = "cap", "Add one overall limit: " + ask
        a["why"] = "The rule sets a separate number for each pitch range. One overall number is easier for neighbors to check."
    elif s == "relative":
        a["verdict"], a["headline"] = "cap", "Keep the rule and add a maximum: " + ask
        a["why"] = "The rule compares new sound with the sound already there. Without a maximum, the allowed level rises as an area gets louder."
    elif s == "words":
        a["verdict"], a["headline"] = "add", "Add a number: " + ask
        a["why"] = "The rule we found has no decibel limit for this kind of noise, so a violation is hard to prove."
    elif s == "none_found":
        a["verdict"], a["headline"] = "add", "Add a noise rule: " + ask
        a["why"] = "We found no noise rule that would cover a data center."
    elif s == "state_only":
        a["verdict"], a["headline"] = "state", "Ask the state for local power, then " + ask
        a["why"] = "The county cannot set its own limit. State law only presumes noise is unreasonable above %d dB." % a["night"]
    else:
        a["verdict"], a["headline"] = "check", "Check the current rule, then aim for " + ask
        a["why"] = "We could not open the local code, so we do not know what it says."
    if a["state"] in power and s != "state_only":
        a["power"], a["power_url"] = power[a["state"]]
    return a


def build(sites):
    """Every place with its advice. sites: rows from noise_pages.site_rows, for what the models say is reachable."""
    d = json.loads(RULES.read_text())
    peaks = {s["twin"]: s for s in sites}
    areas = [advise(a, d["background"]["rows"], d["power"]) for a in d["areas"]]
    for a in areas:
        a["models"] = [{"twin": t, "place": peaks[t]["place"], "now": peaks[t]["peak"], "homes": peaks[t]["homes"] > 0,
                        "best": round(peaks[t]["peak"] - peaks[t]["cuts"]["all"], 1) if "all" in peaks[t]["cuts"] else None} for t in a.get("twins", [])]
    return {"areas": areas, "limits": [{"id": k, "label": n, "night": x, "day": y} for k, n, _, x, y in LIMITS],
            "background": {k: d["background"][k] for k in ("source", "url")}}


if __name__ == "__main__":
    import noise_pages
    rows = noise_pages.site_rows(json.loads((ROOT / "data/complaint_sites.json").read_text()))
    for a in build(rows)["areas"]:
        print("%-46s %-7s now %s/%s  usual night %s  %s" % (a["place"], a["verdict"], a.get("day"), a.get("night"), a.get("usual_night"), a["headline"]))
