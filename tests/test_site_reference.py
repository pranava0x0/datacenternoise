"""The parts list, the dated aerial photos and the limit advice for each place. Offline."""
from functools import lru_cache
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import noise_areas
import noise_data
import noise_pages
import site_components as parts

noise_data.load = lru_cache(maxsize=None)(noise_data.load)      # the saved models are large and only read here
ROWS = parts.read()
PHOTOS = json.loads((ROOT / "data/site_imagery.js").read_text().split("=", 1)[1].strip().rstrip(";"))
AREAS = json.loads(noise_areas.RULES.read_text())
TABLE = AREAS["background"]["rows"]


def advise(**rule):
    return noise_areas.advise({"place": "Test, OH", "state": "OH", "status": "numeric", "density": 2000, **rule}, TABLE, {})


class Parts(unittest.TestCase):
    def test_list_is_current_valid_and_covers_every_model(self):
        self.assertEqual(list(parts.problems(ROWS)), [])
        self.assertEqual(parts.text(parts.build()), parts.text(ROWS), "run python3 tools/site_components.py build")
        self.assertEqual({r["site"] for r in ROWS}, set(noise_data.twins(ROOT)))

    def test_every_modeled_source_is_in_one_group(self):
        for tid in noise_data.twins(ROOT):
            found = {}
            for _, kind, points in parts.groups(noise_data.load(ROOT, tid)):
                found[kind] = found.get(kind, 0) + len(points)
            listed = sum(int(r["count"]) for r in ROWS if r["site"] == tid and r["origin"] == "model" and r["id"][0] not in "BW")
            self.assertEqual(sum(found.values()), listed, tid)

    def test_rebuild_keeps_a_review(self):
        rows = [dict(r) for r in ROWS]
        target = next(r for r in rows if r["origin"] == "model")
        target.update(reviewed_type="dry_cooler", review_status="changed", review_note="checked")
        original = parts.read
        parts.read = lambda: rows
        try:
            built = next(r for r in parts.build() if (r["site"], r["id"]) == (target["site"], target["id"]))
            self.assertEqual((built["reviewed_type"], built["review_status"], built["review_note"]), ("dry_cooler", "changed", "checked"))
            self.assertEqual(parts.label(built), "Dry cooler")
            target["x_m"] = str(float(target["x_m"]) + 500)
            built = next(r for r in parts.build() if (r["site"], r["id"]) == (target["site"], target["id"]))
            self.assertEqual(built["review_status"], "recheck")
        finally:
            parts.read = original

    def test_unknown_types_are_caught(self):
        self.assertTrue(list(parts.problems([{**ROWS[0], "reviewed_type": "not_a_type"}])))


class Photos(unittest.TestCase):
    def test_every_real_site_has_dated_photos_that_exist(self):
        self.assertEqual(set(PHOTOS["sites"]), set(noise_pages.SITES))
        for tid, s in PHOTOS["sites"].items():
            dates = [p["date"] for p in s["photos"]]
            self.assertEqual(dates, sorted(dates), tid)
            for image in [s["map"]] + [p["image"] for p in s["photos"]]:
                self.assertGreater((ROOT / image).stat().st_size, 5000, image)
            self.assertTrue(s["fit"]["note"] and all(p["note"] for p in s["photos"]), tid)

    def test_outlines_match_the_model_and_the_parts_list(self):
        for tid, s in PHOTOS["sites"].items():
            saved = {m["id"]: m for m in s["marks"]}
            for gid, kind, points in parts.groups(noise_data.load(ROOT, tid)):
                self.assertEqual((saved[gid]["kind"], saved[gid]["n"]), (kind, len(points)), tid + " " + gid)
            labels = {r["id"]: parts.label(r) for r in ROWS if r["site"] == tid}
            for m in s["marks"] + s["missing"]:
                self.assertEqual(m["type"], labels[m["id"]], tid)

    def test_equipment_falls_inside_the_photo(self):
        for tid, s in PHOTOS["sites"].items():
            points = [q for m in s["marks"] if m["kind"] not in ("building", "wall") for ring in m["rings"] for q in ring]
            inside = sum(-1 <= x <= 101 and -1 <= y <= 101 for x, y in points)
            self.assertGreater(inside / len(points), 0.9, tid)      # Abilene's gas plant stands outside its photo


class Areas(unittest.TestCase):
    def test_quieter_places_get_lower_limits(self):
        asks = [advise(density=d, night=70)["ask_night"] for d in (50, 500, 2000, 5000, 20000)]
        self.assertEqual(asks, [40, 40, 45, 45, 50])

    def test_verdicts(self):
        self.assertEqual(advise(day=60, night=55)["verdict"], "lower")
        self.assertEqual(advise(day=55, night=45)["verdict"], "keep")
        self.assertEqual(advise(day=75, night=45)["headline"], "Keep the night limit and lower the day limit to 50")
        self.assertEqual(advise(status="words")["verdict"], "add")
        self.assertEqual(advise(status="none_found")["verdict"], "add")
        self.assertEqual(advise(status="relative")["verdict"], "cap")
        self.assertEqual(advise(status="not_checked")["verdict"], "check")
        self.assertEqual(advise(status="state_only", night=85)["verdict"], "state")

    def test_every_place_is_sourced_and_links_to_real_sites(self):
        known = {r["id"] for r in json.loads((ROOT / "data/complaint_sites.json").read_text())["sites"]}
        slugs = set()
        for raw in AREAS["areas"]:
            a = noise_areas.advise(raw, TABLE, AREAS["power"])
            self.assertNotIn(a["slug"], slugs)
            slugs.add(a["slug"])
            self.assertTrue(set(raw["sites"]) <= known, a["place"])
            self.assertTrue(set(raw["twins"]) <= set(noise_pages.SITES), a["place"])
            self.assertTrue(raw.get("url", "https://").startswith(("https://", "http://")) and (raw.get("url") or raw.get("note")), a["place"])
        self.assertEqual({t for a in AREAS["areas"] for t in a["twins"]}, set(noise_pages.SITES))


if __name__ == "__main__":
    unittest.main()
