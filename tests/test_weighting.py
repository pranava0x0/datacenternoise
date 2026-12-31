"""Cross-check the viewer against the original model's stored tenths, offline."""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data

# Execute the HTML's own comparison and rendering code in isolation.
JS = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const html = fs.readFileSync('viz/noise.html', 'utf8');
const nodes = {}, ctx = vm.createContext({$: key => nodes[key] ||= {}});
vm.runInContext(html.slice(html.indexOf('const weightSides ='), html.indexOf('function main()')), ctx);
const compare = ctx.weightComparison;
const points = (values) => values.map(([dba, dbc], i) => ({id:'WENS'[i]+'150', dba, dbc}));
const fixture = points([[53.6,68.6],[57,64],[45,64],[57,63]]);
let view = compare([...fixture].reverse(),150);
assert.equal(view.a.join(','), 'East,South');
assert.equal(view.c.join(','), 'West');
assert.equal(view.gap.join(','), 'North');
assert.equal(view.rows[0].gap, 150);
assert.equal(view.rows[2].gap, 190);
ctx.renderWeighting(fixture,150);
assert.match(nodes['weight-result'].innerHTML, /4\.6 dB/);
for (const invalid of [null, fixture.slice(1), [...fixture, fixture[0]],
                       ...[{dba:null},{dbc:Infinity},{dba:NaN},{top:'none'}].map(bad =>
                         [{...fixture[0], ...bad}, ...fixture.slice(1)])]) {
  assert.equal(compare(invalid,150),null);
  ctx.renderWeighting(invalid,150);
  assert.equal(nodes['weight-levels'].innerHTML,'');
}
for (const [c, flagged] of [[68.5,false],[68.6,true],[68.7,true]]) {
  const same = points(Array(4).fill([53.6,c]));
  ctx.renderWeighting(same,150);
  assert.equal(nodes['weight-result'].innerHTML.includes('Check spectrum'), flagged);
  assert.equal((nodes['weight-levels'].innerHTML.match(/class="high"/g)||[]).length,12);
}
const digest = require('node:crypto').createHash('sha256');
for (const id of JSON.parse(fs.readFileSync(0,'utf8'))) {
  const script = fs.readFileSync((fs.existsSync('research/study-data/noise-'+id+'.js') ? 'research/study-data' : 'data')+'/noise-'+id+'.js','utf8');
  const results = JSON.parse(script.slice(script.indexOf('=')+1).trim().slice(0,-1)).results;
  for (const r of Object.values(results)) for (const distance of [50,150,300,600]) {
    const v = compare(r.receivers,distance);
    const values = v.rows.map(p => [p.a, p.c, p.gap]);
    digest.update(JSON.stringify([values,v.a,v.c,v.gap])+'\n');
  }
}
console.log(digest.digest('hex'));
"""


class WeightingTest(unittest.TestCase):
    def test_octave_controls(self):
        # Read constants without importing the solver or loading any scenes.
        tree = ast.parse((ROOT / 'tools/noise.py').read_text())
        values = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
                  if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                  and n.targets[0].id in ('BANDS', 'CW', 'AW')}
        for freq, gap in [(1000, 0), (125, 15.9)]:
            i = values['BANDS'].index(freq)
            self.assertAlmostEqual(values['CW'][i] - values['AW'][i], gap)

    def test_every_point_and_leader_set(self):
        ids = noise_data.studied(ROOT)
        sides = ['West', 'East', 'North', 'South']
        digest = hashlib.sha256()
        counts = Counter()
        for tid in ids:
            script = Path(noise_data.study_path(ROOT, tid)).read_text()
            data = json.loads(script.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
            for result in data['results'].values():
                pts = {p['id']: p for p in result['receivers']}
                for d in (50, 150, 300, 600):
                    values = []
                    for side in sides:
                        point = pts[f'{side[0]}{d}']
                        a, c = (round(point[k] * 10) for k in ('dba','dbc'))
                        values.append([a, c, c - a])
                    leaders = [[s for s, v in zip(sides, col) if v == max(col)]
                               for col in zip(*values)]
                    line = json.dumps([values, *leaders], separators=(',', ':'))
                    digest.update((line + '\n').encode())
                    if d == 150:
                        a, c, gap = map(set, leaders)
                        counts['cases'] += 1
                        counts['split'] += a.isdisjoint(c)
                        counts['three'] += a.isdisjoint(c) and a.isdisjoint(gap) and c.isdisjoint(gap)
                        counts['first_misses_c'] += leaders[0][0] not in c
                        counts['any_marker'] += max(row[2] for row in values) >= 150
                        first = values[sides.index(leaders[0][0])]
                        counts['missed_marker'] += first[2] < 150 <= max(row[2] for row in values)
                        counts['max_loss'] = max(counts['max_loss'], max(row[1] for row in values) - first[1])
                        # Post hoc sensitivity: require separation in both directions.
                        best_a_on_c = max(v[0] for s, v in zip(sides, values) if s in c)
                        best_c_on_a = max(v[1] for s, v in zip(sides, values) if s in a)
                        counts['one_db_both'] += (max(v[0] for v in values) - best_a_on_c >= 10 and
                                                  max(v[1] for v in values) - best_c_on_a >= 10)
                        counts['a_ties'] += len(a) > 1
                        counts['c_ties'] += len(c) > 1
        self.assertEqual(counts, dict(cases=4904, split=661, three=257, first_misses_c=807,
                                      any_marker=774, missed_marker=524, max_loss=50,
                                      one_db_both=57, a_ties=283, c_ties=335))
        js = subprocess.check_output(['node', '-e', JS], cwd=ROOT, input=json.dumps(ids), text=True)
        self.assertEqual(js.strip(), digest.hexdigest())
