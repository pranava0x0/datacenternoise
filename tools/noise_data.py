"""Noise results live in one file per twin, data/noise-<id>.js (window.NOISE = {...};), which
viz/noise.html loads from disk. Tools read and write that file through here; there is no .json copy."""
import json
import os

PREFIX = "window.NOISE = "
NOT_TWINS = ("national", "cases")          # data/noise-national.js and noise-cases.js are other datasets


def path(root, tid):
    return os.path.join(str(root), "data", "noise-%s.js" % tid)


def read(p):
    text = open(p, encoding="utf-8").read()
    if not text.startswith(PREFIX):
        raise ValueError("%s does not start with %r" % (p, PREFIX))
    return json.loads(text[len(PREFIX):].rstrip().rstrip(";"))


def load(root, tid):
    return read(path(root, tid))


def exists(root, tid):
    return os.path.exists(path(root, tid))


def write(root, tid, data):
    with open(path(root, tid), "w", encoding="utf-8") as f:
        f.write(PREFIX + json.dumps(data, separators=(",", ":")) + ";\n")


def twins(root):
    """Ids of the twins that have noise results."""
    d = os.path.join(str(root), "data")
    return sorted(f[6:-3] for f in os.listdir(d)
                  if f.startswith("noise-") and f.endswith(".js") and f[6:-3] not in NOT_TWINS)
