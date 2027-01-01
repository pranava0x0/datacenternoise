"""Sound barriers: the records, and walls that bend without letting sound slip through."""
import ast
import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "research/datasets/barriers.json").read_text(encoding="utf-8"))


def geometry():
    """The plan-geometry functions of tools/noise.py, which runs a whole site when imported."""
    tree = ast.parse((ROOT / "tools/noise.py").read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("crossings", "hull", "side_paths")]
    out = {"math": math}
    exec(compile(tree, "noise.py", "exec"), out)
    return out


G = geometry()
BENT = [(0, -10), (0, 0), (10, 10)]


class BentWalls(unittest.TestCase):
    def test_sound_cannot_pass_through_a_bend_but_can_pass_a_free_end(self):
        self.assertTrue(G["crossings"](-5, 0, 5, 0, BENT, True))
        self.assertFalse(G["crossings"](-5, -10, 5, -10, BENT, True))

    def test_a_bent_wall_is_not_closed_into_a_triangle(self):
        self.assertEqual(G["crossings"](8, -10, 8, 5, BENT, True), [])
        self.assertTrue(G["crossings"](4, -10, 4, 2, BENT))

    def test_side_routes_go_around_the_whole_wall(self):
        routes = G["side_paths"]((-20, 0), (20, 0), BENT, [], True)
        self.assertEqual(len(routes), 2)
        self.assertAlmostEqual(min(routes), 2 * math.hypot(20, 10))

    def test_a_source_in_the_bend_still_gets_routes_around_the_ends(self):
        bay = [(0, 10), (10, 0), (0, -10)]
        self.assertEqual(len(G["side_paths"]((3, 0), (30, 0), bay, [], True)), 2)

    def test_a_closed_yard_has_no_side_route(self):
        ring = [(-10, -10), (10, -10), (10, 10), (-10, 10), (-10, -10)]
        self.assertEqual(G["side_paths"]((0, 0), (40, 3), ring, [], True), [])


class Records(unittest.TestCase):
    def test_every_record_is_complete(self):
        known = {t["id"] for t in DATA["types"]}
        self.assertEqual(len(known), len(DATA["types"]))
        for site, row in DATA["sites"].items():
            self.assertTrue((ROOT / "twins" / site / "noise.json").exists(), site)
            ids = [b["id"] for b in row["barriers"]]
            self.assertEqual(len(ids), len(set(ids)), site)
            for b in row["barriers"]:
                self.assertIn(b["type"], known)
                self.assertTrue(b["height_basis"] and b["position_basis"] and b["status"], (site, b["id"]))
                if b["in_model"]:
                    self.assertGreater(b["h"], 0)

    def test_saved_models_use_the_recorded_walls(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import noise_data
        for site, row in DATA["sites"].items():
            want = {b["id"]: ([tuple(p) for p in b["pts"]], b["h"]) for b in row["barriers"] if b["in_model"] and b.get("pts")}
            saved = noise_data.load(ROOT, site)["geometry"]["base"]["barriers"]
            self.assertEqual({b["id"]: ([tuple(p) for p in b["pts"]], b["h"]) for b in saved if "id" in b}, want, site)


if __name__ == "__main__":
    unittest.main()
