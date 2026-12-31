"""Reconstruct matched comparisons from saved levels without loading the solver."""
import json
import math
from collections import Counter
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data

# Execute the actual matrix, switching comparisons, clicking cells and round-tripping state.
JS = r"""
const fs = require('node:fs'), assert = require('node:assert/strict');
const html = fs.readFileSync('viz/noise.html','utf8');
const defs = html.slice(html.indexOf('const weightSides ='),html.indexOf('function main()'));
const nodes = {}, el = id => nodes[id] ||= {querySelectorAll:()=>[]};
const {groundPairs, groundStudy} = Function('$','Q','fmtDist',defs+'return {groundPairs, groundStudy}')(
  el, new URLSearchParams('ground_at=bad&ground_compare=bad'), String);
const table = el('ground-matrix'), choice = el('ground-compare'), rows = [];
let tested = false;
for(const tid of JSON.parse(fs.readFileSync(0,'utf8'))) {
  const raw = fs.readFileSync((fs.existsSync('research/study-data/noise-'+tid+'.js') ? 'research/study-data' : 'data')+'/noise-'+tid+'.js','utf8');
  const data = JSON.parse(raw.slice(raw.indexOf('=')+1).trim().slice(0,-1));
  const view = groundStudy(data);
  assert.equal(choice.value, 'iso');
  for(const {id:mode} of data.modes) {
    const key = mode+'|base@hard', list = data.results[key].receivers;
    list.reverse(); // detect accidental array-index matching
    view.render(mode);
    assert.equal(el('ground-study').hidden,false);
    if (!tested) {
      const params = new URLSearchParams();
      view.share(params);
      assert.equal(params.toString(),'');
      for(const bad of [list.slice(1), [...list,list[0]],
          ...[null,NaN,Infinity].map(dba=>[{...list[0], dba}, ...list.slice(1)])]) {
        assert.equal(groundPairs({...data.results,[key]:{receivers:bad}},mode),null);
      }
      assert.equal(groundPairs({...data.results,[key]:undefined},mode),null);
      tested = true;
    }
    for(const k of ['iso','lbnl','control']) {
      choice.value = k;
      choice.onchange();
      const matches = [...table.innerHTML.matchAll(/data-point="(\w+)" class="(\w*)"[^>]*>([+.\d-]+)<\/button>/g)];
      assert.equal(matches.length,16);
      for(const [,id,shade,value] of matches) {
        table.onclick({target:{closest:()=>({dataset:{point:id}})}});
        const levels = [...el('ground-detail').innerHTML.matchAll(/<b>([-.\d]+) dBA<\/b>/g)]
          .map(m=>Math.round(10*Number(m[1])));
        const state = new URLSearchParams();
        view.share(state);
        assert.equal(state.get('ground_at')||'W150',id);
        assert.equal(state.get('ground_compare')||'iso',k);
        rows.push([tid,mode,k,id,shade,Math.round(10*Number(value)),levels]);
      }
    }
  }
}
console.log(JSON.stringify(rows));
"""


def setback(result):
    return 20 * max((j+1 for path in result['profiles'].values()
                     for j, value in enumerate(path) if value > 50), default=0)


class GroundSensitivity(unittest.TestCase):
    def test_offset_control(self):
        # A uniform shift commutes with energy summation, including unequal sources.
        def combine(levels):
            return 10 * math.log10(sum(10**(x/10) for x in levels))
        for levels in ([41], [51, 51], [41, 49, 55, 64]):
            self.assertAlmostEqual(combine([x+2 for x in levels])-2, combine(levels))
        self.assertNotAlmostEqual(combine([43, 49])-2, combine([41, 49]))

    def test_matched_results_and_cells(self):
        ids = noise_data.studied(ROOT)
        expected, fixed, homes, changes = [], Counter(), Counter(), Counter()

        def count(stats, a, h, b):
            # Tenth-dB inputs. Require the comparisons to survive both rounding errors.
            stats['n'] += 1
            stats['default'] += a-h >= 11
            stats['offset'] += b-h >= 11
            stats['either'] += max(a,b)-h >= 11
            stats['hard'] += h-a >= 11
            stats['split'] += min(a,h,b) < 500 < max(a,h,b)
            stats['flip'] += b-20 < 500 < b
            stats['only'] += max(a,h,b-20) < 500 < b
            self.assertLessEqual(b-20,h)

        for tid in ids:
            raw = Path(noise_data.study_path(ROOT, tid)).read_text()
            n = json.loads(raw.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
            for mode in n['modes']:
                m = mode['id']
                iso, hard, mixed = [n['results'][m+'|base'+s] for s in ('','@hard','@lbnl')]
                pts = [{p['id']:round(10*p['dba']) for p in r['receivers']} for r in (iso, hard, mixed)]
                keys = [s+str(d) for s in 'WENS' for d in (50,150,300,600)]
                for p in pts:
                    self.assertEqual(set(keys),set(p))
                for option, index in [('iso',1), ('lbnl',2), ('control',3)]:
                    for key in keys:
                        a,h,b = [p[key] for p in pts]
                        values = [h,a,b,b-20]
                        diff = values[index]-h
                        shade = 'higher' if diff > 10 else 'lower' if diff < -10 else ''
                        expected.append([tid,m,option,key,shade,diff,values])
                if m != 'grid':
                    continue
                fixed['sites'] += 1
                for key in keys:
                    count(fixed, *(p[key] for p in pts))
                arrays = [r['homes'] for r in (iso, hard, mixed)]
                for values in arrays:
                    self.assertEqual(len(values), len(n['homes']))
                homes['sites'] += bool(n['homes'])
                for row in zip(*arrays):
                    count(homes, *(round(v*10) for v in row))
                base = setback(iso)
                for mit in n['mitigations']:
                    step = setback(n['results']['grid|'+mit['id']])
                    for name, other in [('hard',hard), ('mixed',mixed)]:
                        alt = setback(other)
                        self.assertLessEqual(max(base,step,alt),2000)
                        changes[name,'n'] += 1
                        changes[name,'changed'] += base != alt
                        changes[name,'opposite'] += (step-base)*(step-alt) < 0
        for stats, totals in [(fixed,(18,288,127,194,198,76,39,23,7)),
                              (homes,(10,1216,492,1214,1214,22,49,38,14))]:
            self.assertEqual(tuple(stats[k] for k in ('sites','n','default','offset','either',
                                                      'hard','split','flip','only')), totals)
        for name, totals in [('hard',(83,78,7)), ('mixed',(83,73,0))]:
            self.assertEqual(tuple(changes[name,k] for k in ('n','changed','opposite')), totals)
        self.assertEqual(len(expected), 67*16*3)
        actual = json.loads(subprocess.check_output(['node','-e',JS], cwd=ROOT,
                                                    input=json.dumps(ids),text=True))
        self.assertEqual(len(actual),len(expected))
        for got, want in zip(actual,expected):
            self.assertEqual(got,want)

    def test_method_switch_keeps_mitigation_baseline(self):
        # Reuse the site's existing entry-point harness and its DOM stubs.
        script = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = f => fs.readFileSync(f,'utf8'), html=read('viz/noise.html');
const harness=read('tests/source_provenance.js');
const start=harness.indexOf('const page = new vm.Script'), stop=harness.indexOf('const xai = render');
assert.ok(start >= 0 && stop > start);
const render = vm.runInNewContext(harness.slice(start,stop)+'\nrender', {vm,assert,html,read,URLSearchParams});
const {nodes} = render('aws-salem-township-pa','&mode=grid&lim=50');
const norm = () => nodes.cmp.innerHTML.replaceAll(' class="sel"', '');
const baseline = norm();
assert.match(baseline,/data-v="base"[^]*?<b>380 m<\/b>/);
assert.match(baseline,/data-v="wall"[^]*?<b>360 m<\/b><\/td><td><span[^>]*>&minus;20 m/);
for (const id of ['hard','lbnl','iso']) {
  nodes.method.value=id; nodes.method.onchange();
  assert.equal(norm(),baseline);
  assert.doesNotMatch(nodes.methoddesc.textContent,/worst case|loudest hour/i);
  if (id==='hard') assert.match(nodes.ans.innerHTML,/<b>340 m<\/b>/);
}
"""
        subprocess.run(['node','-e',script], cwd=ROOT, check=True)
