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
for (const file of fs.readdirSync('data').filter(f => /^noise-.*\.js$/.test(f) &&
    !['noise-cases.js', 'noise-national.js'].includes(f)).sort()) {
  vm.runInContext(read('data/' + file), ctx);
  const n = ctx.window.NOISE;
  const levels = Object.entries(n.kinds).map(([id, k]) => [id, k.std, k.quiet, k.parts]);
  const ids = ['modes', 'variants', 'mitigations', 'layouts'].map(key => n[key].map(v => v.id));
  digest.update(JSON.stringify([n.twin, levels, ids, n.results]));
  count += Object.keys(n.results).length;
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
  const canvas = new Proxy({}, {get: () => noop});
  const element = id => nodes[id] ||= {
    value:'', options:[], style:{}, classList:{toggle:noop}, addEventListener:noop,
    querySelector:element, querySelectorAll:() => [], width:1100,
    getBoundingClientRect:() => ({width:1100}), getContext:() => canvas,
  };
  const scripts = [];
  const scope = vm.createContext({URLSearchParams, location:{search:'?twin=' + twin + query},
    document:{head:{appendChild:s => scripts.push(s)}, createElement:() => ({}),
      getElementById:element, querySelector:q => element(q.match(/value="([^"]+)"/)[1]),
      querySelectorAll:q => q.startsWith('#mitig input') ? checks.filter(i => !q.endsWith(':checked') || i.checked) : []}});
  scope.window = scope;
  vm.runInContext(read('data/source_options.js'), scope);
  page.runInContext(scope);
  assert.equal(scripts[0].src, '../data/noise-' + twin + '.js');
  vm.runInContext(read(scripts[0].src.slice(3)), scope);
  const checks = scope.NOISE.mitigations.map(m => Object.assign(element(m.id), {value:m.id}));
  scripts[0].onload();
  assert.ok(scope.__ready);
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
assert.match(xai.nodes.homepoint.textContent, /59 m from the modeled fence.*69\.8 dB/);
assert.match(xai.nodes.kinds.innerHTML, /70 dB\(A\)/);
assert.doesNotMatch(xai.nodes.kinds.innerHTML, /54 dB\(A\)/);
for (const id of ['dowagiac-mi','great-oak-aws-manassas']) {
  const {nodes} = render(id);
  assert.match(nodes.homepoint.textContent, /modeled total/);
  assert.match(nodes.kinds.innerHTML, /No source breakdown/);
  assert.ok(nodes.srcset.disabled);
  assert.equal(nodes.srcwhat.innerHTML, '');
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
