"""Compare the shipped viewer's paths and proxy matches to an independent offline replay."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data

JS = r"""
const fs = require('node:fs'), assert = require('node:assert/strict');
const html = fs.readFileSync('viz/noise.html','utf8');
const defs = html.slice(html.indexOf('function nearestHome('), html.indexOf('function main()'));
const {nearestHome, homeScreen, profileScan, sampleSetback} =
  Function(defs + 'return {nearestHome, homeScreen, profileScan, sampleSetback}')();
const distances = [0,20,40,60,80];
for (const [values, first, rise, last, next] of [
  [[51,50,50,50,50],1,-1,0,20],
  [[50,49,48,47,46],0,-1,-1,0],
  [[51,52,53,54,55],-1,-1,4,Infinity],
  [[50,51,49,51,50],0,1,3,80],
  [[52,50,51,50,51],1,2,4,Infinity]
]) {
  const q = profileScan(values,50);
  assert.deepEqual([q.firstLow,q.rise,q.lastHigh,sampleSetback(values,distances,50)],
                   [first,rise,last,next]);
}
for(const bad of [[],null,[1,2],[51,null,50,49,48],[51,50,Infinity,40,39]])
  assert.equal(sampleSetback(bad,distances,50),null);
assert.equal(profileScan([49,50],50).largestStep,10);
assert.equal(profileScan([48.9,50],50).largestStep,11);
const site={site:{fence:[0,0,10,10]}, profile_d:distances, homes:[{x:-20,z:2},{x:30,z:4}]};
const result={homes:[55,44],profiles:{W:[55,52,51,50,49]},
  receivers:[...'WENS'].map((s,i)=>({id:s+'150',dba:45+i,dbc:52+i}))};
const match = () => homeScreen(nearestHome(site.homes,site.site.fence),site,result);
assert.deepEqual(match(),{position:'side',home:55,low:45,high:48,fixed:45,bracket:[52]});
site.homes=[{x:-81,z:5}];
assert.equal(match().bracket,undefined);
site.homes=[{x:-3,z:-4}];
assert.equal(match().position,'corner');
assert.equal(match().fixed,undefined);
site.homes=[{x:3,z:4}];
assert.equal(match().position,'inside');
result.homes=[];
assert.equal(match(),null);
const hash = require('node:crypto').createHash('sha256');
for(const id of JSON.parse(fs.readFileSync(0,'utf8'))) {
  const text = fs.readFileSync((fs.existsSync('research/study-data/noise-'+id+'.js') ? 'research/study-data' : 'data')+'/noise-'+id+'.js','utf8');
  const data = JSON.parse(text.slice(text.indexOf('=')+1).trim().slice(0,-1));
  const nearest = nearestHome(data.homes,data.site.fence);
  for(const r of Object.values(data.results)) {
    for(const side of 'WENS') {
      const row = r.profiles[side], q = profileScan(row,50);
      const d = sampleSetback(row,data.profile_d,50);
      hash.update(JSON.stringify([q.firstLow,q.rise,q.lastHigh,q.largestStep,d===Infinity?-1:d])+'\n');
    }
    const h = homeScreen(nearest,data,r);
    const values = h && [h.home,h.low,h.high,h.fixed,...(h.bracket||[])];
    hash.update(JSON.stringify(h && [h.position,...values.map(v=>v==null?null:Math.round(v*10))])+'\n');
  }
}
console.log(hash.digest('hex'));
"""


def nearest(data):
    west, south, east, north = data['site']['fence']
    candidates = []
    for i, h in enumerate(data['homes']):
        dx = h['x'] - min(east, max(west, h['x']))
        dz = h['z'] - min(north, max(south, h['z']))
        side = ('W' if dx < 0 else 'E' if dx > 0 else '') + ('S' if dz < 0 else 'N' if dz > 0 else '')
        candidates.append((math.hypot(dx, dz), i, side))
    return min(candidates, default=None)


def compare(point, result):
    if point is None:
        return None
    d, i, side = point
    home = round(10 * result['homes'][i])
    fixed = {p['id'][0]: round(10*p['dba']) for p in result['receivers'] if p['id'][1:] == '150'}
    position = ['inside', 'side', 'corner'][len(side)]
    bracket = []
    if position == 'side' and d <= 2000:
        bracket = [round(10*result['profiles'][side][j])
                   for j in sorted({math.floor(d/20), math.ceil(d/20)})]
    return [position, home, min(fixed.values()), max(fixed.values()), fixed.get(side), *bracket]


class ProfileStudy(unittest.TestCase):
    def test_all_profiles_and_nearest(self):
        ids = noise_data.studied(ROOT)
        h = hashlib.sha256()
        counts = [Counter(), Counter()]
        homes = Counter()

        def record(values):
            h.update((json.dumps(values, separators=(',', ':')) + '\n').encode())

        for tid in ids:
            raw = Path(noise_data.study_path(ROOT, tid)).read_text()
            data = json.loads(raw.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
            self.assertEqual(data['profile_d'], list(range(0, 2001, 20)))
            point = nearest(data)
            for key, result in data['results'].items():
                grid = key == 'grid|base'
                fixed_levels = {p['id']: p['dba'] for p in result['receivers']}
                for side in 'WENS':
                    row = result['profiles'][side]
                    self.assertEqual(len(row), 101)
                    for distance in (300, 600):
                        self.assertEqual(row[distance//20], fixed_levels[side+str(distance)])
                    levels = [round(v*10) for v in row]
                    first = next((i for i,v in enumerate(levels) if v <= 500), -1)
                    above = [i for i,v in enumerate(levels) if v > 500]
                    last = max(above, default=-1)
                    rise = next((i for i in above if 0 <= first < i), -1)
                    step = max([0] + [v-u for u,v in zip(levels, levels[1:])])
                    record([first, rise, last, step, -1 if last == 100 else 20*(last+1)])
                    for c in counts[:2 if grid else 1]:
                        c['paths'] += 1
                        c['up'] += step >= 11
                        c['back'] += rise >= 0
                        c['clear'] += last > 0 and min(levels[:last]) < 500
                        c['later100'] += last >= 5 and min(levels[:last-4]) < 500
                        c['never'] += last == -1
                        c['end'] += last == 100
                row = compare(point, result)
                record(row)
                if row and grid:
                    category, home, lo, hi, fixed, *pair = row
                    homes[category] += 1
                    if category != 'inside':
                        homes['below' if home < lo else 'above' if home > hi else 'within'] += 1
                        homes['outside3'] += max(lo-home, home-hi) >= 31
                    if category == 'side':
                        self.assertEqual(len(pair), 2)
                        self.assertLessEqual(abs(home-fixed), 8)
                        self.assertLessEqual(max(abs(home-x) for x in pair), 23)
        for c, expected in zip(counts, [(19616,3148,791,769,286,6295,7), (72,23,7,7,6,13,0)]):
            self.assertEqual(tuple(c[k] for k in ('paths','up','back','clear','later100','never','end')), expected)
        self.assertEqual(dict(homes), dict(side=4, corner=5, inside=1, below=3, above=2, within=4, outside3=1))
        actual = subprocess.check_output(['node','-e',JS], cwd=ROOT, input=json.dumps(ids), text=True)
        self.assertEqual(actual.strip(), h.hexdigest())
