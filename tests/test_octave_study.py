"""Replay the fixed grid study without importing or running the propagation model."""
import ast
from collections import Counter
from itertools import combinations, product
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data

tree = ast.parse((ROOT / 'tools/noise.py').read_text())
weights = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
           if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
           and node.targets[0].id in ('AW', 'CW', 'BANDS')}
F = weights['BANDS']
PAGE = (ROOT / 'viz/noise.html').read_text()


def energy(db):
    return 10 ** (db / 10)


A, C = [[energy(x) for x in weights[key]] for key in ('AW', 'CW')]


def extremes(a, c, k):
    """Two linear constraints. Enumerate every two-band vertex in unweighted energy."""
    x, y = energy(a), energy(c)
    values = []
    for i, j in combinations(range(len(F)), 2):
        det = A[i] * C[j] - C[i] * A[j]
        p, q = (x * C[j] - y * A[j]) / det, (y * A[i] - x * C[i]) / det
        if min(p, q) >= 0:
            values.append({i: p, j: q}.get(k, 0))
    if not values:
        raise ValueError('Infeasible A/C pair')
    return min(values), max(values)


def upper_bound(a, c, k):
    """Independent exclusion certificate valid throughout the entire rounding box."""
    low, high = min(C[i]/A[i] for i in range(8)), max(C[i]/A[i] for i in range(8))
    return min((energy(c+.05) - low*energy(a-.05)) / (C[k] - low*A[k]),
               (high*energy(a+.05) - energy(c-.05)) / (high*A[k] - C[k]))


def cases():
    for tid in noise_data.studied(ROOT):
        raw = Path(noise_data.study_path(ROOT, tid)).read_text()
        data = json.loads(raw.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
        yield tid, data['results'].get('grid|base')


class OctaveTest(unittest.TestCase):
    def test_controls(self):
        self.assertEqual(F, [63, 125, 250, 500, 1000, 2000, 4000, 8000])
        for k in (1, 2):
            a, c = (60 + weights[key][k] for key in ('AW', 'CW'))
            lo, hi = extremes(a, c, k)
            self.assertEqual(lo, 0)
            self.assertAlmostEqual(hi, energy(60))
            self.assertGreater(upper_bound(a, c, k), hi)
        with self.assertRaises(ValueError):
            extremes(40, 70, 2)

    def test_grid_study(self):
        counts, missing = Counter(), set()
        for tid, case in cases():
            if case is None:
                missing.add(tid)
                continue
            counts['cases'] += 1
            rows = case['receivers']
            self.assertEqual(len(rows), 16)
            self.assertEqual({p['id'] for p in rows},
                             {s + str(d) for s in 'WENS' for d in (50, 150, 300, 600)})
            for p in rows:
                a, c = p['dba'], p['dbc']
                self.assertNotEqual(p['top'], 'none')
                self.assertTrue(math.isfinite(a) and math.isfinite(c))
                if tid == 'aws-new-carlisle-in' and p['id'] == 'W150':
                    self.assertEqual((a, c), (47.6, 54.7))
                    counts['example'] += 1
                if a >= 50:
                    continue
                self.assertLess(a + .05, 50)
                counts['eligible'] += 1
                for k, ref in [(1, 61), (2, 53)]:
                    counts[k, 'A alone'] += energy(a-.05) / A[k] > energy(ref)
                    corners = [extremes(a+x, c+y, k) for x, y in product((-.05, .05), repeat=2)]
                    # Convex combinations cover the whole box in energy coordinates.
                    self.assertTrue(all(low == 0 for low, _ in corners))
                    floor = min(high for _, high in corners)
                    cap = upper_bound(a, c, k)
                    self.assertGreaterEqual(cap + 1e-7, max(high for _, high in corners))
                    if floor > energy(ref):
                        counts[k, 'both'] += 1
                        counts[k, 'margin'] += floor >= energy(ref+1)
                        # The viewer actually flags the whole group at this distance.
                        for r in rows:
                            if r['id'][1:] == p['id'][1:]:
                                self.assertLess(r['dbc'] - r['dba'] + .1, 15)
                    else:
                        self.assertLess(cap, energy(ref))  # no unresolved rounding cases
        self.assertEqual(missing, {'dataone-vineland', 'xai-southaven-colonial-hills'})
        self.assertEqual((counts['cases'], counts['eligible'], counts['example']), (18, 159, 1))
        for k, expected in [(1, (54, 0, 0)), (2, (65, 27, 18))]:
            self.assertEqual(tuple(counts[k, key] for key in ('A alone', 'both', 'margin')), expected)
        for phrase in ['159 of 288', '27 of 159', 'including 18', '54 pairs', '65 could']:
            self.assertIn(phrase, PAGE)

    def test_viewer_sweep(self):
        # Evaluate the shipped handler. Read plotted positions before text rounding.
        js = PAGE.split('<script id="octave-example">')[1].split('</script>')[0]
        run = r"""
const fs = require('node:fs'), vm = require('node:vm');
const nodes = {}, el = id => nodes[id] ||= {value:'52', setAttribute(){}};
vm.runInNewContext(fs.readFileSync(0,'utf8'), {document:{getElementById:el}});
const slider = el('octave-level'), out = [];
for(let i=520; i<=540; i++) {
  slider.value = String(i/10); slider.oninput();
  const bars = el('octave-plot').innerHTML;
  out.push([el('octave-readout').innerHTML, [...bars.matchAll(/left:([\d.]+)%/g)].map(m=>+m[1]),
    [...bars.matchAll(/<b>([\d.]+) dB<\/b>/g)].map(m=>+m[1])]);
}
console.log(JSON.stringify(out));
"""
        rows = json.loads(subprocess.check_output(['node', '-e', run], input=js, text=True))
        self.assertEqual(len(rows), 21)
        for tenth, (status, positions, labels) in enumerate(rows, 520):
            self.assertIn('47.6 dBA · 54.7 dBC', status)
            self.assertIn('below' if tenth < 530 else 'above' if tenth > 530 else 'at the', status)
            self.assertEqual(len(positions), 3)
            self.assertTrue(all(0 <= x <= 100 for x in positions))
            levels = [40 + x*.16 for x in positions]
            self.assertEqual(labels, [round(x, 1) for x in levels])
            self.assertAlmostEqual(levels[1], tenth/10)
            for factors, target in [(A, 47.6), (C, 54.7)]:
                power = sum(energy(x)*factors[k] for x, k in zip(levels, (1, 2, 4)))
                self.assertAlmostEqual(10*math.log10(power), target, places=9)
