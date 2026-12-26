#!/usr/bin/env python3
"""Check a real-site noise model and list every assumption it rests on. Run it for every new or rebuilt site.

    python3 tools/site_check.py <twin> [...]      or      python3 tools/site_check.py all

Writes research/raw/sites/<twin>.md and prints one line per site. Exits non-zero if any check FAILS.

Order for a new site: realsite.py fetch, edit twins/<id>/site.json, realsite.py build, noise.py, screen_national.py,
then this. Fix every FAIL. Fix every WARN, or explain it in site.json "check_notes" ({"<check>": "why"}); the
explanation is printed in the report and the WARN shows as "explained".

Checks:
  results    data/noise-<id>.js exists and was computed from the current scene (same homes and cooling units)
  homes      each home's label distance matches its distance to the modelled building walls (5 m), none inside a
             building, nearest home not under 10 m; a site with no homes says why in its notes
  roof       every roof unit sits inside a building outline
  basis      every configuration row is marked known, reported, estimated or assumed; known and reported rows
             cite a source
  ordinance  the local limit is stated
  screen     the national footprint screen and this model agree within 6 dB, or the mismatch is explained
  measured   a measured level is marked as compared or not, with the reason
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realsite import in_poly, poly_dist      # noqa: E402  (same geometry as the model builder)
import noise_data                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASIS = ("known", "reported", "estimated", "assumed")    # known/reported need a source; estimated/assumed say how in the note


def scene(tw):
    t = open(os.path.join(ROOT, "twins", tw, "out", "scene.js")).read()
    return json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", t, re.S).group(1))


def check(tw):
    rows, out = [], []          # rows: (status, check, detail)
    add = lambda st, ck, msg: rows.append((st, ck, msg))
    H = os.path.join(ROOT, "twins", tw)
    S = json.load(open(os.path.join(H, "site.json")))
    if not noise_data.exists(ROOT, tw):
        add("FAIL", "results", "no data/noise-%s.js: run python3 tools/noise.py %s" % (tw, tw))
        return rows, S, None
    N = noise_data.load(ROOT, tw)
    T = scene(tw)
    # the results must come from this scene: same homes and same cooling units in the same places
    keys_ = [t["key"] for t in T["types"]]
    pos = lambda k: sorted((round(p[1]), round(p[3])) for p in T["parts"] if keys_[p[0]] == k)
    srcs = N.get("geometry", {}).get("base", {}).get("sources", {}).get("grid") or []
    src = sorted((round(x), round(z)) for k, x, z in srcs if k == "chiller")
    same_homes = pos("home") == sorted((round(h["x"]), round(h["z"])) for h in N.get("homes", []))
    # the model may cluster many small units into one source, so positions are compared only when counts match
    same_cool = len(src) == len(pos("chiller")) and all(min((abs(a[0] - b[0]) + abs(a[1] - b[1]) for b in pos("chiller")), default=99) < 6 for a in src)
    if not same_homes:
        add("FAIL", "results", "homes differ between the scene and the results: rerun python3 tools/noise.py %s" % tw)
    elif not src and pos("chiller") and "grid|base" in N.get("results", {}):
        add("FAIL", "results", "the scene has %d cooling units but the results have none: rerun python3 tools/noise.py %s" % (len(pos("chiller")), tw))
    elif not src and pos("chiller"):
        add("WARN", "results", "homes match; cooling units not compared (no normal-running case in the results)")
    elif not same_cool:
        add("FAIL", "results", "cooling units differ between the scene (%d) and the results (%d): rerun python3 tools/noise.py %s" % (len(pos("chiller")), len(src), tw))
    else:
        add("ok", "results", "results match the scene: %d homes, %d cooling units" % (len(pos("home")), len(src)))
    blds = [b["poly"] for b in S.get("buildings", []) if b.get("poly")]
    # homes: label distance against distance to the modelled walls
    homes = N.get("homes", [])
    if isinstance(N.get("site_note"), list):      # older builds stored list notes as a list
        N["site_note"] = " ".join(N["site_note"])
    if not homes:
        why = " ".join(S.get("notes", []) if isinstance(S.get("notes"), list) else [str(S.get("notes", ""))])
        add("ok" if "home" in (why + N.get("site_note", "")).lower() else "WARN", "homes",
            "no homes in the model" + ("" if "home" in (why + N.get("site_note", "")).lower() else "; say why in site.json notes"))
    else:
        bad, inside = [], []
        if not blds:
            add("WARN", "homes", "%d homes but no building outlines in site.json: distances unchecked" % len(homes))
        for h in homes if blds else []:
            m = re.search(r"(\d+) m from", h.get("label", ""))
            d = min(poly_dist((h["x"], h["z"]), P) for P in blds)
            if any(in_poly((h["x"], h["z"]), P) for P in blds):
                inside.append(h.get("label", "?"))
            elif m and abs(int(m.group(1)) - d) > 5:
                bad.append("%s (label %s m, walls %d m)" % (h["label"].split(" (")[0], m.group(1), d))
        near = min(min(poly_dist((h["x"], h["z"]), P) for P in blds) for h in homes) if blds else None
        if inside:
            add("FAIL", "homes", "%d home(s) inside a building outline: %s" % (len(inside), "; ".join(inside[:3])))
        if bad:
            add("FAIL", "homes", "%d label distance(s) off by more than 5 m: %s" % (len(bad), "; ".join(bad[:3])))
        if near is not None and near < 10:
            add("FAIL", "homes", "nearest home %.0f m from a wall: check it is a home" % near)
        if blds and not (inside or bad or near < 10):
            add("ok", "homes", "%d homes; nearest %.0f m from the walls; labels match" % (len(homes), near if near is not None else -1))
    # roof units inside an outline
    keys = [t["key"] for t in T["types"]]
    if "chiller" in keys and blds:
        ci = keys.index("chiller")
        roof = [p for p in T["parts"] if p[0] == ci and p[2] > 4]
        off = [p for p in roof if not any(in_poly((p[1], p[3]), P) for P in blds)]
        add("FAIL" if off else "ok", "roof", ("%d of %d roof units off every outline" % (len(off), len(roof))) if off else "%d roof units, all on a roof" % len(roof))
    # basis of every configuration row
    cfg = N.get("config", [])
    nob = [c["element"] for c in cfg if c.get("basis") not in BASIS]
    nosrc = [c["element"] for c in cfg if c.get("basis") in ("known", "reported") and not (c.get("url") or c.get("source"))]
    if nob or nosrc:
        add("FAIL", "basis", "; ".join(filter(None, ["no basis: " + ", ".join(nob) if nob else "", "known or reported without a source: " + ", ".join(nosrc) if nosrc else ""])))
    else:
        add("ok", "basis", "%d rows: " % len(cfg) + ", ".join("%d %s" % (sum(c["basis"] == b for c in cfg), b) for b in BASIS if any(c["basis"] == b for c in cfg)))
    hrow = next((c for c in cfg if c.get("element", "").lower() == "homes" and isinstance(c.get("count"), int)), None)
    if hrow and homes and hrow["count"] != len(homes) and "imagery" not in hrow.get("element", "").lower():
        add("WARN", "counts", "the inputs table says %d homes but the model has %d: update site.json config" % (hrow["count"], len(homes)))
    add("ok" if (N.get("ordinance") or {}).get("text") else "WARN", "ordinance", (N.get("ordinance") or {}).get("text") or "no local limit stated")
    # national screen against this model
    nat = os.path.join(ROOT, "data", "noise-national.json")
    row = next((c for c in json.load(open(nat)).get("checks", []) if c["twin"] == tw), None) if os.path.exists(nat) else None
    if not row:
        add("WARN", "screen", "not in data/noise-national.json checks: rerun tools/screen_national.py")
    elif row["screen_dba"] is None or row["full_model_dba"] is None:
        why = ("no campus within 150 m of the model centre (%s m)" % row["screen_campus_m"] if row["screen_dba"] is None and not row.get("screen_parcel_only")
               else "mapped only as a property line" if row.get("screen_parcel_only")
               else "no cooling-only (grid) case in the model")
        add("WARN", "screen", "not compared: " + why)
    else:
        if row.get("screen_own_nearest_m") is not None and homes and blds:
            mn = min(min(poly_dist((h["x"], h["z"]), P) for P in blds) for h in homes)
            add("ok", "home sets", "the model's nearest home is %.0f m from the walls; the screen's own nearest in OpenStreetMap is %d m (the screen is scored at the model's homes for this comparison)" % (mn, row["screen_own_nearest_m"]))
        g = row["screen_dba"] - row["full_model_dba"]
        add("WARN" if abs(g) > 6 else "ok", "screen", "screen %.1f vs model %.1f dB(A) (%+.1f)%s" % (row["screen_dba"], row["full_model_dba"], g, "; explain the gap" if abs(g) > 6 else ""))

    if row and row.get("measured"):
        compared = row.get("measured_dba") is not None and row.get("screen_dba") is not None
        said = any(w in str(row["measured"]) for w in ("not compared", "range", "none published"))   # the reason is in the text
        add("ok", "measured", str(row["measured"]) + ("; compared with the screen" if compared else ""))
        if not compared and not said:
            rows[-1] = ("WARN", "measured", str(row["measured"]) + "; not compared: say why in MEASURED (tools/screen_national.py)")
    why = S.get("check_notes", {})          # a WARN the author has looked at and explained stays visible, marked explained
    rows = [("explained", ck, msg + ". Explained: " + why[ck]) if st == "WARN" and why.get(ck) else (st, ck, msg) for st, ck, msg in rows]
    return rows, S, N


def report(tw, rows, S, N):
    L = ["# %s: model checks and assumptions" % (N or {}).get("title", tw), "",
         "Generated by tools/site_check.py. Rerun after any change to the site. Fix every FAIL; fix every WARN or explain it in twins/%s/site.json check_notes." % tw, "",
         "## Checks", "", "| Status | Check | Detail |", "|---|---|---|"]
    L += ["| %s | %s | %s |" % (st, ck, msg.replace("|", "/")) for st, ck, msg in rows]
    if N:
        L += ["", "## Every input and where it comes from", "", "| Element | Count | Sound level | Known or assumed | Note and source |", "|---|---|---|---|---|"]
        for c in N.get("config", []):
            src = ("[%s](%s)" % (c.get("source") or "source", c["url"])) if c.get("url") else ""
            L.append("| %s | %s | %s | %s | %s %s |" % (c["element"], c.get("count", ""), c.get("level", ""), c.get("basis", ""), (c.get("note") or "").replace("|", "/"), src))
        L += ["", "## Method inputs (the same for every site)", "", "| Input | Value | Source | Confidence |", "|---|---|---|---|"]
        L += ["| %s | %s | %s | %s |" % (p["item"], p["value"].replace("|", "/"), p["source"].replace("|", "/"), p["confidence"]) for p in N.get("provenance", [])]
        notes = S.get("notes")
        notes = [notes] if isinstance(notes, str) else (notes or [])
        L += ["", "## Site notes", "", N.get("site_note", "")] + ["- " + n for n in notes if n and n not in N.get("site_note", "")]
    os.makedirs(os.path.join(ROOT, "research", "raw", "sites"), exist_ok=True)
    open(os.path.join(ROOT, "research", "raw", "sites", tw + ".md"), "w").write("\n".join(L) + "\n")


def main():
    args = sys.argv[1:]
    if args == ["all"]:
        args = sorted(t for t in os.listdir(os.path.join(ROOT, "twins"))
                      if os.path.exists(os.path.join(ROOT, "twins", t, "site.json")))
    fails = 0
    for tw in args:
        try:
            rows, S, N = check(tw)
        except (OSError, KeyError, ValueError, TypeError, AttributeError) as e:      # one broken site must not stop the rest
            rows, S, N = [("FAIL", "check", "the check itself failed: %s: %s" % (type(e).__name__, e))], {}, None
        report(tw, rows, S, N)
        n = {k: sum(r[0] == k for r in rows) for k in ("FAIL", "WARN", "explained", "ok")}
        fails += n["FAIL"]
        print("%-32s %d FAIL  %d WARN  %d explained  %d ok   research/raw/sites/%s.md" % (tw, n["FAIL"], n["WARN"], n["explained"], n["ok"], tw))
        for st, ck, msg in rows:
            if st != "ok":
                print("    %s %s: %s" % (st, ck, msg))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
