"""Replay the reference-only comparison against saved point levels, without a solver."""
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data

MEASURES = ['quiet', 'night', 'wall', 'berm', 'veg']
POINTS = [s+str(d) for s in 'WENS' for d in [50, 150, 300, 600]]

JS = r"""
const fs=require('node:fs'), assert=require('node:assert/strict');
const html=fs.readFileSync('viz/noise.html','utf8');
const {planStudy,shortlist}=Function(html.slice(html.indexOf('const planMeasures'),
  html.indexOf('function setupPlans'))+'return {planStudy,shortlist}')();
const output={};
global.window={};
for (const id of JSON.parse(process.argv[1])) {
  require('./data/noise-'+id+'.js');
  const n=window.NOISE, plans=planStudy(n);
  if(n.is_site) {assert.deepEqual(plans,[]);continue;}
  assert.equal(plans.length,25);
  const fronts=[];
  for(const skip of JSON.parse(process.argv[2])) for (const cap of [1,2,3]){
    const r=shortlist(plans,cap,skip);
    fronts.push([r.count,r.front.map(p=>p.id),r.gap,r.tolerance]);
  }
  output[id]={plans,fronts};
  // Change only this disposable in-memory copy.
  n.results['test|quiet+wall'].receivers.reverse();
  assert.deepEqual(planStudy(n),plans);
  n.results['test|quiet+wall'].receivers[0].dbc=NaN;
  assert.deepEqual(planStudy(n),[]);
}
const fake=['a','b'].map(id=>({id,parts:[id],grid:1,stress:0}));
assert.deepEqual(shortlist(fake,1,[]).front,fake);
console.log(JSON.stringify(output));
"""


class Tradeoffs(unittest.TestCase):
    def test_reference_frontiers(self):
        skips = [list(s) for n in range(6) for s in combinations(MEASURES, n)]
        actual = json.loads(subprocess.check_output(
            ['node', '-e', JS, json.dumps(noise_data.twins(ROOT)), json.dumps(skips)], cwd=ROOT))
        self.assertEqual(len(actual), 6)
        for tid, got in actual.items():
            raw = Path(noise_data.path(ROOT, tid)).read_text()
            data = json.loads(raw.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
            self.assertFalse(data['is_site'])
            results = data['results']
            pairs = {}
            for mode in ['grid', 'test']:
                for subset in skips:
                    if len(subset) > 3:
                        continue
                    key = '+'.join(subset) or 'base'
                    def levels(variant):
                        return {r['id']: (round(r['dba']*10), round(r['dbc']*10))
                                for r in results[mode+'|'+variant]['receivers']}
                    before, after = levels('base'), levels(key)
                    self.assertEqual(set(after), set(POINTS))
                    pairs[mode,key] = {p: tuple(a-b for a,b in zip(before[p],after[p])) for p in POINTS}

            expected = {}
            for subset in skips:
                if not 1 <= len(subset) <= 3:
                    continue
                key = '+'.join(subset)
                cases = [pairs[m, '+'.join(k for k in subset if k not in removed) or 'base']
                         for m, removed in product(['grid','test'], [(),('night',),('veg',),('night','veg')])]
                drops = {p:min(case[p][0] for case in cases) for p in POINTS}
                grid = min(a for a,c in pairs['grid',key].values())
                expected[key] = (grid, min(drops.values()), len(subset))
                row = next(r for r in got['plans'] if r['id']==key)
                self.assertEqual(row['drops'], drops)
                self.assertEqual((row['grid'],row['stress'],len(row['parts'])),expected[key])
                self.assertEqual(row['c'], min(c for case in cases for a,c in case.values()))
                w = row['weakest']
                self.assertEqual(pairs[w['mode'],w['variant']][w['p']][0], row['stress'])
                if 'quiet' in subset:
                    rest = '+'.join(subset[1:])
                    self.assertEqual(row['standard'],expected[rest][1] if rest else 0)

            order = [v['id'] for v in data['variants']]
            for (skip,cap),(count,front,gap,tolerance) in zip(product(skips,[1,2,3]),got['fronts']):
                pool = {k:(a,b,-size) for k,(a,b,size) in expected.items()
                        if size<=cap and set(k.split('+')).isdisjoint(skip)}
                self.assertEqual(len(pool),count)
                ordered = sorted((v[1] for v in pool.values()), reverse=True)
                if len(ordered)>1:
                    self.assertEqual(gap,ordered[0]-ordered[1])
                    if tolerance is not None:
                        self.assertGreater(tolerance,0)
                        self.assertAlmostEqual(ordered[0]/10-.1-tolerance,ordered[1]/10+.1+tolerance)
                    else:
                        self.assertLessEqual(gap,2)
                else:
                    self.assertEqual((gap,tolerance),(None,None))
                winners = [k for k,v in pool.items() if not any(
                    u!=v and all(x>=y for x,y in zip(u,v)) for u in pool.values())]
                winners.sort(key=lambda k: (-pool[k][1],-pool[k][0],-pool[k][2],order.index(k)))
                self.assertEqual(front,winners,(tid,skip,cap))
            self.assertEqual(len(got['fronts']),96)
            self.assertEqual(got['fronts'][1][1][0], 'quiet+wall')
            self.assertEqual(got['fronts'][4][1][0], 'wall+berm')
            if tid=='gb300-nvl72-hall':
                self.assertEqual(got['fronts'][1][2:],[13,.55])
                self.assertEqual(expected['quiet+night'],(80,55,2))
                self.assertEqual(expected['quiet+wall'],(73,73,2))
                self.assertEqual(expected['wall'][1],5)
