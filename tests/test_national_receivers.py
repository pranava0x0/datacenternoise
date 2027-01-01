"""Offline national screen checks. No map requests, measurement or site rebuild."""
import csv
import io
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import screen_national as national


# Run the whole page script, including initial render and registered handlers.
# Stub the DOM, CDN projection and download destination. Only synthetic row IDs
# and aggregate receiver fields leave this process.
PAGE_SETUP = r"""
const fs = require('node:fs'), vm = require('node:vm');
const read = path => fs.readFileSync(path, 'utf8');
const nodes = {};
const element = id => nodes[id] ||= {
  style: {}, addEventListener() {}, setAttribute() {}, querySelector: element,
};
const buttons = ['tagged','home','max'].map(v => ({dataset:{v},setAttribute(){}}));
const equipment = ['low','typical','high'].map(v => ({dataset:{v},setAttribute(){}}));
const filters = ['all','formal','lawsuit','dc'].map(v => ({dataset:{v},setAttribute(){}}));
const sort = {dataset:{s:'near'}};
let download;
const context = vm.createContext({
  window: {}, innerWidth: 1000, addEventListener(){}, URLSearchParams, Blob,
  URL: {createObjectURL(blob){ download = blob; return 'blob:test'; }},
  document: {
    getElementById: element, createElement: () => ({click(){}}),
    querySelectorAll: q => q === '#rx button' ? buttons : q === '#sc button' ? equipment :
      q === '#cf button' ? filters : q === '#camp th button' ? [sort] : [],
  },
});
const run = script => vm.runInContext(script, context);
run(read('data/noise-national.js'));
run(read('data/noise-cases.js'));
const data = context.window.NATIONAL;
const pin = data.campuses.findIndex(r => r.nearest_is_area_edge &&
  r.nearest_tagged_home_m > r.nearest_building_home_m && r.nearest_building_home_m > r.nearest_home_m);
if (pin < 0) throw Error('Missing three-distance case');
data.campuses.forEach((r,i) => Object.assign(r, {name:String(i),operator:'Test, "A"',lat:0,lon:0}));
run(read('viz/national.html').split('<script>').pop().split('</script>')[0]);
"""

PAGE = PAGE_SETUP + r"""
run('pick(' + pin + ', {keys:true})');
sort.onclick();
(async () => {
  const results = [];
  for (const setting of equipment) for (const button of buttons) {
    setting.onclick();
    button.onclick();
    for (const checked of [false,true]) {
      element('ordtonal').onchange({target:{checked}});
      element('expcsv').onclick();
      results.push({rule:button.dataset.v, equipment:setting.dataset.v, checked, csv:await download.text(),
        card:element('pick').innerHTML, table:element('camp').innerHTML,
        summary:element('ordstat').innerHTML});
    }
  }
  process.stdout.write(JSON.stringify({pin,results,method:element('method').innerHTML}));
})();
"""


class NationalReceivers(unittest.TestCase):
    def test_farther_receiver_can_cross_threshold(self):
        # Coal City Project Heartland, 20 July 2026, Table 6, discharge only.
        # Independently normalise the published unweighted sound powers.
        bands = [97, 104, 99, 100, 101, 97, 93, 88]
        weights = [-26.2, -16.1, -8.6, -3.2, 0, 1.2, 1, -1.1]
        lwa = 10 * math.log10(sum(10 ** ((v+w)/10) for v, w in zip(bands, weights)))
        self.assertEqual(round(lwa), 105)
        self.assertEqual(len(national.spectrum(lwa)), len(bands))
        for actual, expected in zip(national.spectrum(lwa), bands):
            self.assertAlmostEqual(actual, expected)

        # Synthetic 300 x 40 m rectangle. Compare two sampled points with
        # independent octave energy sums using the filed shape and fitted K.
        points = national.outline_points([(0, 0), (300, 0), (300, 40), (0, 40)])
        self.assertEqual(len(points), 34)
        power = 68 + 10 * math.log10(12000 / 34)
        for receiver, distance, expected in [((150, 145), 105, 49.8), ((0, 150), 110, 50.4)]:
            self.assertEqual(receiver[1] - 40, distance)
            energy = 0
            for x, y in points:
                d = math.dist(receiver, (x, y))
                if d > math.dist(receiver, (150, 20)) + 5:
                    continue
                path = math.hypot(d, 8.5)
                reflection = 1 + path**2 / (d*d + 11.5**2)
                ground = max(0, 4.8 - 11.5/d * (17 + 300/d))
                for v, w, alpha in zip(bands, weights, [0.1, 0.4, 1, 1.9, 3.7, 9.7, 32.8, 117]):
                    db = power + v + w - lwa - 11 - ground - alpha * path / 1000
                    energy += reflection * 10**(db/10) / path**2
            level = national.level(receiver, points, power, [(150, 20)] * 34)
            self.assertAlmostEqual(level, 10 * math.log10(energy))
            self.assertEqual(round(level, 1), expected)

    def test_national_sound_context(self):
        script = PAGE_SETUP + r"""
const assert = require('node:assert/strict');
const cases = context.window.CASES;
const snapshots = JSON.parse(read('data/noise-cases.json'));
const checks = JSON.parse(read('data/noise-national.json')).checks;
const rows = id => element(id).innerHTML.split('<tbody>')[1].split('</tbody>')[0]
  .split('</tr>').filter(Boolean).map(row => [...row.matchAll(/<td[^>]*>(.*?)<\/td>/gs)].map(m => m[1]));
const verify = (cell, record) => {
  if (record.twin === 'dowagiac-mi') {
    assert.match(cell, /complaint.*without adequate mitigation.*no measured home level/i);
    assert.ok(cell.includes('120988.1.0.pdf#page=5'));
  } else if (record.twin === 'great-oak-aws-manassas') {
    assert.match(cell, /community.*25-point averages.*no matched receiver.*retrofit/i);
    assert.ok(cell.includes('20250319.pdf#page=9'));
  } else {
    // Includes the separate Mount Pleasant allegation with similar numbers.
    assert.equal(cell, run('esc')(record.measured));
    return;
  }
  // The viewer has its own guard for legacy snapshots. Check the raw text too.
  const plain = cell.replace(/<[^>]+>/g, '');
  const href = cell.match(/href="([^"]+)"/)[1];
  assert.ok(record.measured.startsWith(plain + ' '));
  assert.ok(record.measured.endsWith(href));
  assert.ok(record.measured.includes('not compared'));
  assert.doesNotMatch(record.measured, /48 to 60|58 to 65|180 m|dB\(A\)|dBA|overlap/i);
  assert.doesNotMatch(cell, /48|58|180 m|dB\(A\)|dBA|overlap/i);
};
const models = rows('checks');
assert.equal(models.length, 14);
checks.forEach((r,i) => {
  assert.equal(r.measured_dba, null);
  verify(models[i][4], r);
  if (r.screen_dba == null || r.full_model_dba == null) return;
  assert.equal(parseFloat(models[i][1]), r.full_model_dba);
  assert.equal(parseFloat(models[i][2]), r.screen_dba);
  assert.equal(Number(models[i][3]), +(r.screen_dba-r.full_model_dba).toFixed(1));
});
assert.match(element('checksub').textContent, /5 paired sites.*mean absolute difference is 6 dB.*-9 to \+11 dB.*model-to-model.*No field readings/);
for (const button of [...filters, filters[0]]) {
  button.onclick();
  const key = button.dataset.v;
  const expected = snapshots.filter(c => key === 'all' || (key === 'dc' ? !c.kind.startsWith('crypto') : c[key]));
  const shown = rows('cases');
  assert.equal(shown.length, expected.length);
  expected.forEach((r,i) => {
    verify(shown[i][3], r);
    assert.ok(shown[i][2].includes(run('esc')(r.action)));
    if (r.twin === 'dowagiac-mi') assert.doesNotMatch(shown[i][2], / v\. /);
    if (r.twin === 'great-oak-aws-manassas') assert.doesNotMatch(shown[i][2], /violation level/i);
  });
  assert.deepEqual(rows('checks'), models);
}
assert.deepEqual(JSON.parse(JSON.stringify(cases)), snapshots);
assert.deepEqual(JSON.parse(JSON.stringify(data.checks)), checks);
"""
        subprocess.run(['node', '-e', script], cwd=ROOT, check=True)

    def test_page_receiver_rules_and_download(self):
        data = json.loads((ROOT / 'data/noise-national.json').read_text())['campuses']
        page = json.loads(subprocess.check_output(['node', '-e', PAGE], cwd=ROOT))
        self.assertEqual(len(data), 955)
        self.assertCountEqual([(r['rule'], r['equipment'], r['checked']) for r in page['results']],
                              itertools.product(('tagged', 'home', 'max'), ('low', 'typical', 'high'), (False, True)))
        self.assertNotRegex(page['method'], r'(lower|upper) bound|read lower|lower than a property')
        self.assertIn('no guaranteed ordering', page['method'])
        self.assertIn('up to 30', page['method'])
        self.assertIn('up to 60', page['method'])
        self.assertIn('6. Each campus', page['method'])
        credit = (ROOT / 'viz/national.html').read_text().split('</svg>', 1)[1].split('<div id="pick"', 1)[0]
        for text in ('© OpenStreetMap contributors', 'ODbL', 'https://www.openstreetmap.org/copyright',
                     'https://opendatacommons.org/licenses/odbl/1-0/'):
            self.assertIn(text, credit)
        selected = data[page['pin']]
        for result in page['results']:
            rule = result['rule']
            setting = result['equipment']
            level_key = f'{rule}_dba_{setting}'
            penalty = 5 if result['checked'] else 0
            field = dict(tagged='nearest_tagged_home_m', home='nearest_building_home_m',
                         max='nearest_home_m')[rule]
            with self.subTest(rule=rule, equipment=setting, penalty=penalty):
                reader = csv.DictReader(io.StringIO(result['csv']))
                self.assertEqual(reader.fieldnames[:10], [
                    'name', 'operator', 'lat', 'lon', 'footprint_m2', 'nearest_home_m',
                    'dba_effective', 'dba_low', 'dba_high', 'over_limit'])
                rows = list(reader)
                self.assertEqual(len(rows), len(data))
                self.assertEqual(result['card'].count('from=national'), 1)
                self.assertIn(f'tonal={penalty}', result['card'])
                distances = [r.get(field, math.inf) for r in data]
                self.assertEqual(distances.count(math.inf), dict(tagged=220, home=89, max=71)[rule])
                # Stable distance sort includes ties and puts missing distances last.
                finite = [d for d in distances if math.isfinite(d)]
                self.assertLess(len(set(finite)), len(finite))
                self.assertEqual([int(r['name']) for r in rows],
                                 sorted(range(len(data)), key=distances.__getitem__))
                self.assertIn(f"{selected[field]} m from outline", result['card'])
                self.assertIn(f"{selected[level_key]:g} dB(A)", result['card'])
                self.assertNotIn('home_m=', result['card'] + result['table'])
                self.assertIn(f">{min(distances)} ", result['table'])
                self.assertEqual('With assumed +5 dB' in result['card'], bool(penalty))
                scored = over = 0
                for row in rows:
                    source = data[int(row['name'])]
                    self.assertNotIn(None, row)
                    self.assertEqual((row['operator'], row['lat'], row['lon']), ('Test, "A"', '0', '0'))
                    self.assertEqual(row['footprint_m2'], str(source['footprint_m2']))
                    self.assertEqual(row['nearest_home_m'], str(source.get('nearest_building_home_m', '')))
                    self.assertEqual(row['osm_attribution'], '© OpenStreetMap contributors https://www.openstreetmap.org/copyright')
                    self.assertEqual(row['osm_license'], 'ODbL 1.0 https://opendatacommons.org/licenses/odbl/1-0/')
                    self.assertEqual(row['receiver_rule'], rule)
                    self.assertEqual(row['equipment'], setting)
                    self.assertEqual(int(row['tonal_penalty_db']), penalty)
                    self.assertEqual(int(row['limit_dba']), 55)
                    self.assertEqual(int(row['tagged_excluded_under_40m']), source.get('homes_within_40m', 0))
                    self.assertEqual(row['nearest_receiver_m'], str(source.get(field, '')))
                    kind = dict(tagged='tagged home', home='home candidate', max=source.get('nearest_kind'))
                    self.assertEqual(row['nearest_receiver_kind'], kind[rule] if field in source else '')
                    value = source.get(level_key)
                    if value is None:
                        for key in ('dba_effective', 'dba_low', 'dba_high', 'over_limit', 'highest_modeled_dba'):
                            self.assertEqual(row[key], '')
                        continue
                    scored += 1
                    over += value + penalty > 55
                    self.assertEqual(float(row['highest_modeled_dba']), value)
                    self.assertEqual(float(row['dba_effective']), value + penalty)
                    for scenario in ('low', 'high'):
                        self.assertEqual(float(row['dba_' + scenario]), source[f'{rule}_dba_{scenario}'] + penalty)
                    self.assertEqual(row['over_limit'], str(value + penalty > 55).lower())
                self.assertIn(f'{over:,} of {scored:,} campuses', result['summary'])

    def test_proposal_share_round_trip(self):
        # Exercise URL hydration and the registered share handler. Stop at the
        # worker boundary and capture the clipboard and history in memory.
        script = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const html = fs.readFileSync('viz/screener.html', 'utf8');
function openProposal(search) {
  const nodes = {};
  function element(id) {
    const tag = html.match(new RegExp('<[^>]+id="' + id + '"[^>]*>'))?.[0] || '';
    return nodes[id] ||= {
      value:tag.match(/value="([^"]*)"/)?.[1] || '', hidden:tag.includes('hidden'),
      style:{}, selectedOptions:[{textContent:'Chiller'}], setAttribute(){},
      addEventListener(event, callback){ this[event] = callback; }
    };
  }
  const state = {element};
  const context = vm.createContext({
    window:{ISO9613:require('./viz/iso9613.js')}, URLSearchParams, addEventListener(){},
    location:{search,origin:'https://example.invalid',pathname:'/screener.html'},
    document:{getElementById:element, querySelectorAll:()=>[]},
    Worker:class { postMessage(message){ state.cfg = message.payload.cfg; } },
    navigator:{clipboard:{writeText(text){ state.url = text; }}},
    history:{replaceState(a,b,query){ state.query = query; }},
  });
  vm.runInContext(html.split('<script>').pop().split('</script>')[0], context);
  return state;
}
(async () => {
  for (const marker of ['national', 'other', '']) {
    const page = openProposal(marker ? '?from=' + marker : '');
    assert.equal(page.cfg.home_dist_m, 200);
    page.element('homedist').value = '310';
    await page.element('btnshare').click();
    const link = new URL(page.url);
    assert.equal(link.search, page.query);
    assert.equal(link.searchParams.get('from'), marker === 'national' ? 'national' : null);
    const reopened = openProposal(link.search);
    assert.equal(reopened.element('national-context').hidden, marker !== 'national');
    assert.equal(reopened.cfg.home_dist_m, 310);
  }
})();
"""
        subprocess.run(['node', '-e', script], cwd=ROOT, check=True)
