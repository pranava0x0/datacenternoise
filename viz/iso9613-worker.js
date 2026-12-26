/* Classic Web Worker for ISO 9613-2 proposal screening (grid, profiles, mitigations, receivers, ordinance).
 * Loaded via new Worker('iso9613-worker.js') with zero build step; also exports helpers in Node.js for tests.
 */
'use strict';

(function (root) {
  let ISO = root && root.ISO9613;
  if (!ISO && typeof importScripts === 'function') {
    importScripts('iso9613.js');
    ISO = root.ISO9613;
  } else if (!ISO && typeof require === 'function') {
    ISO = require('./iso9613.js');
  }

  const MIT_STEPS = [
    { id: 'base', label: 'As proposed (no mitigations)', mit: { quiet: false, night: false, wall: false, berm: false, veg: false, courtyard: false } },
    { id: 'quiet', label: '+ Quieter equipment', mit: { quiet: true } },
    { id: 'night', label: '+ Night fan setback (-4 dB)', mit: { night: true } },
    { id: 'wall', label: '+ Acoustic yard walls', mit: { wall: true } },
    { id: 'berm', label: '+ Perimeter earth berm', mit: { berm: true } },
    { id: 'veg', label: '+ 30 m evergreen tree belt', mit: { veg: true } },
    { id: 'all', label: 'All mitigations combined', mit: { quiet: true, night: true, wall: true, berm: true, veg: true, courtyard: false } },
  ];

  function buildReceivers(site, cfg, ord, unit, homes, customRx) {
    const f = site.fence, cx = (f[0] + f[2]) / 2, cz = (f[1] + f[3]) / 2;
    const list = [];
    const custom = customRx || [];
    if (ord && ord.measurement_point === 'fence') {
      // Evaluate directly on all four sides of the data center parcel boundary
      [
        { x: f[0], z: cz, label: 'West parcel boundary (0 m)', kind: 'cardinal' },
        { x: f[2], z: cz, label: 'East parcel boundary (0 m)', kind: 'cardinal' },
        { x: cx, z: f[3], label: 'North parcel boundary (0 m)', kind: 'cardinal' },
        { x: cx, z: f[1], label: 'South parcel boundary (0 m)', kind: 'cardinal' },
      ].forEach(c => list.push(c));
      custom.forEach((c, idx) => list.push({ x: c.x, z: c.z, label: c.label || ('Custom point #' + (idx + 1)), kind: 'custom', cidx: idx }));
      return list;
    }
    // Residential property line or nearest home facade
    const d = cfg.home_dist_m;
    const u = unit || 'ft';
    const cardinals = [
      { x: f[0] - d, z: cz, label: 'West (' + ISO.formatDist(d, u) + ')', kind: 'cardinal' },
      { x: f[2] + d, z: cz, label: 'East (' + ISO.formatDist(d, u) + ')', kind: 'cardinal' },
      { x: cx, z: f[3] + d, label: 'North (' + ISO.formatDist(d, u) + ')', kind: 'cardinal' },
      { x: cx, z: f[1] - d, label: 'South (' + ISO.formatDist(d, u) + ')', kind: 'cardinal' },
    ];
    if (homes && homes.length) {
      homes.forEach(h => list.push({ x: h.x, z: h.z, label: h.label, kind: 'osm' }));
    }
    custom.forEach((c, idx) => list.push({ x: c.x, z: c.z, label: c.label || ('Custom point #' + (idx + 1)), kind: 'custom', cidx: idx }));
    if (!list.length) cardinals.forEach(c => list.push(c));
    return list;
  }

  function distFromFence(x, z, f) {
    const dx = x < f[0] ? f[0] - x : x > f[2] ? x - f[2] : 0;
    const dz = z < f[1] ? f[1] - z : z > f[3] ? z - f[3] : 0;
    return Math.round(Math.hypot(dx, dz));
  }

  function distFromEquip(x, z, installedEquipPoints, f) {
    const regulated = (installedEquipPoints || []).filter(p => p[0] !== 'xfmr');
    if (!regulated.length) return distFromFence(x, z, f);
    return Math.round(Math.min(...regulated.map(p => Math.hypot(x - p[1], z - p[2]))));
  }

  function computeScreen(payload) {
    const cfg = payload.cfg;
    const ord = Object.assign({}, payload.ord, { mode: cfg.mode });
    const unit = payload.unit || 'ft';
    const homes = payload.homes || [];
    const customRx = payload.customRx || [];

    const site = ISO.buildProposalSite(cfg);
    const profiles = ISO.computeProfiles(site, cfg.method, 1500, 25);
    const rxDefs = buildReceivers(site, cfg, ord, unit, homes, customRx);
    const nonExemptSrcs = (cfg.mode === 'outage' || cfg.mode === 'test') ? site.srcs.filter(s => s[0] !== 'diesel') : null;
    const rxLevels = rxDefs.map(r => {
      const lv = ISO.levelAt(r.x, r.z, site.srcs, site.barriers, site.veg, cfg.method);
      const ne = nonExemptSrcs ? ISO.levelAt(r.x, r.z, nonExemptSrcs, site.barriers, site.veg, cfg.method) : null;
      return Object.assign({}, r, lv, {
        non_exempt_dba: ne ? ne.dba : null,
        non_exempt_dbc: ne ? ne.dbc : null,
        dist_m: distFromFence(r.x, r.z, site.fence),
        equip_dist_m: distFromEquip(r.x, r.z, site.installedEquipPoints, site.fence),
      });
    });
    const evalRes = ISO.evaluateOrdinance(profiles, rxLevels, ord);

    // Compute noise grid for canvas (fast 68x52 grid)
    const f = site.fence;
    const span = Math.max(700, Math.max(f[2] - f[0], f[3] - f[1]) + 2 * Math.max(450, cfg.home_dist_m + 150));
    const halfX = span / 2, halfZ = span * 0.38;
    const nx = 68, nz = 52;
    const cx = (f[0] + f[2]) / 2, cz = (f[1] + f[3]) / 2;
    const x0 = cx - halfX, z0 = cz - halfZ;
    const cellX = (2 * halfX) / nx, cellZ = (2 * halfZ) / nz;
    const gridA = new Float32Array(nx * nz);
    const gridC = new Float32Array(nx * nz);
    for (let j = 0; j < nz; j++) {
      const rz = z0 + (j + 0.5) * cellZ;
      for (let i = 0; i < nx; i++) {
        const rx = x0 + (i + 0.5) * cellX;
        const lv = ISO.levelAt(rx, rz, site.srcs, site.barriers, site.veg, cfg.method);
        gridA[j * nx + i] = lv.dba;
        gridC[j * nx + i] = lv.dbc;
      }
    }

    // Mitigation comparison rows
    const mitRows = MIT_STEPS.map(st => {
      const c2 = Object.assign({}, cfg, {
        mitigations: Object.assign({
          wall_height_m: cfg.mitigations.wall_height_m,
          berm_height_m: cfg.mitigations.berm_height_m,
        }, st.mit),
      });
      const s2 = ISO.buildProposalSite(c2);
      const p2 = ISO.computeProfiles(s2, cfg.method, 1500, 50);
      const e2 = ISO.evaluateOrdinance(p2, [], ord);
      return { id: st.id, label: st.label, sbNight: e2.setback_night_m, sbDbc: e2.setback_dbc_m, mit: st.mit };
    });

    return {
      cfg,
      ord,
      site,
      profiles,
      evalRes,
      grid: { nx, nz, x0, z0, cellX, cellZ, gridA, gridC },
      mitRows,
    };
  }

  // Coalesce queued messages if multiple updates arrive while the worker is busy.
  let latestMsg = null;
  let scheduled = false;

  function processLatest() {
    scheduled = false;
    const msg = latestMsg;
    latestMsg = null;
    if (!msg || typeof msg !== 'object') return;
    const id = msg.id;
    try {
      const result = computeScreen(msg.payload || {});
      root.postMessage({ id, result }, [result.grid.gridA.buffer, result.grid.gridC.buffer]);
    } catch (err) {
      root.postMessage({ id, error: err && err.message ? err.message : String(err) });
    }
  }

  if (root && typeof root.postMessage === 'function' && typeof window === 'undefined') {
    root.onmessage = function (e) {
      latestMsg = e && e.data;
      if (!scheduled) {
        scheduled = true;
        setTimeout(processLatest, 0);
      }
    };
  }

  if (typeof module === 'object' && module.exports) {
    module.exports = { computeScreen, buildReceivers, distFromFence, distFromEquip };
  }
  if (root) {
    root.ISO9613_WORKER = { computeScreen, buildReceivers, distFromFence, distFromEquip };
  }
})(typeof self !== 'undefined' ? self : globalThis);
