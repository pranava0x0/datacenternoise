/* Web Audio 8-band octave-band acoustic illustration synthesizer.
 * Plays an uncalibrated, relative-loudness audio preview shaped to a modelled
 * ISO 9613-2 octave-band spectrum (63 Hz - 8 kHz) so municipal staff and residents
 * can hear relative loudness differences (e.g. 45 vs 55 dB(A)) and low-frequency hum.
 * Zero dependencies; exposes window.AURALIZE in browsers and module.exports in Node.js.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.AURALIZE = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  const BANDS = [63, 125, 250, 500, 1000, 2000, 4000, 8000];
  const AW = [-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1];
  const BAND_Q = 1.414; // ~1-octave bandwidth bandpass filter Q

  // A constant-Q bandpass filter passes white-noise RMS proportional to sqrt(f_center).
  // Multiplying by sqrt(1000 / f_center) normalizes all 8 octave bands to equal output RMS
  // for flat white noise before applying the SPL-derived band gain.
  function bandBandwidthNorm(hz) {
    return Math.sqrt(1000.0 / hz);
  }

  // Pure math helper: convert 8 octave-band dB SPL values into safe relative linear gains.
  // Anchored so 70 dB SPL in a band maps near gain ~0.35 and every -10 dB halves perceived loudness.
  function computeBandGains(bands, opts) {
    const o = Object.assign({ anchorDb: 72, maxGain: 0.45 }, opts || {});
    if (!Array.isArray(bands) || bands.length !== 8) {
      throw new Error('Expected 8 octave-band dB values (63 Hz - 8 kHz)');
    }
    const raw = bands.map(db => {
      const v = Number(db);
      if (!Number.isFinite(v) || v <= 0) return 0;
      const g = Math.pow(10, (v - o.anchorDb) / 20);
      return Math.min(o.maxGain, Math.max(0, g));
    });
    // Soft-limit overall RMS so loud 75+ dB cases never clip speakers
    const rms = Math.sqrt(raw.reduce((s, x) => s + x * x, 0));
    const scale = rms > 0.65 ? 0.65 / rms : 1.0;
    return raw.map(g => Math.round(g * scale * 10000) / 10000);
  }

  // Approximate an 8-band spectrum when only dBA, dBC, and dominant source kind are stored (e.g. noise.html)
  const KIND_SHAPES = {
    chiller: [-3, 4, -1, 0, 1, -3, -7, -12],
    drycooler: [-3, 4, -1, 0, 1, -3, -7, -12],
    diesel: [11, 10, 0, 0, -1, -4, -2, -3],
    gas_recip: [10, 8, 3, 0, -3, -6, -12, -18],
    gas_turbine: [9, 7, 3, 0, -2, -5, -8, -13],
    xfmr: [-4, 8, 4, 2, -6, -12, -18, -24],
    tower: [4, 3, 1, 0, -1, -4, -8, -14],
  };

  function estimateBands(dba, dbc, topKind) {
    const base = (KIND_SHAPES[topKind] || KIND_SHAPES.chiller).slice();
    const ca = Number.isFinite(dbc) && Number.isFinite(dba) ? (dbc - dba) : 6;
    // Boost 63 & 125 Hz gently if the modelled C-A gap is large (> 10 dB)
    if (ca > 10) {
      const boost = Math.min(12, (ca - 10) * 0.8);
      base[0] += boost;
      base[1] += boost * 0.7;
    }
    let aE = 0;
    for (let i = 0; i < 8; i++) aE += Math.pow(10, (base[i] + AW[i]) / 10);
    const offset = dba - 10 * Math.log10(aE);
    return base.map(v => Math.round((v + offset) * 10) / 10);
  }

  let activeCtx = null;
  let activeTimer = null;

  function stop() {
    if (activeTimer) { clearTimeout(activeTimer); activeTimer = null; }
    if (activeCtx) {
      try { activeCtx.close(); } catch (_) {}
      activeCtx = null;
    }
  }

  function play(bands, opts) {
    stop();
    const Ctx = typeof window !== 'undefined' && (window.AudioContext || window.webkitAudioContext);
    if (!Ctx) return { ok: false, reason: 'Web Audio API unavailable in this browser' };

    const o = Object.assign({ durationSec: 5.0, hum120: false, onEnd: null }, opts || {});
    const gains = computeBandGains(bands, o);
    const ctx = new Ctx();
    activeCtx = ctx;

    // 2-second looping white-noise buffer filtered through 8 parallel octave-band bandpass filters
    const sr = ctx.sampleRate;
    const len = sr * 2;
    const buf = ctx.createBuffer(1, len, sr);
    const ch = buf.getChannelData(0);
    for (let i = 0; i < len; i++) ch[i] = Math.random() * 2 - 1;

    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;

    const master = ctx.createGain();
    const now = ctx.currentTime;
    const dur = Math.max(1.5, Number(o.durationSec) || 5.0);
    master.gain.setValueAtTime(0.0001, now);
    master.gain.exponentialRampToValueAtTime(1.0, now + 0.35);
    master.gain.setValueAtTime(1.0, now + dur - 0.5);
    master.gain.exponentialRampToValueAtTime(0.0001, now + dur);
    master.connect(ctx.destination);

    for (let i = 0; i < 8; i++) {
      if (gains[i] <= 0.0002) continue;
      const bp = ctx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.value = BANDS[i];
      bp.Q.value = BAND_Q;
      const g = ctx.createGain();
      // Normalize constant-Q bandpass white-noise RMS (scales as sqrt(f)) before applying SPL gain
      g.gain.value = gains[i] * bandBandwidthNorm(BANDS[i]);
      src.connect(bp);
      bp.connect(g);
      g.connect(master);
    }

    // Optional subtle 120 Hz transformer / fan blade-pass tonal hum
    if (o.hum120 && gains[1] > 0.002) {
      const osc = ctx.createOscillator();
      osc.type = 'sine';
      osc.frequency.value = 120;
      const og = ctx.createGain();
      og.gain.value = Math.min(0.08, gains[1] * 0.22);
      osc.connect(og);
      og.connect(master);
      osc.start(now);
      osc.stop(now + dur + 0.05);
    }

    src.start(now);
    src.stop(now + dur + 0.05);

    activeTimer = setTimeout(() => {
      stop();
      if (typeof o.onEnd === 'function') o.onEnd();
    }, (dur + 0.15) * 1000);

    return { ok: true, durationSec: dur, gains };
  }

  return { BANDS, bandBandwidthNorm, computeBandGains, estimateBands, play, stop, isPlaying: () => !!activeCtx };
});
