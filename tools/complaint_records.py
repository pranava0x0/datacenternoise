#!/usr/bin/env python3
"""Schema and checks for the nationwide data center noise complaint inventory. Standard library only.

    python3 tools/complaint_records.py check <file.jsonl|file.json> [...]
    python3 tools/complaint_records.py merge <records.jsonl ...> --coverage <coverage.jsonl ...>

`merge` writes research/datasets/noise-complaints.json. It refuses invalid records and duplicate ids.

class decides what a record may be used for:
  actual        someone reported noise they experienced, or an agency found it, from an identified site that was
                operating, testing or under construction at the time
  anticipatory  objection to the expected noise of an identified site that was not yet built
  general       noise objection not tied to one identified site (countywide testimony, ordinance debates)
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "research", "datasets", "noise-complaints.json")
STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
             "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
CLASSES = ("actual", "anticipatory", "general")
FACILITY = ("data_center", "crypto_mine")
STATUS = ("operating", "construction", "proposed", "closed", "unknown")
EVIDENCE = ("enforcement", "measurement", "lawsuit", "official_complaint", "petition", "resident_report")
NOISE = ("cooling", "generators", "turbines", "transformers", "construction", "unspecified")
RESOLVED = ("yes", "partial", "no", "unknown")
PRECISION = ("site", "street", "city")
FIELDS = ("id", "state", "city", "county", "site_name", "operator", "facility_type", "site_status", "class", "evidence",
          "noise_source", "first_reported", "last_reported", "summary", "measured", "outcome", "resolved", "lat", "lon",
          "location_precision", "location_source", "sources")
DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
PRIVATE = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b|/Users/|/home/")


def problems(r):
    """Every reason a record is not usable; an empty list means it is."""
    bad = [f"missing field {f}" for f in FIELDS if f not in r] + [f"unknown field {f}" for f in r if f not in FIELDS]
    if bad:
        return bad
    if not re.fullmatch(r"[a-z]{2}(-[a-z0-9]+)+", str(r["id"])) or r["id"][:2].upper() != r["state"]:
        bad.append("id must be <state>-<slug>")
    for f, allowed in (("state", STATES), ("class", CLASSES), ("facility_type", FACILITY), ("site_status", STATUS), ("resolved", RESOLVED)):
        if r[f] not in allowed:
            bad.append(f"{f}={r[f]!r}")
    for f, allowed in (("evidence", EVIDENCE), ("noise_source", NOISE)):
        if not isinstance(r[f], list) or not r[f] or any(x not in allowed for x in r[f]):
            bad.append(f"{f}={r[f]!r}")
    for f in ("first_reported", "last_reported"):
        if r[f] is not None and not DATE.match(str(r[f])):
            bad.append(f"{f}={r[f]!r}")
    if r["first_reported"] and r["last_reported"] and r["last_reported"][:4] < r["first_reported"][:4]:
        bad.append("last_reported before first_reported")
    if r["class"] in ("actual", "anticipatory") and not (r["site_name"] or r["operator"]):
        bad.append(f"{r['class']} needs an identified site")
    if r["class"] == "actual" and r["site_status"] in ("proposed", "unknown"):
        bad.append("actual needs a site that was operating, under construction or closed")
    if r["class"] == "anticipatory" and "measurement" in r["evidence"]:
        bad.append("an unbuilt site has no measured complaint")
    if (r["lat"] is None) != (r["lon"] is None) or (r["lat"] is None) != (r["location_precision"] is None):
        bad.append("lat, lon and location_precision go together")
    elif r["lat"] is not None:
        if not (18 <= r["lat"] <= 72 and -180 <= r["lon"] <= -66):
            bad.append("coordinates outside the US")
        if r["location_precision"] not in PRECISION:
            bad.append(f"location_precision={r['location_precision']!r}")
        if not r["location_source"]:
            bad.append("coordinates need location_source")
    if not str(r["summary"] or "").strip():
        bad.append("empty summary")
    if not r["sources"]:
        bad.append("no sources")
    for s in r["sources"]:
        if set(s) != {"url", "publisher", "date", "quote", "status"}:
            bad.append("source fields must be url, publisher, date, quote, status")
            continue
        if not str(s["url"]).startswith("http"):
            bad.append(f"source url {s['url']!r}")
        if s["status"] not in ("verified", "snippet-only"):
            bad.append(f"source status {s['status']!r}")
        if s["status"] == "verified" and not s["quote"]:
            bad.append("a verified source needs the quote read on the page")
        if s["quote"] and len(s["quote"].split()) > 14:
            bad.append(f"quote over 14 words: {s['quote'][:50]!r}")
        if s["date"] is not None and not DATE.match(str(s["date"])):
            bad.append(f"source date {s['date']!r}")
    if PRIVATE.search(json.dumps({k: v for k, v in r.items() if k != "sources"})):
        bad.append("contact detail or local path in the record")
    return bad


def read(path):
    text = open(path, encoding="utf-8").read()
    if path.endswith(".jsonl"):
        return [json.loads(x) for x in text.splitlines() if x.strip()]
    d = json.loads(text)
    return d["records"] if isinstance(d, dict) else d


def check(paths):
    seen, n = {}, 0
    for p in paths:
        for r in read(p):
            bad = problems(r)
            if r.get("id") in seen:
                bad.append("duplicate id")
            seen[r.get("id")] = r
            for b in bad:
                n += 1
                print(f"{r.get('id')}: {b}")
    print(f"{len(seen)} records, {n} problems")
    return n


def merge(paths, coverage):
    if check(paths):
        sys.exit("fix the problems first")
    records = sorted((r for p in paths for r in read(p)), key=lambda r: r["id"])
    cov = {c["state"]: c for p in coverage for c in read(p)}
    missing = STATES - set(cov)
    if missing:
        sys.exit("no search log for: " + ", ".join(sorted(missing)))
    for s, c in cov.items():
        c["records"] = sum(r["state"] == s for r in records)
    json.dump({"schema_version": 1, "updated": datetime.date.today().isoformat(),
               "note": "Published reports of data center and crypto mine noise complaints. Absence of a record means the "
                       "logged searches found none, not that no complaint exists. A complaint is a report, not a measured violation.",
               "coverage": [cov[s] for s in sorted(cov)], "records": records}, open(OUT, "w"), indent=1, ensure_ascii=False)
    open(OUT, "a").write("\n")
    print("wrote", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["check"] and a[1:]:
        sys.exit(1 if check(a[1:]) else 0)
    if a[:1] == ["merge"] and "--coverage" in a:
        i = a.index("--coverage")
        merge(a[1:i], a[i + 1:])
    else:
        sys.exit(__doc__)
