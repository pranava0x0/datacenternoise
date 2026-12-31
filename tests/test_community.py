"""Replay the public lookup and community comparison on saved data only."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data


class Community(unittest.TestCase):
    def test_lookup_inventory(self):
        script = (ROOT / 'viz/results-layout.js').read_text()
        text = re.search(r'const campusPlaces = (.*);', script)[1]
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(),
                         '72d97b030a9b489ef33fe8ec47feac3b83d7e4bc05f1826c9c79067322ea8634')
        index = json.loads(text)
        campuses = json.loads((ROOT / 'data/noise-national.json').read_bytes())['campuses']
        ids = {r['osm'][0] for r in campuses}
        self.assertEqual((len(campuses), len(ids), len(index)), (955, 955, 954))
        self.assertEqual(set(index)-ids, set())
        self.assertEqual(sum(len(loc) > 2 for loc in index.values()), 950)
        self.assertTrue(any('Loudoun County' in loc and 'Ashburn' in loc for loc in index.values()))
        for page in ['national', 'noise']:
            html = (ROOT / f'viz/{page}.html').read_text()
            for name in ['id="community"', 'results-layout.js', 'noise-national.js', 'noise-cases.js']:
                self.assertIn(name, html)

    def test_search_links(self):
        js = r"""
const assert = require('node:assert/strict');
const input={value:''}, output={}, footer={};
const host={dataset:{page:'national'},querySelector:q=>q==='input'?input:q==='#places-found'?output:footer};
global.window={};
global.location=new URL('https://example.invalid/viz/national.html');
global.addEventListener=()=>{};
global.document={getElementById:id=>id==='community'?host:null,querySelector:()=>null,
                 addEventListener(){},createElement:()=>({}),head:{appendChild(){}}};
require('./data/noise-cases.js');
require('./data/noise-national.js');
require('./viz/results-layout.js');
for (const [term,target] of [
    ['Cass County','noise.html?twin=dowagiac-mi'],
    ['Washtenaw County','noise.html?twin=related-oracle-saline-mi'],
    ['Loudoun County','noise.html?twin=vantage-va2'],
    ['Brittany Heights','noise.html?twin=cyrusone-chandler-az'],
    ['Manassas AWS','noise.html?twin=great-oak-aws-manassas'],
    ['CyrusOne','noise.html?twin=cyrusone-aurora-il'],
    ['Printers Row','national.html?area=printers-row-chicago-il'],
    ['Ashburn','national.html?area=way%2F'],
    ['<script>xyz-not-found','Nothing matched']]) {
  input.value=term;
  input.oninput();
  assert.ok(output.innerHTML.includes(target),term);
  assert.ok(!output.innerHTML.includes('<script>'));
}
"""
        subprocess.run(['node', '-e', js], cwd=ROOT, check=True)

    def test_all_saved_options(self):
        js = r"""
const fs = require('node:fs'), assert = require('node:assert/strict');
const html = fs.readFileSync('viz/noise.html','utf8');
const options = Function(html.slice(html.indexOf('function communityLevels('),
                                     html.indexOf('function main()'))+'return communityOptions')();
const invalid = {homes:[{}], layouts:[], variants:[{id:'base'}],results:{'grid|base':{homes:[]}}};
assert.deepEqual(options(invalid,'grid'),[]);
const out = {};
global.window={};
for (const id of JSON.parse(process.argv[1])) {
  const kept='./research/study-data/noise-'+id+'.js';
  require(require('fs').existsSync(kept) ? kept : './data/noise-'+id+'.js');
  const n=window.NOISE;
  for(const m of n.modes) out[id+'|'+m.id]=options(n,m.id);
}
console.log(JSON.stringify(out));
"""
        twins = noise_data.studied(ROOT)
        observed = json.loads(subprocess.check_output(['node', '-e', js, json.dumps(twins)], cwd=ROOT))
        compared = alternate = 0
        for tid in twins:
            data = json.loads(Path(noise_data.study_path(ROOT, tid)).read_text().removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
            for key in data['results']:
                if '@' in key:
                    self.assertRegex(key, r'^[a-z_]+\|base@(hard|lbnl)$')
                    alternate += 1
            layouts = {r['id'] for r in data['layouts']}

            def samples(result):
                if data['homes']:
                    values = result['homes']
                    self.assertEqual(len(values), len(data['homes']))
                else:
                    lookup = {r['id']: r['dba'] for r in result['receivers']}
                    values = [lookup[s+'150'] for s in 'WENS']
                return [round(v*10) for v in values]

            for mode in data['modes']:
                prefix = mode['id']+'|'
                base = samples(data['results'][prefix+'base'])
                expected = []
                for variant in data['variants']:
                    key = variant['id']
                    result = data['results'][prefix+key]
                    v = samples(result)
                    group = ('Baseline' if key == 'base' else 'Layout' if key in layouts
                             else 'Package' if '+' in key else 'Single change')
                    expected.append(dict(id=key, group=group, peak=max(v), change=max(v)-max(base),
                                         higher=sum(x>y for x,y in zip(v,base)), count=1+key.count('+')))
                expected.sort(key=lambda r: (r['peak'], r['higher'], r['count']))
                self.assertEqual(observed[tid+'|'+mode['id']], expected, tid)
                compared += len(expected)
        self.assertEqual((compared, alternate), (4770, 134))
        move = next(r for r in observed['dowagiac-mi|grid'] if r['id']=='far')
        self.assertEqual((move['change'],move['higher']), (-9,8))
