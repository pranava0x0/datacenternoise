#!/usr/bin/env python3
"""Helpers for researching noise complaints. Standard library plus curl.

    python3 tools/complaint_search.py queries VA [...]     the search phrases every state gets, for the coverage log
    python3 tools/complaint_search.py quotes <url> [...]   sentences on each page that mention noise, to quote from
    python3 tools/complaint_search.py locate "<text>"      screened campuses whose name or operator matches
    python3 tools/complaint_search.py verify <records>     re-read every quoted page and check the quote is on it
    python3 tools/complaint_search.py place <records.jsonl> <gazetteer.txt> [...]   town centroids for sites with no coordinates

`verify` prints FOUND / MISSING / UNREADABLE per quote. Fix or drop MISSING ones; UNREADABLE means the site refused curl, so
read it another way or mark it snippet-only. `place` rewrites the file; the gazetteers are the Census "places" and "county
subdivisions" text files. A town centroid only puts a dot on the map: it is never matched to a building or modeled.

`quotes` reads pages as data and prints them; it never follows links or runs anything on the page. A blocked or paywalled
page prints FAILED: record that source as snippet-only rather than working around the block.
"""
import concurrent.futures
import html
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = dict(zip(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
    "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Washington DC|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|"
    "Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|"
    "North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington state|"
    "West Virginia|Wisconsin|Wyoming".split("|")))
NOISY = re.compile(r"\b(nois\w*|hum(ming|s)?|decibels?|dBA?|loud\w*|buzz\w*|drone|droning|roar\w*|whir\w*)\b", re.I)


def queries(state):
    n = NAMES[state]
    return [f"{n} data center noise complaint residents", f"{n} data center hum neighbors generators cooling fans",
            f"{n} bitcoin mine noise complaint neighbors", f"{n} data center noise violation OR lawsuit OR decibel"]


def page_text(raw):
    raw = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)</(p|div|li|h\d|td|br|blockquote)>|<br\s*/?>", "\n", raw)
    return html.unescape(re.sub(r"(?s)<[^>]+>", " ", raw))


def noisy(text, limit=14):
    out = []
    for s in re.split(r"(?<=[.!?”\"])\s+|\n+", text):
        s = re.sub(r"\s+", " ", s).strip()
        if 25 <= len(s) <= 420 and NOISY.search(s) and s not in out:
            out.append(s)
    return out[:limit]


def fetch(url):
    r = subprocess.run(["curl", "-sSL", "--proto", "=http,https", "--max-time", "25", "--max-filesize", "6000000", "-A", "Mozilla/5.0 (compatible; dc-noise-screen/1.0)", "--", url],
                       capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def quotes(url):
    if not re.match(r"https?://", url):
        return url, None, ["not a web address"]
    raw = fetch(url)
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
    date = re.search(r"(?:datePublished|article:published_time)\W+(?:content\W+)?(\d{4}-\d{2}-\d{2})", raw)
    return url, "%s | %s" % (html.unescape(title.group(1)).strip()[:110] if title else "no title", date.group(1) if date else "no date"), noisy(page_text(raw))


def locate(text):
    camps = json.load(open(os.path.join(ROOT, "data", "noise-national.json")))
    words = text.lower().split()
    for c in camps["campuses"] + camps["points_only"]:
        if all(w in f"{c.get('name')} {c.get('operator')}".lower() for w in words):
            print(c["lat"], c["lon"], c.get("name"), "|", c.get("operator"), "|", (c.get("osm") or [c.get("id")])[0])


def plain(text):
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"['’‘]", "", html.unescape(text).lower())).strip()


def read_records(path):
    text = open(path, encoding="utf-8").read()
    return json.loads(text)["records"] if path.endswith(".json") else [json.loads(x) for x in text.splitlines() if x.strip()]


def verify(paths):
    """The quote must be on the page, ignoring case, punctuation and markup. A short page is a block or consent screen."""
    todo = {}
    for p in paths:
        for r in read_records(p):
            for src in r["sources"]:
                if src["quote"]:
                    todo.setdefault(src["url"], []).append((r["id"], src["quote"]))

    def one(item):
        url, wanted = item
        raw = fetch(url)
        joined, spaced = plain(re.sub(r"(?s)<[^>]+>", "", raw)), plain(page_text(raw))
        for rid, q in wanted:
            hit = plain(q) in spaced or plain(q) in joined
            yield ("FOUND" if hit else "UNREADABLE" if len(spaced) < 1500 or raw.startswith("%PDF") else "MISSING"), rid, q, url

    with concurrent.futures.ThreadPoolExecutor(12) as ex:
        rows = [x for group in ex.map(lambda i: list(one(i)), todo.items()) for x in group]
    for kind in ("MISSING", "UNREADABLE"):
        for row in rows:
            if row[0] == kind:
                print(*row, sep=" | ")
    print({k: sum(x[0] == k for x in rows) for k in ("FOUND", "MISSING", "UNREADABLE")})


def place(path, gazetteers):
    names = {}
    for g in gazetteers:
        for line in open(g, encoding="utf-8").read().splitlines()[1:]:
            f = [x.strip() for x in line.split("\t")]
            name = re.sub(r"\s+(city \(balance\)|city|town|village|borough|CDP|township|charter township|municipality|CCD)$", "", f[3])
            names.setdefault((f[0], name.lower()), (float(f[-2]), float(f[-1])))
    records = read_records(path)
    for r in records:
        if r["lat"] is None and r["class"] != "general":
            hit = names.get((r["state"], re.sub(r"\s*\(.*|\s+township$", "", r["city"] or "", flags=re.I).lower()))
            if hit:
                r.update(lat=round(hit[0], 5), lon=round(hit[1], 5), location_precision="city", location_source="US Census Bureau 2024 gazetteer, town centroid")
            else:
                print("no centroid:", r["id"], "|", r["city"])
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in records)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["queries"] and a[1:]:
        for st in a[1:]:
            print(st, *queries(st.upper()), sep="\n  ")
    elif a[:1] == ["quotes"] and a[1:]:
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            for u, head, qs in ex.map(quotes, a[1:]):
                print("\n##", u, "\n  ", head or "", *(["\n  - " + q for q in qs] or ["\n   FAILED: nothing readable"]), sep="")
    elif a[:1] == ["locate"] and a[1:]:
        locate(" ".join(a[1:]))
    elif a[:1] == ["verify"] and a[1:]:
        verify(a[1:])
    elif a[:1] == ["place"] and a[2:]:
        place(a[1], a[2:])
    else:
        sys.exit(__doc__)
