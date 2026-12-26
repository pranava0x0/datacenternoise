"""Round trips, mutation isolation and size checks for built noise payloads."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pack_site_data import pack_noise_script


RUNNER = r"""
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {script, expected, isolation} = JSON.parse(readFileSync(0, 'utf8'));
const context = vm.createContext({window: {}});
vm.runInContext(script, context);
assert.deepEqual(JSON.parse(JSON.stringify(context.window.NOISE)), expected);
if (isolation) {
  const data = context.window.NOISE;
  data.results[0].homes.push(123);
  data.results[0].level = 0;
  assert.equal(data.results[1].homes.length, 0);
  assert.equal(data.results[1].level, expected.results[1].level);
}
"""


class SiteDataTests(unittest.TestCase):
    def setUp(self):
        self.data = {"title": "Noise: 55 dB(A), café, 温度", "grid": "#\\\"~" * 40,
                     "results": [{"level": 59.718439201, "empty": None, "zero": 0,
                                  "flag": False, "homes": [], "note": "line\nnext" * 100,
                                  "negative": [-1, -2, 0], "__proto__": {"safe": True}}] * 50}
        self.raw = "window.NOISE = " + json.dumps(self.data, ensure_ascii=False) + ";\n"
        self.packed = pack_noise_script(self.raw)

    def decode(self, **options):
        subprocess.run(["node", "-e", RUNNER], input=json.dumps(
            dict(script=self.packed, expected=self.data, **options)),
            text=True, check=True, capture_output=True)

    def test_lossless_synchronous_round_trip(self):
        self.assertLess(len(self.packed), len(self.raw) / 4)
        self.decode()

    def test_shared_values_decode_as_independent_objects(self):
        self.decode(isolation=True)

    def test_deterministic_and_idempotent(self):
        self.assertEqual(self.packed, pack_noise_script(self.raw))
        self.assertEqual(self.packed, pack_noise_script(self.packed))

    def test_other_scripts_and_small_data_stay_unchanged(self):
        for script in ('window.NATIONAL = {};\n', 'window.NOISE = {};\n', 'window.BOM = [];\n'):
            self.assertEqual(script, pack_noise_script(script))

    def test_lossless_numeric_arrays_and_grid_packing(self):
        payload = {
            "grid": {"nx": 16, "nz": 12},
            "ints": [-500, -499, -498, 0, 12, 13, 14, 100000, -250000, -249999, 999999999, 0],
            "tenths": [58.0, 57.1, 55.8, 54.3, 0.0, -0.1, -12.4, -12.3, 1450.7, -3200.9, 42.6, 42.5],
            "hundredths": [-58.05, -30.12, 104.06, 76.06, 76.07, 76.08, -0.01, 0.0, 0.01, 9999.99],
            "fallback_precision": [59.718439201, -0.3333333333333333, 1.23456789012345, 0.1234567, 42.0, -7.12345],
            "mixed_types": [1.0, 2.0, True, False, None, 3.5],
            "large_values": [1e308, -1e308, 1e307, 1e306],
            "negative_zero": [-0.0, 0.0, 1.0, 2.0],
            "tag_collision": [-3, -4, -2, -1, 0, 1, 2, 3],
            "contour": ("3333344445555666" * 8 + "3333444455556667" * 8 + "#\\\"~9999::::;;;;" * 2),
            "shared_curves": [{"profile": [51.2, 50.4, 49.6, 48.9, 48.1, 47.5, 46.8, 46.2, -3.4, -3.5]}] * 60,
        }
        raw = "window.NOISE = " + json.dumps(payload) + ";\n"
        packed = pack_noise_script(raw)
        self.assertIn("[-3,1,", packed)
        self.assertIn("[-3,10,", packed)
        self.assertIn("[-3,100,", packed)
        self.assertIn("59.718439201", packed)
        self.assertIn("[-4,16,", packed)
        self.assertLess(len(packed), len(raw))
        # Verify decoding across sandboxed VM (pure JS fallback), atob (browser path), and Buffer (Node path).
        verify_js = r"""
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {script, expected} = JSON.parse(readFileSync(0, 'utf8'));
for (const globals of [{window: {}}, {window: {}, atob}, {window: {}, Buffer}]) {
  const ctx = vm.createContext(globals);
  vm.runInContext(script, ctx);
  const got = ctx.window.NOISE;
  assert.deepEqual(JSON.parse(JSON.stringify(got)), JSON.parse(JSON.stringify(expected)));
  assert(Object.is(got.negative_zero[0], -0));
  got.shared_curves[0].profile[0] = -999;
  assert.equal(got.shared_curves[1].profile[0], 51.2);
}
"""
        subprocess.run(["node", "-e", verify_js],
                       input=json.dumps(dict(script=packed, expected=payload)),
                       text=True, check=True, capture_output=True)

    def test_invalid_json_rejected_at_build_time(self):
        with self.assertRaises(ValueError):
            pack_noise_script('window.NOISE = {broken};')


if __name__ == '__main__':
    unittest.main()
