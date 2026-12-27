"""Verify the offline search labels against pinned public geography (no solver).
Use --print to emit just the JS declaration. No files are written.
"""
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CENSUS = 'https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/'


def fetch(url, cap, digest):
    blob = subprocess.check_output(['curl', '-fsS', '--max-filesize', str(cap), '--max-time', '30', url])
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError('Source changed: ' + url)
    return blob


def gazetteer(kind, cap, digest):
    name = '2025_Gaz_' + kind + '_national'
    blob = fetch(CENSUS + name + '.zip', cap, digest)
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        return list(csv.DictReader(archive.read(name + '.txt').decode().splitlines(), delimiter='|'))


def county_rings(atlas):
    sx, sy = atlas['transform']['scale']
    tx, ty = atlas['transform']['translate']
    lines = []
    for arc in atlas['arcs']:
        x = y = 0
        line = []
        for dx, dy in arc:
            x += dx
            y += dy
            line.append((tx + sx*x, ty + sy*y))
        lines.append(line)
    for feature in atlas['objects']['counties']['geometries']:
        parts = feature['arcs']
        for polygon in parts if feature['type'] == 'MultiPolygon' else [parts]:
            rings = [[point for i in ring for point in (lines[i] if i >= 0 else reversed(lines[~i]))]
                     for ring in polygon]
            xs, ys = zip(*rings[0])
            yield min(xs), max(xs), min(ys), max(ys), feature['id'], feature['properties']['name'], rings


def inside(lon, lat, rings):
    hits = 0
    for ring in rings:
        for (x, y), (u, v) in zip(ring, ring[1:]):
            if (y > lat) != (v > lat) and lon < x + (lat-y)*(u-x)/(v-y):
                hits += 1
    return hits % 2


def build():
    atlas = json.loads(fetch('https://cdn.jsdelivr.net/npm/us-atlas@3.0.1/counties-10m.json',
                             1000000, '145aaf5d1433352a6a1d8e86b5f149c7c653f9171baf14aaf75ee66575def1b0'))
    rings = list(county_rings(atlas))
    counties = gazetteer('counties', 160000, '4c90d0f805779923b5958ab13d0c1e9b99fe4932b786bfcf75dd739bb2dcb4ea')
    states = {r['GEOID'][:2]: r['USPS'] for r in counties}
    names = {r['GEOID']: r['NAME'] for r in counties}
    places = gazetteer('place', 1300000, '49644173a453469d9bd77fb7a493b027f87567e209edaf2078aac7543ac2ee29')
    by_state = {}
    for p in places:
        name = re.sub(r' (CDP|town|village|city|borough|municipality)$', '', p['NAME'])
        by_state.setdefault(p['USPS'], []).append((float(p['INTPTLONG']), float(p['INTPTLAT']), name))
    result = {}
    for r in json.loads((ROOT / 'data/noise-national.json').read_text())['campuses']:
        x, y = r['lon'], r['lat']
        hits = [(code, name) for l, h, b, t, code, name, poly in rings
                if l <= x <= h and b <= y <= t and inside(x, y, poly)]
        if len(hits) != 1:
            continue  # Do not invent a county for an offshore or ambiguous point.
        code, fallback = hits[0]
        state = states[code[:2]]
        near = sorted((math.hypot((u-x)*math.cos(math.radians(y)), v-y)*111.195, name)
                      for u, v, name in by_state[state] if abs(v-y) < 0.2)
        result[r['osm'][0]] = [state, names.get(code, fallback + ' County'),
                               *[n for km, n in near[:3] if km <= 20]]
    return result


if __name__ == '__main__':
    labels = build()
    line = '  const campusPlaces = ' + json.dumps(labels, separators=(',', ':')) + ';'
    if sys.argv[1:] == ['--print']:
        print(line)
    elif line not in (ROOT / 'viz/results-layout.js').read_text().splitlines():
        sys.exit('Search labels differ from pinned geography')
    else:
        print(len(labels), 'campus labels verified')
