#!/usr/bin/env python3
"""Why does the footprint screen need K = 68 when the full site models' unit sums give 72 to 75?

For each real site with a cooling model, recompute the loudest home in normal running (grid mode, as built) with
tools/noise.py's own functions three ways: as modelled, with no barriers (the buildings' own screening, walls,
berms), and with no barriers and no woodland. If screening and foliage explain the 6 to 7 dB gap, the second and
third columns rise by about that much.

    python3 tools/screening_test.py [twin ...]      prints a markdown table
"""
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITES = ["cyrusone-aurora-il", "cyrusone-chandler-az", "dowagiac-mi", "great-oak-aws-manassas", "vantage-va2"]


def one(twin):
    """Run inside a fresh interpreter: noise.py reads the twin from argv when it is imported."""
    sys.argv = ["noise.py", twin]
    spec = importlib.util.spec_from_file_location("noise", os.path.join(ROOT, "tools", "noise.py"))
    nz = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nz)
    barriers, veg, _ = nz.layout("base")
    srcs = nz.sources("grid", "base")
    out = {}
    for name, b, v in (("modelled", barriers, veg), ("no_barriers", [], veg), ("no_barriers_no_woods", [], [])):
        lv = [(nz.level(x, z, srcs, b, v)[0], lab) for x, z, lab in nz.HOMES]
        out[name] = max(lv)[0] if lv else None
    print(json.dumps(out))


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        one(sys.argv[2])
        return
    print("| Site | As modelled | No barriers | No barriers, no woodland | Gap explained |")
    print("|---|---|---|---|---|")
    for t in sys.argv[1:] or SITES:
        r = subprocess.run([sys.executable, __file__, "--one", t], capture_output=True, text=True, cwd=ROOT)
        try:
            d = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            last = ((r.stderr or r.stdout).strip().splitlines() or ["no output"])[-1]
            print("| %s | failed: %s | | | |" % (t, last.replace("|", "/")))
            continue
        a, b, c = d["modelled"], d["no_barriers"], d["no_barriers_no_woods"]
        if None in (a, b, c):
            print("| %s | n/a (no homes) | | | |" % t)
            continue
        print("| %s | %.1f | %.1f | %.1f | +%.1f dB |" % (t, a, b, c, c - a))


if __name__ == "__main__":
    main()
