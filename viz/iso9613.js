/* ISO 9613-2 octave-band acoustic screening engine, proposal sizer, and municipal ordinance evaluator.
 * Matches tools/noise.py and tools/screen_proposal.py (63 Hz - 8 kHz).
 * Zero dependencies; exposes window.ISO9613 in browsers and module.exports in Node.js.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.ISO9613 = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  const BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000];
  const AW = [-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1];
  const CW = [-0.8, -0.2, 0.0, 0.0, 0.0, -0.2, -0.8, -3.0];
  const ALPHA = [0.1, 0.4, 1.0, 1.9, 3.7, 9.7, 32.8, 117.0]; // dB/km, ISO 9613-1 at 10 C, 70% RH
  const FOL_SHORT = [0, 0, 1, 1, 1, 1, 2, 3];
  const FOL_PER_M = [0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.09, 0.12];
  const LAM = BANDS.map(f => 340.0 / f);
  const RX_H = 1.5;
  const FT_PER_M = 3.28084;

  const SHAPES = {
    engine: [8, 6, 2, 0, -2, -5, -10, -16],
    exhaust: [12, 10, 4, 0, -4, -8, -14, -20],
    fan: [4, 3, 1, 0, -1, -4, -8, -14],
    turbine: [6, 4, 2, 0, -1, -2, -2, -6],
    hum: [-4, 8, 4, 2, -6, -12, -18, -24],
    chiller_cc: [-3, 4, -1, 0, 1, -3, -7, -12],
    gen_cc: [11, 10, 0, 0, -1, -4, -2, -3],
  };

  // Matches data/noise_sources.json plus a water-cooled tower estimate.
  const KINDS = {
    diesel: {
      name: 'Diesel standby generator (2-3 MW, enclosed)',
      std: 111, quiet: 101, confidence: 'reported',
      parts: [[3.0, 'gen_cc', -3.0], [6.5, 'gen_cc', -3.0]],
    },
    gas_recip: {
      name: 'Gas engine generator (~3.3 MW, containerised)',
      std: 108, quiet: 98, confidence: 'reported',
      parts: [[3.0, 'engine', -4.8], [4.5, 'fan', -4.8], [8.0, 'exhaust', -4.8]],
    },
    gas_turbine: {
      name: 'Gas turbine package (~6 MW)',
      std: 111, quiet: 101, confidence: 'estimate',
      parts: [[3.5, 'turbine', -3.0], [12.0, 'exhaust', -3.0]],
    },
    chiller: {
      name: 'Air-cooled free-cooling chiller (~1.1 MW)',
      std: 99, quiet: 93, confidence: 'confirmed',
      parts: [[2.9, 'chiller_cc', 0.0]],
    },
    drycooler: {
      name: 'Adiabatic dry cooler (~1.0 MW)',
      std: 96, quiet: 90, confidence: 'estimate',
      parts: [[2.9, 'chiller_cc', 0.0]],
    },
    tower: {
      name: 'Water-cooled cooling tower cell (~2 MW)',
      std: 94, quiet: 88, confidence: 'estimate',
      parts: [[4.0, 'fan', 0.0]],
    },
    xfmr: {
      name: 'MV/LV transformer (2.5-3 MVA)',
      std: 79, quiet: 75, confidence: 'confirmed',
      parts: [[1.5, 'hum', 0.0]],
    },
  };

  const METHODS = {
    iso: { label: 'ISO 9613-2 simplified ground (eq. 10) + D_omega', ground: 'alt', G: null, adj: 0.0 },
    lbnl: { label: 'LBNL loudest hour (general ground G = 0.5, +2 dB)', ground: 'gen', G: 0.5, adj: 2.0 },
    hard: { label: 'Hard-ground worst case (general ground G = 0)', ground: 'gen', G: 0.0, adj: 0.0 },
  };

  const ORDINANCE_TEMPLATES = [
    {
      id: 'pwc-va',
      name: 'Illustrative 60/55 profile with C-weighted cap',
      source_status: 'unverified_illustrative',
      day_dba: 60, night_dba: 55, max_dbc: 65, max_ca_gap: 15,
      tonal_penalty: 0, setback_m: 152, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: true,
      note: 'Illustrative inputs: 60 dB(A) day / 55 dB(A) night, a C-weighted cap, and a modeled equipment setback. No adopted ordinance is established by this preset.',
    },
    {
      id: 'loudoun-va',
      name: 'Illustrative 55/55 profile without C-weighted cap',
      source_status: 'unverified_illustrative',
      day_dba: 55, night_dba: 55, max_dbc: null, max_ca_gap: 15,
      tonal_penalty: 0, setback_m: 61, measurement_point: 'property_line',
      gen_test_rule: 'exempt', baseline_required: false,
      note: 'Illustrative inputs: 55 dB(A) day and night, no C-weighted cap, and generator exemptions. Verify a primary instrument before using real legal limits.',
    },
    {
      id: 'phoenix-az',
      name: 'Illustrative 55/45 profile with tonal adjustment',
      source_status: 'unverified_illustrative',
      day_dba: 55, night_dba: 45, max_dbc: 60, max_ca_gap: 15,
      tonal_penalty: 5, setback_m: 152, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: true,
      note: 'Illustrative inputs: 45 dB(A) at night, 55 dB(A) by day, and a tonal adjustment. This does not combine or establish any jurisdiction’s adopted law.',
    },
    {
      id: 'wa-mn-nj',
      name: 'Illustrative 60/50 profile with C-weighted cap',
      source_status: 'unverified_illustrative',
      day_dba: 60, night_dba: 50, max_dbc: 65, max_ca_gap: 15,
      tonal_penalty: 0, setback_m: 91, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: false,
      note: 'Illustrative inputs: 50 dB(A) at night and 60 dB(A) by day. No shared state-law standard is asserted.',
    },
    {
      id: 'weld-co-2026',
      name: 'Illustrative 65 dB(C) cap profile (2026 C-weighted pattern)',
      source_status: 'unverified_illustrative',
      day_dba: 60, night_dba: 55, max_dbc: 65, max_ca_gap: 15,
      tonal_penalty: 0, setback_m: 152, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: true,
      measurement_protocol: 'C-weighted cap (65 dB(C)) at property line; dB(A) and setback fields are illustrative defaults. Verify primary ordinance text.',
      note: 'Illustrative C-weighted profile inspired by 2026 65 dB(C) data center rules (e.g. Weld County CO Ord. 2026-01). Day/night dB(A) and setback fields are illustrative; verify enacted ordinance.',
    },
    {
      id: 'franklin-in-draft',
      name: 'Illustrative 50 dB(A) / 65 dB(C) night + C-A < 15 dB profile',
      source_status: 'unverified_illustrative',
      day_dba: 60, night_dba: 50, max_dbc: 65, max_ca_gap: 15,
      tonal_penalty: 5, setback_m: 152, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: true,
      measurement_protocol: 'Property-line dB(A) and dB(C) with C-A < 15 dB low-frequency check (illustrative 2026 draft pattern).',
      note: 'Illustrative profile modeled on reported 2026 draft terms (50 dB(A) / 65 dB(C) night, C-A < 15 dB). Not an enacted ordinance; verify local code.',
    },
    {
      id: 'dowagiac-mi-2026',
      name: 'Illustrative 65/55 dB(A) industrial boundary profile',
      source_status: 'unverified_illustrative',
      day_dba: 65, night_dba: 55, max_dbc: null, max_ca_gap: 15,
      tonal_penalty: 0, setback_m: 91, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: false,
      measurement_protocol: '65 dB(A) daytime / 55 dB(A) nighttime industrial boundary rule (illustrative); verify averaging interval and weighting protocol.',
      note: 'Illustrative 65 day / 55 night dB(A) industrial profile. Verify primary municipal ordinance text before applying.',
    },
    {
      id: 'protective-model',
      name: 'Hypothetical protective profile',
      source_status: 'hypothetical',
      day_dba: 55, night_dba: 45, max_dbc: 60, max_ca_gap: 15,
      tonal_penalty: 5, setback_m: 305, measurement_point: 'property_line',
      gen_test_rule: 'daytime_only', baseline_required: true,
      measurement_protocol: '15-min LAeq and LCeq at receiving property line (ANSI/ASA S12.9), pre-construction ambient baseline + post-CO full-load test.',
      note: 'Combines 45 dB(A) night cap, 60 dB(C) low-frequency cap, +5 dB tonal penalty, 1,000 ft setback, pre-construction baseline, and post-CO audit.',
    },
  ];

  const FACILITY_PRESETS = [
    { id: 'edge-10', label: '10 MW Enterprise / AI Hall', it_mw: 10, buildings: 1, height_m: 11, cooling: 'chiller', mode: 'grid', fence_margin_m: 25 },
    { id: 'colo-50', label: '50 MW Regional Colocation', it_mw: 50, buildings: 2, height_m: 13, cooling: 'chiller', mode: 'grid', fence_margin_m: 35 },
    { id: 'ai-150', label: '150 MW AI Campus (3 halls)', it_mw: 150, buildings: 3, height_m: 15, cooling: 'drycooler', mode: 'grid', fence_margin_m: 45 },
    { id: 'hyper-500', label: '500 MW Hyperscale Campus', it_mw: 500, buildings: 6, height_m: 16, cooling: 'drycooler', mode: 'grid', fence_margin_m: 60 },
    { id: 'gas-150', label: '150 MW Off-Grid Gas Turbines', it_mw: 150, buildings: 3, height_m: 15, cooling: 'chiller', mode: 'gas_turbine', fence_margin_m: 50 },
  ];

  function spectrum(shape, lwa) {
    const rel = SHAPES[shape] || SHAPES.chiller_cc;
    let s = 0;
    for (let i = 0; i < 8; i++) s += Math.pow(10, (rel[i] + AW[i]) / 10);
    const a = 10 * Math.log10(s);
    return rel.map(r => lwa - a + r);
  }

  function rect(x0, z0, x1, z1) {
    return [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
  }

  function crossings(ax, az, bx, bz, pts) {
    const ts = [];
    const n = pts.length;
    const edges = n > 2 ? n : 1;
    const rx = bx - ax, rz = bz - az;
    for (let i = 0; i < edges; i++) {
      const p = pts[i], q = pts[(i + 1) % n];
      const sx = q[0] - p[0], sz = q[1] - p[1];
      const den = rx * sz - rz * sx;
      if (Math.abs(den) < 1e-9) continue;
      const t = ((p[0] - ax) * sz - (p[1] - az) * sx) / den;
      const u = ((p[0] - ax) * rz - (p[1] - az) * rx) / den;
      if (t > 1e-6 && t < 1 - 1e-6 && u > 1e-6 && u < 1 - 1e-6) ts.push(t);
    }
    return ts;
  }

  function hull(points) {
    const uniq = [];
    const seen = new Set();
    for (const p of points) {
      const k = p[0] + ',' + p[1];
      if (!seen.has(k)) { seen.add(k); uniq.push(p); }
    }
    uniq.sort((a, b) => a[0] !== b[0] ? a[0] - b[0] : a[1] - b[1]);
    if (uniq.length < 3) return uniq;
    const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lower = [], upper = [];
    for (const p of uniq) {
      while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
      lower.push(p);
    }
    for (let i = uniq.length - 1; i >= 0; i--) {
      const p = uniq[i];
      while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
      upper.push(p);
    }
    return lower.slice(0, -1).concat(upper.slice(0, -1));
  }

  function sidePaths(S, R, pts, others) {
    const hl = hull([S, R].concat(pts));
    const idx = p => hl.findIndex(q => q[0] === p[0] && q[1] === p[1]);
    const i = idx(S), j = idx(R), n = hl.length;
    if (i < 0 || j < 0) return [];
    const out = [];
    for (const step of [1, -1]) {
      const chain = [S];
      let k = i;
      while (k !== j) {
        k = (k + step + n) % n;
        chain.push(hl[k]);
      }
      if (chain.length < 3) continue;
      let blocked = false;
      let dist = 0;
      for (let m = 0; m < chain.length - 1; m++) {
        const a = chain[m], b = chain[m + 1];
        for (const o of others) {
          if (crossings(a[0], a[1], b[0], b[1], o.pts).length) { blocked = true; break; }
        }
        if (blocked) break;
        dist += Math.hypot(b[0] - a[0], b[1] - a[1]);
      }
      if (!blocked) out.push(dist);
    }
    return out;
  }

  function barrierLoss(sx, sz, sh, rx, rz, dp, d3, b, others) {
    const ts = crossings(sx, sz, rx, rz, b.pts);
    if (!ts.length) return null;
    let t1 = Math.min(...ts), t2 = Math.max(...ts);
    if (b.e > 0 && b.pts.length === 2) {
      t1 = Math.max(0.0, t1 - b.e / 2 / dp);
      t2 = Math.min(1.0, t2 + b.e / 2 / dp);
    }
    const H = b.h;
    const e = (t2 - t1) * dp;
    const d1 = Math.hypot(t1 * dp, H - sh);
    const d2 = Math.hypot((1 - t2) * dp, H - RX_H);
    let z = d1 + e + d2 - d3;
    if (H <= sh + (RX_H - sh) * t1 && H <= sh + (RX_H - sh) * t2) z = -z;
    const cap = e > 0.1 ? 25.0 : 20.0;
    const sides = sidePaths([sx, sz], [rx, rz], b.pts, others).map(L => Math.hypot(L, sh - RX_H) - d3);
    const loss = new Array(8);
    for (let i = 0; i < 8; i++) {
      const lam = LAM[i];
      const c3 = e <= 0.1 ? 1.0 : (1 + Math.pow(5 * lam / e, 2)) / (1 / 3 + Math.pow(5 * lam / e, 2));
      const kmet = z > 0 ? Math.exp(-Math.sqrt(d1 * d2 * d3 / (2 * z)) / 2000) : 1.0;
      const top = Math.min(cap, 10 * Math.log10(Math.max(1.0, 3 + (20 / lam) * c3 * z * kmet)));
      let energy = Math.pow(10, -top / 10);
      for (const zs of sides) {
        energy += Math.pow(10, -Math.min(20.0, 10 * Math.log10(Math.max(1.0, 3 + (20 / lam) * zs))) / 10);
      }
      loss[i] = Math.max(0.0, -10 * Math.log10(energy));
    }
    return loss;
  }

  function clipLen(ax, az, bx, bz, r) {
    const x0 = r[0][0], z0 = r[0][1], x1 = r[2][0], z1 = r[2][1];
    let t0 = 0.0, t1 = 1.0;
    const dx = bx - ax, dz = bz - az;
    const checks = [[-dx, ax - x0], [dx, x1 - ax], [-dz, az - z0], [dz, z1 - az]];
    for (const [p, q] of checks) {
      if (Math.abs(p) < 1e-12) { if (q < 0) return 0.0; continue; }
      const t = q / p;
      if (p < 0) t0 = Math.max(t0, t); else t1 = Math.min(t1, t);
    }
    return Math.max(0.0, t1 - t0) * Math.hypot(dx, dz);
  }

  function agrGeneral(hs, hr, dp, G) {
    const e50 = 1 - Math.exp(-dp / 50);
    const a = h => 1.5 + 3.0 * Math.exp(-0.12 * Math.pow(h - 5, 2)) * e50 + 5.7 * Math.exp(-0.09 * h * h) * (1 - Math.exp(-2.8e-6 * dp * dp));
    const b = h => 1.5 + 8.6 * Math.exp(-0.09 * h * h) * e50;
    const c = h => 1.5 + 14.0 * Math.exp(-0.46 * h * h) * e50;
    const d = h => 1.5 + 5.0 * Math.exp(-0.9 * h * h) * e50;
    const region = h => [-1.5, -1.5 + G * a(h), -1.5 + G * b(h), -1.5 + G * c(h), -1.5 + G * d(h), -1.5 * (1 - G), -1.5 * (1 - G), -1.5 * (1 - G)];
    const q = dp <= 30 * (hs + hr) ? 0.0 : 1 - 30 * (hs + hr) / dp;
    const s = region(hs), r = region(hr);
    const out = new Array(8);
    for (let i = 0; i < 8; i++) out[i] = s[i] + r[i] + (i === 0 ? -3 * q : -3 * q * (1 - G));
    return out;
  }

  function pathTerms(rx, rz, src, barriers, veg, method) {
    const [kind, sx, sz, sh, lw] = src;
    const dp = Math.max(1.0, Math.hypot(rx - sx, rz - sz));
    const d3 = Math.hypot(dp, sh - RX_H);
    const div = 20 * Math.log10(d3) + 11;
    const ground = Math.max(0.0, 4.8 - ((sh + RX_H) / dp) * (17 + 300 / dp));
    let dom = 10 * Math.log10(1 + (dp * dp + Math.pow(sh - RX_H, 2)) / (dp * dp + Math.pow(sh + RX_H, 2)));
    let screen = null;
    for (let bi = 0; bi < barriers.length; bi++) {
      const b = barriers[bi];
      if (Math.max(sx, rx) < b.x0 || Math.min(sx, rx) > b.x1 || Math.max(sz, rz) < b.z0 || Math.min(sz, rz) > b.z1) continue;
      const others = barriers.filter((_, oi) => oi !== bi);
      const loss = barrierLoss(sx, sz, sh, rx, rz, dp, d3, b, others);
      if (loss) screen = screen ? screen.map((v, i) => Math.max(v, loss[i])) : loss;
    }
    let df = 0;
    for (const r of veg) df += clipLen(sx, sz, rx, rz, r);
    df = Math.min(200.0, df);
    const M = METHODS[method] || METHODS.iso;
    const atm = new Array(8), gb = new Array(8), fol = new Array(8), lp = new Array(8);
    let ag = null;
    if (M.ground === 'gen') { ag = agrGeneral(sh, RX_H, dp, M.G); dom = 0.0; }
    let screened = false;
    for (let i = 0; i < 8; i++) {
      atm[i] = ALPHA[i] * d3 / 1000;
      if (M.ground === 'gen') {
        gb[i] = screen ? Math.max(ag[i], screen[i]) : ag[i];
      } else {
        gb[i] = Math.max(ground, screen ? screen[i] : 0.0);
      }
      if (screen && screen[i] > (M.ground === 'gen' ? ag[i] : ground)) screened = true;
      fol[i] = df < 10 ? 0.0 : df < 20 ? FOL_SHORT[i] : FOL_PER_M[i] * df;
      lp[i] = lw[i] + dom + M.adj - div - atm[i] - gb[i] - fol[i];
    }
    return { kind, h: sh, d: d3, lw, dom, div, atm, gb, fol, df, lp, screened };
  }

  function levelAt(rx, rz, srcs, barriers, veg, method) {
    let aSum = 0, cSum = 0;
    const bandE = new Array(8).fill(0);
    const byKind = {};
    for (const src of srcs) {
      const lp = pathTerms(rx, rz, src, barriers, veg, method).lp;
      let aE = 0, cE = 0;
      for (let i = 0; i < 8; i++) {
        bandE[i] += Math.pow(10, lp[i] / 10);
        aE += Math.pow(10, (lp[i] + AW[i]) / 10);
        cE += Math.pow(10, (lp[i] + CW[i]) / 10);
      }
      aSum += aE; cSum += cE;
      byKind[src[0]] = (byKind[src[0]] || 0) + aE;
    }
    const db = e => (e > 0 ? Math.round(100 * Math.log10(e)) / 10 : 0.0);
    const kindDb = {};
    let top = null, topV = -1;
    for (const [k, v] of Object.entries(byKind)) {
      kindDb[k] = db(v);
      if (v > topV) { topV = v; top = k; }
    }
    const dba = db(aSum), dbc = db(cSum);
    return {
      dba, dbc,
      ca_gap: Math.round((dbc - dba) * 10) / 10,
      bands: bandE.map(e => (e > 0 ? Math.round(100 * Math.log10(e)) / 10 : 0.0)),
      by_kind: kindDb,
      top,
    };
  }

  function addBbox(b) {
    const xs = b.pts.map(p => p[0]), zs = b.pts.map(p => p[1]);
    return Object.assign({}, b, { x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs) });
  }

  function ring(x0, z0, x1, z1, h, off) {
    const c = rect(x0 - off, z0 - off, x1 + off, z1 + off);
    return [0, 1, 2, 3].map(i => addBbox({ kind: 'wall', pts: [c[i], c[(i + 1) % 4]], h, e: 0.0 }));
  }

  /**
   * Build a parametric site layout (buildings, fence, equipment sources, barriers, foliage)
   * from a data center proposal object.
   */
  function buildProposalSite(cfg) {
    const it_mw = Math.max(1, Number(cfg.it_mw) || 50);
    const footprint_m2 = Math.max(500, Number(cfg.footprint_m2) || Math.round(it_mw * 333));
    const buildings = Math.max(1, Math.min(12, Math.round(Number(cfg.buildings) || (it_mw <= 25 ? 1 : it_mw <= 80 ? 2 : it_mw <= 200 ? 3 : 6))));
    const height_m = Math.max(6, Math.min(35, Number(cfg.height_m) || 13));
    const fence_margin_m = Math.max(10, Math.min(200, Number(cfg.fence_margin_m) || 35));
    const cooling = cfg.cooling || 'chiller';
    const mode = cfg.mode || 'grid';
    const layout = cfg.layout || 'standard';
    const mit = Object.assign({
      quiet: false, night: false, wall: false, berm: false, veg: false, courtyard: false,
      wall_height_m: 6, berm_height_m: 5,
    }, cfg.mitigations || {});

    // Arrange buildings in a compact grid of 2:1 aspect halls, or as a perimeter ring for 'inner' layout
    const cols = Math.ceil(Math.sqrt(buildings));
    const rows = Math.ceil(buildings / cols);
    const areaEach = footprint_m2 / buildings;
    const bw = Math.sqrt(areaEach * 1.6);
    const bd = areaEach / bw;
    const gap = 22;
    const totalW = cols * bw + (cols - 1) * gap;
    const totalD = rows * bd + (rows - 1) * gap;

    const bldgs = [];
    if (layout === 'inner') {
      // Perimeter hall ring enclosing a central open-sky plant yard, with exact ring thickness preserving footprint_m2:
      // 4*t^2 + 2*(yardW + yardD)*t = footprint_m2
      const yardW = Math.max(76, totalW * 0.65);
      const yardD = Math.max(56, totalD * 0.60);
      const pSum = yardW + yardD;
      const shellT = (-pSum + Math.sqrt(pSum * pSum + 4 * footprint_m2)) / 4;
      bldgs.push(
        [-yardW / 2 - shellT, -yardD / 2 - shellT, -yardW / 2, yardD / 2 + shellT],
        [yardW / 2, -yardD / 2 - shellT, yardW / 2 + shellT, yardD / 2 + shellT],
        [-yardW / 2, yardD / 2, yardW / 2, yardD / 2 + shellT],
        [-yardW / 2, -yardD / 2 - shellT, yardW / 2, -yardD / 2]
      );
    } else {
      for (let i = 0; i < buildings; i++) {
        const r = Math.floor(i / cols), c = i % cols;
        const x0 = -totalW / 2 + c * (bw + gap);
        const z0 = -totalD / 2 + r * (bd + gap);
        bldgs.push([x0, z0, x0 + bw, z0 + bd]);
      }
    }
    const bx0 = Math.min(...bldgs.map(b => b[0])), bz0 = Math.min(...bldgs.map(b => b[1]));
    const bx1 = Math.max(...bldgs.map(b => b[2])), bz1 = Math.max(...bldgs.map(b => b[3]));

    // Equipment counts (auto-sized from IT MW unless overridden in expert mode)
    const coolLoad = it_mw * 1.15;
    let nChiller = 0, nDry = 0, nTower = 0;
    if (cooling === 'chiller') nChiller = Math.max(2, Math.ceil(coolLoad / 1.1));
    else if (cooling === 'drycooler') nDry = Math.max(2, Math.ceil(coolLoad / 1.0));
    else if (cooling === 'hybrid') { nChiller = Math.max(1, Math.ceil(coolLoad * 0.5 / 1.1)); nDry = Math.max(1, Math.ceil(coolLoad * 0.5 / 1.0)); }
    else if (cooling === 'tower') nTower = Math.max(2, Math.ceil(coolLoad / 2.0));
    if (cfg.chiller_count != null && cfg.chiller_count !== '') nChiller = Math.max(0, Math.round(Number(cfg.chiller_count)));
    if (cfg.drycooler_count != null && cfg.drycooler_count !== '') nDry = Math.max(0, Math.round(Number(cfg.drycooler_count)));
    if (cfg.tower_count != null && cfg.tower_count !== '') nTower = Math.max(0, Math.round(Number(cfg.tower_count)));

    const nXfmr = cfg.xfmr_count != null && cfg.xfmr_count !== '' ? Math.max(0, Math.round(Number(cfg.xfmr_count))) : Math.max(2, Math.ceil(it_mw / 2.5));
    const nDiesel = cfg.gen_count != null && cfg.gen_count !== '' ? Math.max(0, Math.round(Number(cfg.gen_count))) : Math.max(2, Math.ceil(it_mw / 2.5) + 1);
    const nGasRecip = Math.max(1, Math.ceil(it_mw / 3.3));
    const nGasTurb = Math.max(1, Math.ceil(it_mw / 6.0));

    // Place cooling on east yard, generation on west yard, transformers along south/west edge
    // To keep browser & batch computation fast for 500 MW campuses, group large identical arrays into
    // equivalent acoustic clusters (<= 16 source points per kind) with +10 log10(units_per_point) dB.
    const innerHalfW = Math.max(76, totalW * 0.65) / 2;
    const innerHalfD = Math.max(56, totalD * 0.60) / 2;
    const colStep = layout === 'inner' ? 6 : 12;
    function placeLine(n, xBase, z0, z1, colsMax) {
      if (n <= 0) return [];
      const maxPts = 16;
      const ptsCount = Math.min(n, maxPts);
      const gainDb = 10 * Math.log10(n / ptsCount);
      const pts = [];
      const nCols = ptsCount > 8 ? 2 : 1;
      const perCol = Math.ceil(ptsCount / nCols);
      for (let i = 0; i < ptsCount; i++) {
        const col = Math.floor(i / perCol);
        const row = i % perCol;
        const frac = perCol > 1 ? row / (perCol - 1) : 0.5;
        let x = xBase + (colsMax < 0 ? -col * colStep : col * colStep);
        if (layout === 'inner') x = Math.max(-innerHalfW + 4, Math.min(innerHalfW - 4, x));
        const z = z0 + frac * (z1 - z0);
        pts.push([x, z, gainDb]);
      }
      return pts;
    }

    const coolPts = [];
    const eastX = layout === 'far' ? (bx0 - 16) : layout === 'inner' ? 6 : (bx1 + 12);
    const coolDir = layout === 'far' ? -1 : 1;
    const westX = layout === 'far' ? (bx0 - 32) : layout === 'inner' ? -8 : (bx0 - 16);
    const pz0 = layout === 'inner' ? (-innerHalfD + 6) : (bz0 + 4);
    const pz1 = layout === 'inner' ? (innerHalfD - 6) : (bz1 - 4);
    if (nChiller > 0) placeLine(nChiller, eastX, pz0, pz1, coolDir).forEach(p => coolPts.push(['chiller', p[0], p[1], p[2]]));
    if (nDry > 0) placeLine(nDry, eastX + (nChiller > 0 ? (layout === 'inner' ? 12 : 14) * coolDir : 0), pz0, pz1, coolDir).forEach(p => coolPts.push(['drycooler', p[0], p[1], p[2]]));
    if (nTower > 0) placeLine(nTower, eastX, pz0, pz1, coolDir).forEach(p => coolPts.push(['tower', p[0], p[1], p[2]]));
    const xfmrPts = placeLine(nXfmr, layout === 'inner' ? 0 : (bx0 - 6), pz0, pz1, -1).map(p => ['xfmr', p[0], p[1], p[2]]);

    const genPts = [];
    if (mode === 'test' && nDiesel > 0) {
      genPts.push(['diesel', westX, (pz0 + pz1) / 2, 0]);
    } else if (mode === 'outage' && nDiesel > 0) {
      placeLine(nDiesel, westX, pz0, pz1, -1).forEach(p => genPts.push(['diesel', p[0], p[1], p[2]]));
    } else if (mode === 'gas_recip') {
      placeLine(nGasRecip, westX - (layout === 'inner' ? 4 : 8), pz0, pz1, -1).forEach(p => genPts.push(['gas_recip', p[0], p[1], p[2]]));
    } else if (mode === 'gas_turbine') {
      placeLine(nGasTurb, westX - (layout === 'inner' ? 4 : 8), pz0, pz1, -1).forEach(p => genPts.push(['gas_turbine', p[0], p[1], p[2]]));
    }

    const allEquip = coolPts.concat(xfmrPts, genPts);
    const ex0 = Math.min(bx0, ...allEquip.map(p => p[1])) - 8;
    const ex1 = Math.max(bx1, ...allEquip.map(p => p[1])) + 8;
    const ez0 = Math.min(bz0, ...allEquip.map(p => p[2])) - 8;
    const ez1 = Math.max(bz1, ...allEquip.map(p => p[2])) + 8;
    const fence = [ex0 - fence_margin_m, ez0 - fence_margin_m, ex1 + fence_margin_m, ez1 + fence_margin_m];

    // Barriers
    const barriers = bldgs.map(b => addBbox({ kind: 'building', pts: rect(b[0], b[1], b[2], b[3]), h: height_m, e: 1.0 }));
    const veg = [];
    const wallH = Math.max(2, Number(mit.wall_height_m) || 6);
    const bermH = Math.max(2, Number(mit.berm_height_m) || 5);

    if (mit.wall) {
      if (coolPts.length) {
        const cx0 = Math.min(...coolPts.map(p => p[1])), cx1 = Math.max(...coolPts.map(p => p[1]));
        const cz0 = Math.min(...coolPts.map(p => p[2])), cz1 = Math.max(...coolPts.map(p => p[2]));
        barriers.push(...ring(cx0, cz0, cx1, cz1, wallH, 4.0));
      }
      if (!mit.courtyard && genPts.length) {
        const gx0 = Math.min(...genPts.map(p => p[1])), gx1 = Math.max(...genPts.map(p => p[1]));
        const gz0 = Math.min(...genPts.map(p => p[2])), gz1 = Math.max(...genPts.map(p => p[2]));
        barriers.push(...ring(gx0, gz0, gx1, gz1, wallH, 4.0));
      }
    }
    if (mit.courtyard && genPts.length) {
      const gx0 = Math.min(...genPts.map(p => p[1])) - 6;
      const gz0 = bz0 - 4, gz1 = bz1 + 4;
      barriers.push(
        addBbox({ kind: 'building', pts: rect(gx0 - 8, gz0 - 8, gx0, gz1 + 8), h: height_m, e: 1.0 }),
        addBbox({ kind: 'building', pts: rect(gx0, gz0 - 8, bx0, gz0), h: height_m, e: 1.0 }),
        addBbox({ kind: 'building', pts: rect(gx0, gz1, bx0, gz1 + 8), h: height_m, e: 1.0 })
      );
    }
    if (mit.berm) {
      const c = rect(fence[0], fence[1], fence[2], fence[3]);
      for (const [a, b] of [[0, 1], [1, 2], [2, 3], [3, 0]]) {
        barriers.push(addBbox({ kind: 'berm', pts: [c[a], c[b]], h: bermH, e: 2.0 }));
      }
    }
    if (mit.veg) {
      const d = 30.0;
      veg.push(
        rect(fence[0] - d, fence[1] - d, fence[2] + d, fence[1]),
        rect(fence[0] - d, fence[3], fence[2] + d, fence[3] + d),
        rect(fence[0] - d, fence[1], fence[0], fence[3]),
        rect(fence[2], fence[1], fence[2] + d, fence[3])
      );
    }

    // Build acoustic source list
    const grade = mit.quiet ? 'quiet' : 'std';
    const nightAdj = mit.night ? -4.0 : 0.0;
    const lwOverride = cfg.lw_override || {};
    const srcs = [];
    for (const [kind, x, z, clusterGain] of allEquip) {
      const k = KINDS[kind];
      const inCourt = (layout === 'inner') || (mit.courtyard && (kind === 'diesel' || kind === 'gas_recip' || kind === 'gas_turbine'));
      const baseLw = lwOverride[kind] != null && lwOverride[kind] !== '' ? Number(lwOverride[kind]) : k[grade];
      for (const [h, shape, rel] of k.parts) {
        const refl = inCourt && h < height_m ? 3.0 : 0.0;
        const coolAdj = (kind === 'chiller' || kind === 'drycooler' || kind === 'tower') ? nightAdj : 0.0;
        const lw = spectrum(shape, baseLw + rel + clusterGain + refl + coolAdj);
        srcs.push([kind, x, z, h, lw]);
      }
    }

    const installedGenPts = (mode === 'gas_recip' || mode === 'gas_turbine')
      ? genPts
      : (nDiesel > 0 ? placeLine(nDiesel, westX, pz0, pz1, -1).map(p => ['diesel', p[0], p[1], p[2]]) : []);
    const installedEquipPoints = coolPts.concat(installedGenPts);

    return {
      summary: {
        it_mw, footprint_m2, buildings, height_m, cooling, mode, layout,
        counts: { chiller: nChiller, drycooler: nDry, tower: nTower, xfmr: nXfmr, diesel: nDiesel, gas_recip: nGasRecip, gas_turbine: nGasTurb },
      },
      buildings: bldgs,
      fence,
      barriers,
      veg,
      srcs,
      equipPoints: allEquip,
      installedEquipPoints,
    };
  }

  /**
   * Compute directional setback profiles (W, E, N, S) from fence out to maxDist in step m increments.
   */
  function computeProfiles(site, method, maxDist, step) {
    maxDist = maxDist || 1500;
    step = step || 25;
    const f = site.fence;
    const cx = (f[0] + f[2]) / 2, cz = (f[1] + f[3]) / 2;
    const ds = [];
    for (let d = 0; d <= maxDist; d += step) ds.push(d);
    const profiles = { W: [], E: [], N: [], S: [] };
    const profilesC = { W: [], E: [], N: [], S: [] };
    for (const d of ds) {
      const pts = { W: [f[0] - d, cz], E: [f[2] + d, cz], N: [cx, f[3] + d], S: [cx, f[1] - d] };
      for (const sd of ['W', 'E', 'N', 'S']) {
        const lv = levelAt(pts[sd][0], pts[sd][1], site.srcs, site.barriers, site.veg, method);
        profiles[sd].push(lv.dba);
        profilesC[sd].push(lv.dbc);
      }
    }
    return { ds, dba: profiles, dbc: profilesC };
  }

  function setbackForLimit(ds, prof, limit) {
    let k = prof.length;
    while (k > 0 && prof[k - 1] <= limit) k--;
    return k === prof.length ? Infinity : ds[k];
  }

  /**
   * Evaluate supplied receiver levels against custom numeric rules. This does not verify
   * adopted law, testing schedules, notices, baseline studies, or post-construction audits.
   */
  function evaluateOrdinance(profiles, receiverLevels, ordinance) {
    const ord = Object.assign({
      day_dba: 60, night_dba: 50, max_dbc: null, max_ca_gap: 15,
      tonal_penalty: 0, setback_m: null,
    }, ordinance || {});
    for (const key of ['day_dba', 'night_dba', 'max_ca_gap', 'tonal_penalty']) {
      if (!Number.isFinite(ord[key])) throw new TypeError('Ordinance field must be finite: ' + key);
    }
    for (const key of ['max_dbc', 'setback_m']) {
      if (ord[key] != null && !Number.isFinite(ord[key])) throw new TypeError('Ordinance field must be finite or null: ' + key);
    }
    const pen = Number(ord.tonal_penalty) || 0;
    const effLimitDay = ord.day_dba - pen;
    const effLimitNight = ord.night_dba - pen;

    const sides = ['W', 'E', 'N', 'S'];
    const sbDay = {}, sbNight = {}, sbDbc = {};
    let worstDay = 0, worstNight = 0, worstDbc = 0;
    for (const sd of sides) {
      sbDay[sd] = setbackForLimit(profiles.ds, profiles.dba[sd], effLimitDay);
      sbNight[sd] = setbackForLimit(profiles.ds, profiles.dba[sd], effLimitNight);
      worstDay = Math.max(worstDay, sbDay[sd]);
      worstNight = Math.max(worstNight, sbNight[sd]);
      if (ord.max_dbc != null) {
        sbDbc[sd] = setbackForLimit(profiles.ds, profiles.dbc[sd], ord.max_dbc);
        worstDbc = Math.max(worstDbc, sbDbc[sd]);
      }
    }

    const mode = ord.mode || 'grid';
    const genRule = ord.gen_test_rule || 'daytime_only';
    const isExemptRun = (mode === 'outage' && (genRule === 'exempt' || genRule === 'daytime_only')) || (mode === 'test' && genRule === 'exempt');
    const isDaytimeOnlyRun = mode === 'test' && (genRule === 'daytime_only' || genRule === 'capped');
    const checkSetback = ord.setback_m != null && ord.measurement_point !== 'fence';
    const rxs = (receiverLevels || []).map(r => {
      const effDba = Number.isFinite(r.dba) ? Math.round((r.dba + pen) * 10) / 10 : null;
      const checkDba = isExemptRun ? (Number.isFinite(r.non_exempt_dba) ? Math.round((r.non_exempt_dba + pen) * 10) / 10 : null) : effDba;
      const checkDbc = isExemptRun ? (r.non_exempt_dbc != null ? r.non_exempt_dbc : null) : r.dbc;
      const failDay = checkDba != null && checkDba > ord.day_dba;
      const failNight = !isDaytimeOnlyRun && checkDba != null && checkDba > ord.night_dba;
      const failDbc = !isDaytimeOnlyRun && ord.max_dbc != null && Number.isFinite(checkDbc) && checkDbc > ord.max_dbc;
      const sepDist = r.equip_dist_m != null ? r.equip_dist_m : r.dist_m;
      const failSetback = checkSetback && Number.isFinite(sepDist) && sepDist < ord.setback_m;
      const lfFlag = Number.isFinite(r.ca_gap) && r.ca_gap >= ord.max_ca_gap;
      const incomplete = checkDba == null || (!isDaytimeOnlyRun && ord.max_dbc != null && !Number.isFinite(checkDbc)) || (checkSetback && !Number.isFinite(sepDist));
      return Object.assign({}, r, { eff_dba: effDba, fail_day: failDay, fail_night: failNight, fail_dbc: failDbc, fail_setback: failSetback, lf_flag: lfFlag, incomplete });
    });

    const maxDba = rxs.length ? Math.max(...rxs.map(r => r.dba)) : null;
    const maxEffDba = rxs.length ? Math.max(...rxs.map(r => r.eff_dba)) : null;
    const maxDbc = rxs.length ? Math.max(...rxs.map(r => r.dbc)) : null;
    const maxCaGap = rxs.length ? Math.max(...rxs.map(r => r.ca_gap)) : null;

    const overDay = rxs.filter(r => r.fail_day).length;
    const overNight = rxs.filter(r => r.fail_night).length;
    const overDbc = rxs.filter(r => r.fail_dbc).length;
    const overSetback = rxs.filter(r => r.fail_setback).length;
    const lfCount = rxs.filter(r => r.lf_flag).length;
    const incompleteCount = rxs.filter(r => r.incomplete).length;

    const setbackPass = ord.setback_m == null ? null : (checkSetback ? (overSetback ? false : !rxs.length || incompleteCount ? null : true) : worstNight <= ord.setback_m);
    const hasFailure = overDay > 0 || overNight > 0 || overDbc > 0 || overSetback > 0;
    const overallPass = hasFailure ? false : rxs.length && !incompleteCount ? true : null;

    return {
      ordinance: ord,
      gen_exempt: isExemptRun,
      daytime_only_run: isDaytimeOnlyRun,
      setback_day_m: worstDay,
      setback_night_m: worstNight,
      setback_dbc_m: ord.max_dbc != null ? worstDbc : null,
      by_side_night_m: sbNight,
      setback_meets_rule: setbackPass,
      receivers: rxs,
      counts: { total: rxs.length, over_day: overDay, over_night: overNight, over_dbc: overDbc, over_setback: overSetback, lf_flagged: lfCount, incomplete: incompleteCount },
      max: { dba: maxDba, eff_dba: maxEffDba, dbc: maxDbc, ca_gap: maxCaGap },
      pass: overallPass,
      evaluation_status: overallPass == null ? 'insufficient_data' : hasFailure ? 'fail' : 'pass',
    };
  }

  function formatDist(m, unit) {
    if (m == null) return 'n/a';
    if (!isFinite(m)) return unit === 'ft' ? 'over 4,900 ft' : 'over 1.5 km';
    if (m === 0) return 'at the fence';
    if (unit === 'ft') return Math.round(m * FT_PER_M).toLocaleString('en-US') + ' ft';
    return Math.round(m).toLocaleString('en-US') + ' m';
  }

  return {
    BANDS, AW, CW, ALPHA, LAM, RX_H, FT_PER_M,
    SHAPES, KINDS, METHODS, ORDINANCE_TEMPLATES, FACILITY_PRESETS,
    spectrum, rect, pathTerms, levelAt, buildProposalSite,
    computeProfiles, setbackForLimit, evaluateOrdinance, formatDist,
  };
});
