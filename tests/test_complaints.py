"""Noise complaint records, their join to the national screen, and the complaints page. Offline."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import complaint_records as records
import complaint_search as search
import model_complaints as model
import noise_pages

DATA = json.loads((ROOT / "research/datasets/noise-complaints.json").read_text())
BUILT = json.loads((ROOT / "data/complaint_sites.json").read_text())


def campus(**kw):
    return {"lat": 40.0, "lon": -90.0, "bbox": [39.999, -90.001, 40.001, -89.999], "osm": ["way/1"], "homes_tagged_1500m": 3, "homes_probable_1500m": 2,
            "nearest_building_home_m": 120, "home_dba_low": 41.0, "home_dba_typical": 47.0, "home_dba_high": 53.0, **kw}


def complaint(**kw):
    return {**DATA["records"][0], "id": "zz-test", "class": "actual", "facility_type": "data_center", "noise_source": ["cooling"],
            "lat": 40.0, "lon": -90.0, "location_precision": "site", **kw}


class Records(unittest.TestCase):
    def test_dataset_passes_its_own_checks_and_logs_every_state(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
            f.writelines(json.dumps(r) + "\n" for r in DATA["records"])
            f.flush()
            run = subprocess.run([sys.executable, str(ROOT / "tools/complaint_records.py"), "check", f.name], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual({c["state"] for c in DATA["coverage"]}, records.STATES)

    def test_verified_means_quoted(self):
        for r in DATA["records"]:
            for s in r["sources"]:
                self.assertEqual(s["status"] == "verified", bool(s["quote"]), r["id"])

    def test_quote_match_ignores_markup_and_punctuation_only(self):
        self.assertIn(search.plain("It’s a constant, loud hum"), search.plain("<p>It's a constant loud HUM.</p>"))
        self.assertNotIn(search.plain("a constant loud hum"), search.plain("a constant hum"))


class Model(unittest.TestCase):
    def test_town_centroid_is_never_matched(self):
        self.assertIsNone(model.match(complaint(location_precision="city"), [campus()]))
        self.assertEqual(model.site(complaint(location_precision="city"), [campus()], {})["model"], "not_located")

    def test_site_on_a_campus_gets_that_campus_level(self):
        s = model.site(complaint(), [campus()], {})
        self.assertEqual((s["model"], s["home_dba"], s["homes_1500m"], s["fits"]), ("screened", [41.0, 47.0, 53.0], 5, "yes"))
        self.assertEqual(model.site(complaint(lat=40.02), [campus()], {})["model"], "no_footprint")

    def test_missing_level_is_not_zero(self):
        s = model.site(complaint(), [campus(home_dba_low=None, home_dba_typical=None, home_dba_high=None)], {})
        self.assertEqual((s["model"], s["home_dba"]), ("no_home", None))

    def test_fit_names_what_the_screen_leaves_out(self):
        self.assertTrue(model.fits(complaint(noise_source=["turbines"])).startswith("no"))
        self.assertTrue(model.fits(complaint(noise_source=["cooling", "generators"])).startswith("partly"))
        self.assertTrue(model.fits(complaint(facility_type="crypto_mine")).startswith("no"))

    def test_near_homes_ranking(self):
        far, loud = campus(osm=["way/2"], nearest_building_home_m=501), campus(osm=["way/3"], home_dba_typical=60.0)
        self.assertEqual([r["campus"] for r in model.near_homes([campus(), far, loud], {}, {})], ["way/3", "way/1"])

    def test_built_file_is_current(self):
        self.assertEqual(json.loads(json.dumps(model.build())), BUILT)
        self.assertEqual((ROOT / "data/complaint_sites.js").read_text(), "window.COMPLAINT_SITES = " + (ROOT / "data/complaint_sites.json").read_text().rstrip("\n") + ";\n")

    def test_detailed_level_matches_the_site_page(self):
        sites = {s["twin"]: s for s in noise_pages.site_rows(BUILT)}
        for s in BUILT["sites"]:
            if s["twin"]:
                row = sites[s["twin"]]
                self.assertEqual(s["full_model_dba"], row["peak"] if row["homes"] else None, s["id"])

    def test_detailed_models_exist(self):
        for rid, twin in model.FULL_MODELS.items():
            self.assertTrue((ROOT / f"data/noise-{twin}.js").exists(), twin)
            self.assertIn(rid, {r["id"] for r in DATA["records"]})


PAGE = r"""
const fs = require('node:fs'), vm = require('node:vm'), nodes = {};
const el = id => nodes[id] ||= {value: id === 'class' ? 'actual' : id === 'nearfilter' ? 'none' : '', style: {}, tBodies: [{}]};
const context = vm.createContext({window: {}, document: {getElementById: el}});
vm.runInContext(fs.readFileSync('data/complaint_sites.js', 'utf8'), context);
vm.runInContext([...fs.readFileSync('viz/complaints.html', 'utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1], context);
const all = {count: el('count').textContent, sites: el('sites').innerHTML, near: el('near').tBodies[0].innerHTML, lede: el('lede').textContent, compare: el('compare').textContent, nearlede: el('nearlede').textContent};
el('class').value = 'general'; el('class').onchange(); all.general = el('sites').innerHTML; el('class').value = 'actual';
el('state').value = 'VT'; el('state').onchange();
console.log(JSON.stringify({...all, vt: el('count').textContent, note: el('statenote').textContent}));
"""


class Page(unittest.TestCase):
    def test_page_renders_without_the_map_library(self):
        out = json.loads(subprocess.run(["node", "-e", PAGE], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out["count"], f"{BUILT['summary']['class']['actual']} records")
        self.assertEqual(out["sites"].count("<li>"), 20)
        self.assertNotIn("<h3></h3>", out["general"])
        self.assertEqual(out["near"].count("<tr>"), 20)
        self.assertEqual(out["vt"], "0 records in Vermont")
        self.assertIn("does not mean none exist", out["note"])
        for text in out.values():
            self.assertIsNone(re.search(r"undefined|null|NaN", text), text[:200])


if __name__ == "__main__":
    unittest.main()
