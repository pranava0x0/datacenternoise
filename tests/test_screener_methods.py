"""Proposal viewer only. Compare the actual page helpers with the separate Python engine."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import screen_proposal as sp

BASE = dict(it_mw=50, footprint_m2=16650, buildings=2, height_m=13, fence_margin_m=35,
            mode="grid", layout="standard", home_dist_m=150, mitigations=dict(wall_height_m=6))
COOLING = ("chiller", "drycooler", "tower", "hybrid")
METHODS = ("iso", "hard", "lbnl")

# Stop at the worker boundary so the real URL handlers run without a network or clipboard.
PAGE = r"""
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const ISO = require('./viz/iso9613.js');
const html = fs.readFileSync('viz/screener.html', 'utf8');
const script = html.split('<script>').pop().split('</script>')[0]
  .replace('window.__screener = {', 'window.__screener = { wallComparison, contourInfo, receiverBadge,');
function open(search) {
  const nodes = new Map(), page = {posts: 0};
  function element(id) {
    const tag = html.match(new RegExp('<[^>]+id="' + id + '"[^>]*>'))?.[0] || '';
    if (!nodes.has(id)) nodes.set(id, {
      value:tag.match(/value="([^"]*)"/)?.[1] || '', style:{}, setAttribute(){},
      selectedOptions:[{textContent:'Chiller'}],
      addEventListener(event, callback){ this[event] = callback; }
    });
    return nodes.get(id);
  }
  const window = {ISO9613:ISO};
  vm.runInNewContext(script, {
    window, URLSearchParams, addEventListener(){},
    location:{search,origin:'https://example.invalid',pathname:'/screener.html'},
    document:{getElementById:element, querySelectorAll:()=>[]},
    Worker:class { postMessage(message){ page.payload = message.payload; page.posts++; } },
    navigator:{clipboard:{writeText(url){ page.url = url; }}},
    history:{replaceState(a,b,query){ page.query = query; }},
  });
  return Object.assign(page, {element, ...window.__screener});
}
"""


def run_js(body, *args):
    return subprocess.check_output(["node", "-e", PAGE + body, *map(json.dumps, args)],
                                   cwd=ROOT, text=True)


class ScreenerMethods(unittest.TestCase):
    def test_wall_pairs_against_python(self):
        results = json.loads(run_js(r"""
const {wallComparison} = open('');
const out = {};
for (const cooling of JSON.parse(process.argv[2])) {
  const cfg = {...JSON.parse(process.argv[1]), cooling};
  const before = JSON.stringify(cfg);
  out[cooling] = {};
  for (const side of 'WENS') {
    const rows = wallComparison(cfg, side);
    assert.deepEqual(rows, wallComparison({...cfg, mitigations:{...cfg.mitigations, wall:true}}, side));
    out[cooling][side] = rows;
  }
  assert.equal(JSON.stringify(cfg), before);
  assert.equal(wallComparison(cfg, 'constructor'), null);
}
console.log(JSON.stringify(out));
""", BASE, COOLING))
        spreads = {}
        for cooling in COOLING:
            sites = [sp.build_proposal_site(dict(BASE, cooling=cooling,
                     mitigations=dict(BASE["mitigations"], wall=wall))) for wall in (False, True)]
            for key in ("fence", "srcs", "veg"):
                self.assertEqual(sites[0][key], sites[1][key])
            w, s, e, n = sites[0]["fence"]
            x, z = (w + e) / 2, (s + n) / 2
            for side, (rx, rz) in dict(W=(w-150, z), E=(e+150, z), N=(x, n+150), S=(x, s-150)).items():
                expected = []
                for method in METHODS:
                    off, on = [round(10 * sp.level_at(rx, rz, t["srcs"], t["barriers"],
                                                     t["veg"], method)["dba"]) for t in sites]
                    expected.append(dict(id=method, off=off, on=on, change=off-on))
                self.assertEqual(results[cooling][side], expected, (cooling, side))
                gains = [r["change"] for r in expected]
                spreads[cooling, side] = max(gains) - min(gains)
                if side == "W":
                    self.assertEqual(gains, [0, 0, 0])
        self.assertEqual([(r["off"], r["on"], r["change"]) for r in results["chiller"]["E"]],
                         [(566, 494, 72), (620, 463, 157), (612, 483, 129)])
        # Two rounded differences give up to 0.2 dB total rounding ambiguity.
        self.assertEqual(sum(v - 2 >= 10 for v in spreads.values()), 12)
        self.assertEqual((min(v for v in spreads.values() if v), max(spreads.values())), (61, 85))

    def test_selected_method_profiles_and_rows(self):
        run_js(r"""
const {computeScreen} = require('./viz/iso9613-worker.js');
const {computeSync, wallComparison} = open('');
for (const method of ['hard','iso','lbnl']) {
  const cfg = {...JSON.parse(process.argv[1]), it_mw:4, cooling:'chiller', method, mode:'test',
    mitigations:{wall:true, wall_height_m:8, berm_height_m:4, courtyard:true, night:true, quiet:true}};
  const ord = {night_dba:45, max_dbc:62, gen_test_rule:'exempt', tonal_penalty:5};
  const worker = computeScreen({cfg,ord}), fallback = computeSync({cfg,ord});
  const profiles = ISO.computeProfiles(ISO.buildProposalSite(cfg), method, 1500, 25);
  assert.deepEqual(worker.profiles, profiles);
  assert.equal(JSON.stringify(fallback.profiles), JSON.stringify(profiles));
  assert.equal(JSON.stringify(fallback.mitRows), JSON.stringify(worker.mitRows));
  assert.equal(worker.mitRows.length, 7);
  for (const r of worker.mitRows) {
    const site = ISO.buildProposalSite({...cfg, mitigations:{wall_height_m:8, berm_height_m:4, ...r.mit}});
    const result = ISO.evaluateOrdinance(ISO.computeProfiles(site, method, 1500, 50), [], ord);
    assert.equal(r.sbNight, result.setback_night_m);
    assert.equal(r.sbDbc, result.setback_dbc_m);
    assert(!r.mit.courtyard);
  }
  const off = ISO.buildProposalSite({...cfg, mitigations:{...cfg.mitigations, wall:false}});
  const row = wallComparison(cfg,'E').find(r => r.id === method);
  assert.equal(row.on, Math.round(10 * profiles.dba.E[6]));
  assert.equal(row.off, Math.round(10 * ISO.computeProfiles(off, method, 150, 150).dba.E[1]));
}
""", BASE)

    def test_share_hydration_and_controls(self):
        run_js(r"""
for (const method of ['iso','lbnl','hard','constructor','__proto__','']) {
  const valid = ['iso','lbnl','hard'].includes(method);
  const page = open('?u=m&mw=50&area=16650.25&sb=152.4&cool=hybrid&mode=grid&lay=standard' +
    '&home_m=150&wh=8&mit=wall,quiet&elw=91&from=national&method='+method+'&wall_side='+(valid?'N':'bad'));
  assert.equal(page.posts, 1);
  assert.equal(page.payload.cfg.method, valid ? method : 'iso');
  page.element('unitseg').click({target:{closest:()=>({dataset:{u:'ft'}})}});
  page.element('btnshare').click();
  const url = new URL(page.url);
  assert.equal(url.search, page.query);
  assert.equal(url.searchParams.get('wall_side'), valid ? 'N' : null);
  assert.equal(url.searchParams.get('from'), 'national');
  const {cfg, ord} = open(url.search).payload;
  assert.equal(cfg.method, valid ? method : 'iso');
  assert.equal(cfg.home_dist_m, 150);
  assert.equal(cfg.mitigations.wall_height_m, 8);
  assert(cfg.mitigations.quiet && cfg.mitigations.wall);
  assert.equal(cfg.lw_override.chiller, 91);
  assert(Math.abs(cfg.footprint_m2-16650.25)<1e-7);
  assert(Math.abs(ord.setback_m-152.4)<1e-7);
}
""")

    def test_canonical_metric_values_across_units_and_links(self):
        run_js(r"""
function units(page, u) {
  page.element('unitseg').click({target:{closest:()=>({dataset:{u}})}});
}
function reopen(page) {
  page.element('btnshare').click();
  return open(new URL(page.url).search);
}
for (const u of ['m','ft']) {
  const page = open('?u='+u+'&mw=50&day=75&night=70&dbc=&rx=302,-32');
  assert.equal(page.payload.ord.setback_m, 152);
  assert.equal(reopen(page).payload.ord.setback_m, 152);
  for (const template of ISO.ORDINANCE_TEMPLATES) {
    page.element('ordtpl').value = template.id;
    page.element('ordtpl').change();
    units(page, u === 'm' ? 'ft' : 'm');
    assert.equal(page.payload.ord.setback_m, template.setback_m);
    units(page, u);
    assert.equal(reopen(page).payload.ord.setback_m, template.setback_m);
  }
}
const page = open('?u=ft&mw=4');
page.element('ord_sb').value = '499';
for (const sqft of [5000,5000.125,180000,20000000]) {
  page.element('foot').value = String(sqft);
  units(page, 'm');
  const shared = reopen(page);
  units(shared, 'ft');
  units(page, 'ft');
  for (const result of [page,shared]) {
    assert.equal(+result.element('foot').value, sqft);
    assert.equal(result.payload.cfg.footprint_m2, sqft/10.7639);
    assert.equal(result.payload.ord.setback_m, 499/ISO.FT_PER_M);
  }
}
const custom = open('?u=m&mw=50&sb=152.0001&area=16650.123456789');
units(custom, 'ft');
const reopened = reopen(custom);
assert.equal(reopened.payload.ord.setback_m, 152.0001);
assert.equal(reopened.payload.cfg.footprint_m2, 16650.123456789);
assert.equal(open('?u=m&sb=').payload.ord.setback_m, null);
""")

    def test_edited_and_empty_metric_inputs(self):
        run_js(r"""
function shared(page) {
  page.element('btnshare').click();
  return new URL(page.url).searchParams;
}
for (const u of ['ft','m']) {
  for (const invalid of ['', 'bad', '0', '-2', 'Infinity']) {
    const page = open('?mw=50&u='+u+'&area='+invalid+'&sb='+invalid);
    assert.equal(page.payload.cfg.footprint_m2, 180000/10.7639);
    assert.equal(page.payload.ord.setback_m, null);
    const edited = open('?mw=50&u='+u);
    for (const id of ['foot','ord_sb']) {
      edited.element(id).value = invalid;
      edited.element(id).input();
    }
    edited.element('unitseg').click({target:{closest:()=>({dataset:{u:u==='ft'?'m':'ft'}})}});
    assert.equal(+shared(edited).get('area'), 180000/10.7639);
    assert.equal(shared(edited).get('sb'), '');
  }
}
// Re-enter the same converted digits before the next render. The edit must
// supersede the more precise metric value, even if the displayed text matches.
const page = open('?u=ft&sb=152.000000001');
const field = page.element('ord_sb');
const digits = field.value;
assert.equal(shared(page).get('sb'), '152.000000001');
assert.notEqual(Number(digits)/ISO.FT_PER_M, 152.000000001);
field.value = '501';
field.input();
field.value = digits;
field.input();
assert.equal(+shared(page).get('sb'), Number(digits)/ISO.FT_PER_M);
""")

    def test_contour_and_checked_sources(self):
        run_js(r"""
const {contourInfo,receiverBadge} = open('');
const ord = {night_dba:50, day_dba:60, tonal_penalty:5, mode:'test', gen_test_rule:'exempt'};
assert.equal(contourInfo('dbc', ord).level, null);
assert.equal(contourInfo('dba', ord).label, '45 dBA');
assert.equal(contourInfo('safe', ord).label, '45 dBA');
ord.max_dbc = 67;
assert.equal(contourInfo('dbc', ord).label, '67 dBC');
assert.equal(contourInfo('safe', ord).label, 'A or C');
const profile = {ds:[0], dba:{W:[44], E:[44], N:[44], S:[44]}};
profile.dbc = profile.dba;
const rx = {dba:72, dbc:80, non_exempt_dba:47.4, non_exempt_dbc:61};
for (const [rule, expected] of [['exempt','Night +2.4 dBA'], ['capped','Day +17.0 dBA'],
                               ['full_limits','Day +17.0 dBA · Night +27.0 dBA · Over dBC']]) {
  const result = ISO.evaluateOrdinance(profile, [rx], {...ord, gen_test_rule:rule});
  assert.equal(receiverBadge(result.receivers[0],result), '<span class="badge bad">'+expected+'</span>');
}
""")

    def test_scope_and_links(self):
        page = (ROOT / "viz/screener.html").read_text()
        for phrase in ("hard-ground worst case", "lbnl loudest hour", "requires a minimum setback"):
            self.assertNotIn(phrase, page.lower())
        for phrase in ("090151b2808ec433.pdf#page=176", "sup_slides.pdf#page=21",
                       "open_acess.pdf#page=12", "before rating adjustments or exemptions",
                       "50 m (headline every 25 m)", "Five combined"):
            self.assertIn(phrase, page)
