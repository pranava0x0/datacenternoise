"""Copy home labels from a rebuilt twin scene into its noise results without rerunning the model.

Use after `realsite.py build` changes only labels (positions unchanged). Matches homes by x, z and keeps the results' home order.
Usage: python3 tools/relabel_homes.py <twin-id> [...]
"""
import json, os, re, sys

import noise_data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

for tw in sys.argv[1:]:
    T = json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", open(os.path.join(ROOT, "twins", tw, "out", "scene.js")).read(), re.S).group(1))
    lab = {(round(p[1]), round(p[3])): T["groups"][p[9]] for p in T["parts"] if p[9] >= 0 and "Home" in T["groups"][p[9]]}
    out = noise_data.load(ROOT, tw)
    n = 0
    for i, h in enumerate(out.get("homes", [])):
        new = lab.get((round(h["x"]), round(h["z"])))
        new = new and re.sub(r"^Home \d+", "Home %d" % (i + 1), new)    # keep numbering in the results' order
        if new and new != h["label"]:
            h["label"], n = new, n + 1
    noise_data.write(ROOT, tw, out)
    print("%s: %d of %d labels updated" % (tw, n, len(out.get("homes", []))))
