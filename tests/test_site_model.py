"""Sites modeled because of a complaint: inputs are sourced, and the saved settings and results come from them."""
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import model_complaints
import noise_data
import noise_pages
import site_components
import site_model


class SiteModel(unittest.TestCase):
    def test_inputs_are_sourced_and_placed(self):
        self.assertGreaterEqual(len(site_model.ids()), 5)
        for sid in site_model.ids():
            site, area = site_model.load(sid)
            _, _, facts = site_model.model(site, area)
            self.assertEqual(site_model.problems(site, facts), [], sid)
            self.assertIn("OpenStreetMap", area["source"])
            self.assertRegex(site["imagery"], r"read 20\d\d|aerial photo, \w+ \d+, 20\d\d")
            self.assertIn(sid, noise_pages.SITES)
            self.assertIn(sid, model_complaints.FULL_MODELS.values())

    def test_saved_model_matches_the_inputs(self):
        for sid in site_model.ids():
            _, cfg, facts = site_model.model(*site_model.load(sid))
            saved = json.loads((ROOT / "twins" / sid / "noise.json").read_text())
            self.assertEqual(saved, json.loads(json.dumps(cfg)), sid + ": run tools/site_model.py run")
            data = noise_data.load(ROOT, sid)
            self.assertEqual(data["config"], cfg["config"], sid)
            homes = [(h["x"], h["z"]) for h in data["homes"]]
            self.assertEqual(sorted(homes), sorted((x, z) for _, _, x, z in facts["homes"]), sid)

    def test_published_imagery_review_matches_model_inputs(self):
        for sid in site_model.ids():
            with self.subTest(site=sid):
                site, area = site_model.load(sid)
                scene, cfg, facts = site_model.model(site, area)
                review = noise_data.load(ROOT, sid)["imagery_review"]
                self.assertEqual(review, cfg["imagery_review"] | {"overlay": scene["equipment_overlay"]})
                self.assertEqual(urlsplit(review["viewer_url"]).hostname, "livingatlas.arcgis.com")
                self.assertIn(f"active={review['release']}&", review["viewer_url"])
                self.assertTrue(all(c["acquired"] and c["native_resolution_m"] > 0 for c in review["citations"]))
                features = review["overlay"]["features"]
                points = [f for f in features if f["geometry"]["type"] == "Point"]
                self.assertEqual(len(points), sum(map(len, facts["units"].values())))
                self.assertEqual(len({f["id"] for f in features}), len(features))
                self.assertTrue(all(f["properties"]["position_basis"] != "unreviewed" for f in points))

    def test_roof_layout_keeps_sources_and_models_roof_screens(self):
        for sid in ("markley-lowell-ma", "aligned-west-jordan-ut"):
            with self.subTest(site=sid):
                site, _ = site_model.load(sid)
                data = noise_data.load(ROOT, sid)
                geometry = data["geometry"]
                positions = lambda variant: [s for s in geometry[variant]["sources"]["grid"] if s[0] == "drycooler"]
                self.assertTrue(positions("base"))
                self.assertEqual(positions("base"), positions("far"))
                self.assertEqual(positions("base"), positions("inner"))
                screens = [b for b in geometry["wall"]["barriers"] if b not in geometry["base"]["barriers"]]
                self.assertIn(site["roof_height_m"] + 3, {b["h"] for b in screens if b["kind"] == "wall"})
                self.assertNotEqual(data["results"]["grid|wall"]["grid"], data["results"]["grid|base"]["grid"])

    def test_parts_list_names_equipment_at_turned_sites(self):
        names = {r["id"]: r["name"] for r in site_components.read() if r["site"] == "compass-leesburg-va"}
        self.assertEqual((names["B1"], names["G2"]), ("North building, east", "North building, east generator, northeast"))

    def test_covering_a_polygon_stays_inside_its_box(self):
        shape = [[0, 0], [100, 0], [100, 40], [0, 90]]
        boxes = site_model.cover(shape)
        self.assertTrue(boxes)
        for x0, z0, x1, z1 in boxes:
            self.assertTrue(site_model.in_poly(((x0 + x1) / 2, (z0 + z1) / 2), shape))

    def test_studies_keep_their_fixed_set(self):
        rebuilt = {sid for sid in site_model.ids() if noise_data.study_path(ROOT, sid) != noise_data.path(ROOT, sid)}
        self.assertEqual(rebuilt, {"marathon-granbury-tx", "xai-southaven-colonial-hills"})
        self.assertEqual(set(noise_data.twins(ROOT)) - set(noise_data.studied(ROOT)), set(site_model.ids()) - rebuilt)
        self.assertEqual(len(noise_data.studied(ROOT)), 20)


if __name__ == "__main__":
    unittest.main()
