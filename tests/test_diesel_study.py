"""Independent aggregate replay from saved results. No scene load or point export."""
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data

SITES = {'aws-new-carlisle-in': 'New Carlisle', 'aws-salem-township-pa': 'Salem Township',
         'cyrusone-aurora-il': 'Aurora', 'cyrusone-chandler-az': 'Chandler',
         'great-oak-aws-manassas': 'Great Oak', 'vantage-va2': 'Vantage VA2'}
MODES = ('grid', 'outage')
OPTIONS = ('base', 'wall', 'quiet')


def replay_energy(grid, outage, quiet_grid, reduction, sign=0):
    """Outage with quiet non-diesel equipment, at central or extreme rounding inputs."""
    shift = 0.05 * sign
    diesel = 10 ** ((outage + shift) / 10) - 10 ** ((grid - shift) / 10)
    if diesel <= 0:
        raise ValueError('Cannot resolve the added energy for this pairing')
    return 10 * math.log10(10 ** ((quiet_grid + shift) / 10) + diesel * 10 ** (-reduction / 10))


def classify(grid, outage, quiet_grid, wall, margin):
    low = replay_energy(grid, outage, quiet_grid, 0, -1) - (wall + 0.05)
    high = replay_energy(grid, outage, quiet_grid, 0, 1) - (wall - 0.05)
    return 2 if low >= margin else 0 if high <= -margin else 1


def study_inputs():
    for tid in noise_data.studied(ROOT):
        raw = Path(noise_data.study_path(ROOT, tid)).read_text()
        data = json.loads(raw.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
        if data['homes'] and all(f'{m}|{v}' in data['results'] for m in MODES for v in OPTIONS):
            yield tid, data


# Only the six aggregate summaries go into the page. Inspect the actual
# handlers, displayed counts and segment sizes for every sample and margin.
RUN = r"""
const vm = require('node:vm'), fs = require('node:fs');
const nodes = {}, el = id => nodes[id] ||= {value:'0'};
vm.runInNewContext(fs.readFileSync(0,'utf8'), {document:{getElementById:el}});
const sites = el('diesel-sample'), margin = el('diesel-margin'), out = [];
for (const [i, label] of [...sites.innerHTML.matchAll(/<option [^>]+>([^<]+)</g)].entries()) {
  sites.value = String(i); sites.onchange();
  for (const m of ['0','1']) {
    margin.value = m; margin.onchange();
    const bars = el('diesel-bars').innerHTML;
    const counts = [...bars.matchAll(/<b>([0-9,]+)<\/b>/g)].map(x=>Number(x[1].replaceAll(',','')));
    const widths = [...bars.matchAll(/flex:(\d+)/g)].map(x=>Number(x[1]));
    out.push([label[1], Number(m), counts, widths, el('diesel-result').innerHTML]);
  }
}
console.log(JSON.stringify(out));
"""


class DieselStudy(unittest.TestCase):
    def test_synthetic_energy_controls(self):
        # Equal-energy sources. Quiet grid equipment removes 90% of its energy.
        total = 60 + 10 * math.log10(2)
        self.assertAlmostEqual(replay_energy(60, total, 50, 10), total - 10)
        self.assertAlmostEqual(replay_energy(60, total, 50, 0), 60 + 10 * math.log10(1.1))
        with self.assertRaises(ValueError):
            replay_energy(60, 60, 50, 0)
        exact = replay_energy(60, total, 50, 0)
        self.assertEqual(classify(60, total, 50, exact - 1, 1), 1)
        self.assertEqual(classify(60, total, 50, exact - 2, 1), 2)
        self.assertEqual(classify(60, total, 50, exact + 2, 1), 0)

    def test_matched_replay_and_display(self):
        groups = {}
        for tid, data in study_inputs():
            self.assertIn(tid, SITES)
            geo, results = data['geometry'], data['results']
            self.assertEqual(geo['base'], geo['quiet'])
            self.assertEqual(geo['base']['sources'], geo['wall']['sources'])
            for name, reduction in [('diesel', 10), ('chiller', 6), ('drycooler', 6), ('xfmr', 4)]:
                kind = data['kinds'][name]
                self.assertAlmostEqual(kind['std'] - kind['quiet'], reduction)
            self.assertEqual(data['kinds']['diesel']['parts'],
                             [[3.0, 'gen_cc', -3.0], [6.5, 'gen_cc', -3.0]])
            # Only the first three home proxies have a saved source breakdown.
            for v in OPTIONS:
                grid, outage = [results[f'{m}|{v}']['home_kinds'] for m in MODES]
                self.assertEqual((len(grid), len(outage)), (3, 3))
                for g, o in zip(grid, outage):
                    self.assertEqual(g, {k: x for k, x in o.items() if k != 'diesel'})
            for b, q in zip(results['outage|base']['home_kinds'], results['outage|quiet']['home_kinds']):
                self.assertAlmostEqual(b['diesel'] - q['diesel'], 10)
            arrays = [results[f'{m}|{v}']['homes'] for m in MODES for v in OPTIONS]
            for values in arrays:
                self.assertEqual(len(values), len(data['homes']))
                self.assertTrue(all(map(math.isfinite, values)))
            counts = [[0, 0, 0], [0, 0, 0]]
            for g, gw, gq, o, ow, oq in zip(*arrays):
                # A lower quiet result by >=3 dB is required even after rounding.
                self.assertGreaterEqual(min(gw - gq, ow - oq) - 0.1, 3)
                self.assertLessEqual(replay_energy(g, o, gq, 10, -1), oq + 0.05)
                self.assertGreaterEqual(replay_energy(g, o, gq, 10, 1), oq - 0.05)
                for bins, margin in zip(counts, (1, 3)):
                    bins[classify(g, o, gq, ow, margin)] += 1
            groups[SITES[tid]] = counts
        self.assertEqual(set(groups), set(SITES.values()))
        groups['All six sites'] = [[sum(site[j][i] for site in groups.values())
                                    for i in range(3)] for j in range(2)]
        self.assertEqual(groups['All six sites'], [[4, 796, 308], [0, 1108, 0]])
        page = (ROOT / 'viz/noise.html').read_text()
        js = page.split('<script id="diesel-comparison">')[1].split('</script>')[0]
        rows = json.loads(subprocess.check_output(['node', '-e', RUN], input=js, text=True))
        self.assertEqual({(s, m) for s, m, *_ in rows}, {(s, m) for s in groups for m in (0, 1)})
        for label, j, shown, bars, summary in rows:
            counts = groups[label][j]
            n = sum(counts)
            self.assertEqual(shown, [n, 0, 0] * 2 + counts)
            self.assertEqual(bars, shown)
            self.assertIn(f'{counts[2]:,} of {n:,}', summary)

    def test_weighted_wall_changes(self):
        deltas = {m: [] for m in MODES}
        for _, data in study_inputs():
            results = data['results']
            for v in OPTIONS:
                grid, outage = [{r['id']: r for r in results[f'{m}|{v}']['receivers']} for m in MODES]
                for key, receiver in grid.items():
                    sources = dict(outage[key]['by_kind'])
                    sources.pop('diesel')
                    self.assertEqual(receiver['by_kind'], sources)
            for m in MODES:
                base, wall = [{r['id']: r for r in results[f'{m}|{v}']['receivers']}
                              for v in ('base', 'wall')]
                for key in ('W150', 'E150', 'N150', 'S150'):
                    a, c = [round(10 * base[key][k]) - round(10 * wall[key][k])
                            for k in ('dba', 'dbc')]
                    deltas[m].append(a - c)
        for mode, expected in [('grid', (24, 3, 1, 0)), ('outage', (24, 4, 0, 3))]:
            diff = deltas[mode]
            # Four rounded fields put the conservative 1 dB cutoff at 12 tenths.
            self.assertEqual((len(diff), sum(v >= 10 for v in diff),
                              sum(v >= 12 for v in diff), sum(v < 0 for v in diff)), expected)
