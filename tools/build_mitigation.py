#!/usr/bin/env python3
"""Noise mitigation options for viz/noise.html, from research/raw/34-noise-mitigation-design.json.

    python3 tools/build_mitigation.py

Writes data/noise_mitigation.js (window.MITOPT). Each option keeps its source, quote, source type and confidence,
and says whether the noise model computes it (and as which mitigation) or only lists it.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = json.load(open(os.path.join(ROOT, "research", "raw", "34-noise-mitigation-design.json")))
IN_MODEL = {  # research id -> the model's mitigation id, or "setback" where the distance output covers it
    "N34-001": "wall", "N34-002": "wall", "N34-003": "berm", "N34-004": "berm", "N34-006": "berm",
    "N34-007": "veg", "N34-008": "veg", "N34-009": "setback", "N34-010": "setback", "N34-039": "setback",
    "N34-016": "quiet", "N34-018": "quiet", "N34-020": "quiet", "N34-021": "quiet", "N34-022": "quiet", "N34-024": "quiet", "N34-025": "quiet", "N34-034": "quiet",
    "N34-019": "night", "N34-023": "night", "N34-027": "night", "N34-029": "night", "N34-031": "night",
}
GROUP = {"site_layout": "Site layout", "land_design": "Land design", "equipment": "Equipment", "cooling": "Cooling",
         "operations": "Operations", "ordinance": "Rules that require it", "equipment-level": "Source data"}
out = []
for i in D["items"]:
    if i["category"] == "equipment-level":
        continue                                            # source levels, not mitigations; kept in the research file
    out.append(dict(id=i["id"], group=GROUP.get(i["category"], i["category"]), name=i["name"], effect=i["effect_db"], conditions=i.get("conditions", ""),
                    applies=i.get("applies_to", []), url=i["url"], source=i["source"], quote=i.get("quote", ""), type=i["source_type"],
                    confidence=i["confidence"], model=IN_MODEL.get(i["id"], "")))
order = list(GROUP.values())
out.sort(key=lambda x: (order.index(x["group"]) if x["group"] in order else 99, x["id"]))
p = os.path.join(ROOT, "data", "noise_mitigation.js")
open(p, "w").write("window.MITOPT = " + json.dumps(dict(items=out, gaps=D.get("gaps", [])), separators=(",", ":")) + ";\n")
print("wrote %s: %d options, %d in the model" % (p, len(out), sum(1 for x in out if x["model"])))
