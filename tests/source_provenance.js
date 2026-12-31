// Independent browser-side replay of the catalog, source selectors and stored scenarios.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const iso = require('../viz/iso9613.js');
const read = file => fs.readFileSync(file, 'utf8');
const ctx = vm.createContext({window: {}});
vm.runInContext(read('data/source_options.js'), ctx);
const options = ctx.window.SRCOPT;
assert.equal(options.sets.map(s => s.id).join(','), 'model,gov,quiet');
assert.equal(JSON.stringify(options.sets.map(s => s.targets)),
  '[{},{"chiller":95,"diesel":101,"xfmr":79},{"chiller":85,"diesel":101,"xfmr":75}]');
assert.doesNotMatch(JSON.stringify(options), /transformers as filed|quietest published/i);
assert.ok(options.table.some(r => !r.used && r.value.includes('63 dB(A)')));

for (const [kind, shape, powers] of [
  ['xfmr', [-4, 8, 4, 2, -6, -12, -18, -24], [79, 75]],
  ['chiller', [-3, 4, -1, 0, 1, -3, -7, -12], [99, 93]],
]) {
  assert.equal(iso.KINDS[kind].confidence, 'estimate');
  assert.deepEqual(iso.SHAPES[iso.KINDS[kind].parts[0][1]], shape);
  for (const [index, power] of powers.entries()) {
    const site = iso.buildProposalSite({it_mw: 10, mitigations: {quiet: Boolean(index)}});
    const bands = site.srcs.find(s => s[0] === kind)[4];
    assert.deepEqual(bands.map(v => Math.round(v - bands[3])), shape.map(v => v - shape[3]));
    const energy = bands.reduce((sum, v, i) => sum + 10 ** ((v + iso.AW[i]) / 10), 0);
    assert.ok(Math.abs(10 * Math.log10(energy) - power) < 1e-9);
  }
}

// Execute the actual selector with synthetic contributions, including renamed
// site equipment. The comparison must retain the pre-correction shifts.
const html = read('viz/noise.html');
const start = html.indexOf('const SO = window.SRCOPT');
const end = html.indexOf("$('ordnote')", start);
assert.ok(start >= 0 && end > start);
const compare = new vm.Script(html.slice(start, end));
const digest = require('node:crypto').createHash('sha256');
let count = 0;
// Sites added from complaints are checked too, but stay outside the pinned totals. Two rebuilt sites are pinned on
// the original results that the published studies used.
const original = id => 'research/study-data/noise-' + id + '.js';
const added = id => fs.existsSync('research/sites/' + id + '.json') && !fs.existsSync(original(id));
for (const file of fs.readdirSync('data').filter(f => /^noise-.*\.js$/.test(f) &&
    !['noise-cases.js', 'noise-national.js'].includes(f)).sort()) {
  vm.runInContext(read('data/' + file), ctx);
  const n = ctx.window.NOISE;
  if (!added(n.twin)) {
    let pinned = n;
    if (fs.existsSync(original(n.twin))) { const o = {window:{}}; vm.runInNewContext(read(original(n.twin)), o); pinned = o.window.NOISE; }
    const std = Object.entries(pinned.kinds).map(([id, k]) => [id, k.std, k.quiet, k.parts]);
    const keys = ['modes', 'variants', 'mitigations', 'layouts'].map(key => pinned[key].map(v => v.id));
    digest.update(JSON.stringify([pinned.twin, std, keys, pinned.results]));
    count += Object.keys(pinned.results).length;
  }
  assert.equal(n.kinds.xfmr.confidence, 'estimate');
  for (const [i, expected] of [60, 60, 56].entries()) {
    const nodes = {srcset: {options: [1], value: options.sets[i].id}, srcwhat: {}};
    compare.runInNewContext({window:ctx.window, N:n, v:'base', hk:{xfmr:60}, $:id => nodes[id], esc:String});
    const shown = [...nodes.srcwhat.innerHTML.matchAll(/<b>(\d+) dB\(A\)<\/b>/g)];
    assert.equal(Number(shown.at(-1)[1]), expected, file);
  }
}
assert.equal(count, 4904);
// Baseline 06541f5, parsed in JS, including every grade, part and selector ID.
assert.equal(digest.digest('hex'), 'fede3d95fe526e41e773eec5da9f167a3d9a7e24390f433af6f9788a9a0aea04');

// Run the actual page entry point, including redraws. Stub only browser I/O.
const page = new vm.Script(html.match(/<script>([^]*?function nearestHome[^]*?)<\/script>/)[1], {filename:'noise.html'});
function render(twin, query = '') {
  const nodes = {};
  const noop = () => {};
  const drawn = new Set();
  const canvas = new Proxy({}, {get: (_, key) => key === 'fillText' ? text => drawn.add(text) : noop});
  const element = id => nodes[id] ||= {
    value:'', options:[], style:{}, classList:{toggle:noop},
    addEventListener(type, fn) { if (type === 'mousemove') this.onmousemove = fn; },
    querySelector:element, querySelectorAll:() => [], width:1100,
    getBoundingClientRect() { return {left:0, top:0, width:this.width, height:this.height}; }, getContext:() => canvas,
  };
  const scripts = [];
  const scope = vm.createContext({URLSearchParams, location:{search:'?twin=' + twin + query},
    document:{head:{appendChild:s => scripts.push(s)}, createElement:() => ({}),
      getElementById:element, querySelector:q => element(q.match(/value="([^"]+)"/)[1]),
      querySelectorAll:q => q.startsWith('#mitig input') ? checks.filter(i => !q.endsWith(':checked') || i.checked) : []}});
  scope.window = scope;
  vm.runInContext(read('data/source_options.js'), scope);
  vm.runInContext(read('data/measured_evidence.js'), scope);
  page.runInContext(scope);
  assert.equal(scripts[0].src, '../data/noise-' + twin + '.js');
  vm.runInContext(read(scripts[0].src.slice(3)), scope);
  const checks = scope.NOISE.mitigations.map(m => Object.assign(element(m.id), {value:m.id}));
  scripts[0].onload();
  assert.ok(scope.__ready);
  assert.ok(drawn.has('100 m'), 'retain the map scale');
  return {nodes, scope};
}

const xai = render('xai-southaven-colonial-hills');
const nearest = xai.scope.nearestHome;
const box = [0, 0, 10, 10];
assert.equal(nearest([], box), null);
assert.equal(nearest([{x:0,z:0}], [null,0,1,1]), null);
assert.equal(nearest([null, {x:Infinity,z:5}, {x:NaN,z:1}, {x:null,z:0}], box), null);
assert.equal(nearest([{x:-3,z:-4}, {x:15,z:4}], box).index, 0); // 5 m tie
assert.equal(nearest([{x:15.3,z:4}, {x:-3,z:-4}], box).index, 1); // tie only after rounding
assert.equal(nearest([{x:11,z:5}, {x:2,z:3}], box).distance, 0);
assert.match(xai.nodes.homepoint.textContent, /382 m from the modeled fence.*46\.2 dB/);
assert.match(xai.nodes.kinds.innerHTML, /46 dB\(A\)/);
assert.doesNotMatch(xai.nodes.kinds.innerHTML, /54 dB\(A\)/);
for (const id of ['dowagiac-mi','great-oak-aws-manassas']) {
  const {nodes} = render(id);
  assert.match(nodes.homepoint.textContent, /modeled total/);
  assert.match(nodes.kinds.innerHTML, /No source breakdown/);
  assert.ok(nodes.srcset.disabled);
  assert.equal(nodes.srcwhat.innerHTML, '');
}
// Check both hover paths: open ground and the saved listening-point label.
for (const id of ['great-oak-aws-manassas', 'dowagiac-mi', 'gb300-nvl72-hall']) {
  const {nodes, scope} = render(id, '&layers=points');
  const {grid, receivers} = scope.NOISE;
  const east = receivers.find(r => r.id === 'E150');
  assert.equal(east.side, 'East (chiller side)', 'preserve original metadata');
  const hall = id === 'gb300-nvl72-hall';
  const label = hall ? 'East (chiller side)' : 'East';
  for (const key of ['setback', 'rec', 'recsel']) {
    assert.ok(nodes[key].innerHTML.includes('>' + label + (key === 'recsel' ? ', 150 m' : '<')), key);
    if (!hall) assert.doesNotMatch(nodes[key].innerHTML, /chiller side|generator side/i);
  }
  const map = nodes.map, scale = map.width / (grid.nx * grid.cell);
  const hover = z => {
    map.onmousemove({clientX:(east.x - grid.x0) * scale, clientY:map.height - (z - grid.z0) * scale});
    return nodes.tip.innerHTML;
  };
  const point = hover(east.z);
  assert.ok(point.includes('Listening point: ' + label + ', 150 m'));
  if (id === 'great-oak-aws-manassas') assert.match(point, /Loudest: roof exhaust fans/);
  assert.ok(hover(east.z + 80).includes('east of the fence' + (hall ? ', the chiller side.' : '.')));
}
const empty = render('gb300-nvl72-hall').nodes;
assert.match(empty.homepoint.textContent, /No included home/);
assert.ok(empty.srcset.disabled);
for (const [id, query, input, result] of [
  ['martin-santa-clara-ca', '', 104, 33],
  ['cyrusone-chandler-az', '&variant=quiet', 93, 30],
]) {
  const {nodes} = render(id, query);
  const before = nodes.ans.innerHTML;
  nodes.srcset.value = 'quiet';
  nodes.srcset.onchange();
  assert.equal(nodes.ans.innerHTML, before);
  const text = nodes.srcwhat.innerHTML;
  assert.ok(text.includes(input + ' dB(A) per unit'));
  assert.ok(text.includes('<b>' + result + ' dB(A)</b> after hypothetical shifts'));
  assert.match(text, /-14 dB.*only half.*selected scenario.*matched equipment grades/);
  if (input === 93) {
    assert.match(text, /compound the selected quiet mitigation/);
    assert.match(nodes.preset.innerHTML, /50 dB\(A\): Illustrative night benchmark/);
    assert.match(nodes.ordnote.innerHTML, /neither a measured baseline nor an enforcement threshold/);
  }
}

// The shared report index is a lead list, independent of any acoustic result.
assert.doesNotMatch(html, /window\.CASES|LAY\.places|pl\._model|10 to 15 dB louder/);
assert.match(html, /20250319\.pdf#page=9/);
const reports = JSON.parse(read('data/noise_limits.json')).places;
const offsets = reports.filter(p => Number.isFinite(p.distance_m));
const paired = offsets.filter(p => p.measured_dba);
assert.deepEqual([reports.length, new Set(reports.map(p => p.url)).size, offsets.length, paired.length],
                 [20, 18, 11, 6]);
assert.equal(offsets.filter(p => p.twin).length, 5);
assert.equal(paired.filter(p => p.twin).length, 4);
assert.deepEqual(offsets.filter(p => p.distance_m > 2000).map(p => p.distance_m).sort(), [2414,4828]);
let legacyRows = 0, endpointRows = 0, linkedRows = 0, grouped = 0;
const conflicts = [], countDifferences = [];
for (const file of fs.readdirSync('data').filter(f => /^noise-.*\.js$/.test(f) &&
    !['noise-cases.js','noise-national.js'].includes(f)).sort()) {
  const id = file.slice(6,-3);
  const {scope, nodes} = render(id, '&layers=places');
  const n = scope.NOISE;
  assert.equal(n.kinds.chiller?.powerUnit, undefined, 'do not rewrite the source record');
  assert.equal(JSON.stringify(n.places), JSON.stringify(reports));
  assert.equal(scope.CASES, undefined);
  assert.doesNotMatch(nodes.maplayers.innerHTML, /Reported places/);
  assert.equal((nodes.places.innerHTML.match(/<li>/g) || []).length, 20);
  assert.equal((nodes.places.innerHTML.match(/Related model/g) || []).length, 5);
  assert.doesNotMatch(nodes.places.innerHTML, /dB|resident |class="over"|>ok</i);
  assert.match(nodes['report-counts'].innerHTML, /20.*11.*6/);
  assert.ok(!nodes.context.innerHTML.includes('Great Oak'));
  assert.equal(JSON.stringify(n.profile_d), JSON.stringify(Array.from({length:101}, (_,i)=>i*20)));
  for (const result of Object.values(n.results)) {
    for (const p of offsets) {
      // Reproduce the former clamped index. Count possible displays, not observations.
      const i = Math.min(n.profile_d.length - 1, Math.round(p.distance_m / 20));
      assert.notEqual(n.profile_d[i], p.distance_m);
      assert.ok(['W','E','N','S'].every(side => Number.isFinite(result.profiles[side][i])));
      if (!added(id)) legacyRows++;
      if (!added(id) && p.distance_m > n.profile_d.at(-1)) endpointRows++;
      if (p.twin === id) linkedRows++;
    }
  }
  const view = scope.evidenceView(n);
  for (const [kind, k] of Object.entries(n.kinds)) {
    const match = /(\d+) clusters.*\(\+([\d.]+) dB each\), (\d+)/.exec(k.basis);
    if (!match) continue;
    grouped++;
    const [groups, gain, units] = match.slice(1).map(Number);
    assert.equal(Number((10*Math.log10(units/groups)).toFixed(1)), gain);
    assert.equal(view.kinds[kind].powerUnit, 'per modeled group');
    assert.match(nodes.src.innerHTML, /per modeled group/);
    assert.match(nodes.prov.innerHTML, /per modeled group/);
    const points = Math.max(...Object.values(n.geometry.base.sources)
      .map(list => list.filter(s => s[0] === kind).length));
    if (groups !== points) countDifferences.push([id,kind,groups,points]);
    const row = n.config.find(c => Number(c.count) === units);
    const level = /^([\d.]+) dB\(A\) Lw each/.exec(row.level);
    if (level && Math.abs(Number(level[1]) + gain - k.std) > 0.05)
      conflicts.push([id, kind, Number(level[1]), +(k.std-gain).toFixed(1)]);
  }
  if (id === 'dowagiac-mi') {
    // Model summary only. Paragraph 25 provides no receiver observations.
    const levels = n.results['grid|base'].homes;
    assert.equal(n.homes.length, 19);
    assert.equal(levels.length, n.homes.length);
    assert.ok(levels.every(Number.isFinite));
    assert.deepEqual([Math.min(...levels), Math.max(...levels)], [33,50]);
    assert.equal(n.geometry.base.sources.grid.filter(s => s[0] === 'chiller').length, 36);
    assert.deepEqual([n.kinds.chiller.std, n.kinds.chiller.quiet], [92,84]);
    assert.ok(n.kinds.chiller.source_urls.length > 0);
    assert.equal(view.kinds.chiller.source_urls.length, 0);
    for (const table of ['src','prov']) {
      const text = nodes[table].innerHTML;
      assert.match(text, /per fan bank/);
      assert.match(text, /36 banks.*reported 30 MW.*estimates/);
      assert.doesNotMatch(text, /Louise|complaint|48(?: to |–|-)60|homes inside/i);
    }
    assert.match(nodes.cfg.innerHTML, /Home proxies from imagery.*16/);
    assert.match(nodes.rec.innerHTML, /fan banks/);
    const complaint = 'https://storage.courtlistener.com/recap/gov.uscourts.miwd.120988/gov.uscourts.miwd.120988.1.0.pdf#page=5';
    const evidence = nodes.evfresh.innerHTML;
    assert.ok(evidence.includes('href="' + complaint + '"'));
    assert.match(evidence, /paragraph 25.*alleges.*without adequate mitigation.*can exceed 48–60 dBA/i);
    assert.match(evidence, /no measured sound level.*receiver location.*cannot calibrate/i);
    assert.doesNotMatch(evidence, /Michigan Advance|overlap|unmatched|outside|home proxies|33\.0|50\.0|%|Louise|4 of 19/i);
    assert.ok(!nodes.evtbl?.innerHTML);
    assert.match(nodes.headline.innerHTML, /Fixed grid case.*33\.0–50\.0 dBA across all 19 home proxies/);
    for (const key of ['headline','cfg','rec','context','ordnote'])
      assert.doesNotMatch(nodes[key].innerHTML, /48(?: to |–|-)60|complaint|Louise/i);
    const quiet = render(id, '&variant=quiet').nodes;
    assert.equal(quiet.evfresh.innerHTML, evidence);
    assert.equal(quiet.headline.innerHTML, nodes.headline.innerHTML);
    const audit = read('docs/report-evidence.md').split('## Dowagiac')[1].split('## ')[0];
    assert.ok(audit.includes(complaint));
    assert.match(audit, /1874790524ac33d2de5d148bd7d0d37000b6f51cabc6bd39c419941f2d9c506a/);
    assert.doesNotMatch(audit, /overlap|inclusive interval|15 below|four in|48–60 dB\(A\) outdoors/i);
  }
  if (id === 'great-oak-aws-manassas') {
    assert.match(nodes.evfresh.innerHTML, /25-point averages/);
    assert.match(nodes.cfg.innerHTML, /97 and 91 dBA/);
    assert.match(nodes.rec.innerHTML, /roof exhaust fans/);
    for (const node of ['cfg','headline','src','prov','evfresh','context'])
      assert.doesNotMatch(nodes[node].innerHTML, /58 to 65|58–65|nearest Great Oak homes|reported drop/);
    for (const [variant, unit] of [['base',91],['quiet',85]]) {
      const step = n.results['grid|'+variant].steps.E150;
      assert.equal(step.parts,106);
      assert.equal(step.lwa, +(unit + 10*Math.log10(424/106)).toFixed(1));
    }
  }
  if (id === 'stargate-abilene-tx') {
    assert.equal((nodes.cfg.innerHTML.match(/unresolved/g) || []).length,2);
    assert.match(nodes.prov.innerHTML,/109 cooling points/);
  }
}
assert.deepEqual([legacyRows, endpointRows, linkedRows, grouped], [53944,9808,462,13]);
assert.deepEqual(countDifferences, [['stargate-abilene-tx','chiller',107,109]]);
assert.deepEqual(conflicts, [
  ['stargate-abilene-tx','diesel',115.8,111],
  ['stargate-abilene-tx','chiller',97,99],
]);
