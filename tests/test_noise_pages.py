"""The overview, policy and site pages: numbers come from the data, and every page script runs. Offline."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import noise_data
import noise_pages as pages

BUILT = pages.build()
PAGE_FILES = ("noise-overview.html", "noise-policy.html")

# Runs a page's own scripts against a stand-in DOM and returns what each element was given.
RUN = r"""
const fs = require('node:fs'), vm = require('node:vm');
const file = process.argv[1], html = fs.readFileSync('viz/' + file, 'utf8');
const nodes = {};
const node = id => nodes[id] ||= {id, dataset: {}, style: {}, classList: {toggle() {}, add() {}, remove() {}, contains: () => false},
  children: [], innerHTML: '', textContent: '', hidden: false, querySelectorAll: () => [], querySelector: () => null, setAttribute() {},
  getAttribute: () => null, addEventListener() {}, closest: () => null, append() {}, remove() {}, scrollIntoView() {}, focus() {}};
const context = {console, document: {getElementById: node, createElement: node, querySelectorAll: () => [], addEventListener() {}, body: node('body'),
    querySelector: q => ({...node(q), querySelectorAll: () => []})},
  location: {hash: '', search: '', href: 'http://localhost/viz/' + file}, history: {replaceState() {}}, navigator: {},
  matchMedia: () => ({matches: true, addEventListener() {}}), addEventListener() {}, URLSearchParams, URL, setTimeout};
context.window = context; vm.createContext(context);
for (const m of html.matchAll(/<script(?: src="(?!site-nav)([^"]+)")?>([^]*?)<\/script>/g))
  vm.runInContext(m[1] ? fs.readFileSync('viz/' + m[1], 'utf8') : m[2], context);
console.log(JSON.stringify(Object.fromEntries(Object.entries(nodes).map(([k, v]) => [k, v.innerHTML + v.textContent]))));
"""


class SharedHeader(unittest.TestCase):
    def test_every_page_has_the_header_and_a_place_in_it(self):
        nav = (ROOT / "viz/site-nav.js").read_text()
        listed = set(re.findall(r"'([\w-]+\.html)(?:#\w+)?'\]", nav))
        pages_here = {p.name for p in (ROOT / "viz").glob("*.html")}
        self.assertEqual(listed, pages_here)
        for name in pages_here:
            text = (ROOT / "viz" / name).read_text()
            self.assertEqual(text.count('<body>\n<script src="site-nav.js"></script>\n<main>'), 1, name)
            self.assertNotIn('class="paths"', text, name)

    def test_linked_parts_of_the_overview_exist(self):
        nav, page = (ROOT / "viz/site-nav.js").read_text(), (ROOT / "viz/noise-overview.html").read_text()
        for part in re.findall(r"noise-overview\.html#(\w+)", nav):
            self.assertIn('id="p-%s"' % part, page)
            self.assertRegex(page, r"sections\(\{.*\b%s: '" % part)


class NoisePages(unittest.TestCase):
    def test_file_is_current(self):
        self.assertEqual(pages.OUT.read_text(), pages.text(BUILT), "run python3 tools/noise_pages.py")

    def test_every_site_opens_a_saved_model(self):
        twins = set(noise_data.twins(ROOT))
        self.assertEqual(len(BUILT["sites"]), len(pages.SITES))
        for site in BUILT["sites"]:
            self.assertIn(site["twin"], twins)

    def test_levels_match_the_saved_results(self):
        for site in BUILT["sites"]:
            data = noise_data.load(ROOT, site["twin"])
            result = data["results"][(site["mode"] if site["mode"] + "|base" in data["results"] else "grid") + "|base"]
            if data["homes"]:
                self.assertEqual(site["peak"], max(result["homes"]))
                self.assertEqual(site["over"]["50"], sum(v > 50 for v in result["homes"]))
            for limit, distance in site["clear_m"].items():
                if distance is not None:
                    beyond = [v for path in result["profiles"].values() for d, v in zip(data["profile_d"], path) if d >= distance]
                    self.assertLessEqual(max(beyond), int(limit), site["twin"])

    def test_actions_have_a_request_evidence_and_no_unfilled_numbers(self):
        self.assertNotRegex(json.dumps([BUILT["actions"], BUILT["setback_rules"]]), r"\{\w+\}")
        for a in BUILT["actions"]:
            self.assertTrue(a["ask"] and a["why"] and a["cases"] and a["caution"], a["id"])
            self.assertTrue(set(a["who"]) <= {"local", "state", "agreement"}, a["id"])
            for case in a["cases"]:
                self.assertIn(case["id"], BUILT["heard"], a["id"])
            for _, url in a["rules"]:
                self.assertRegex(url, r"^https://")

    def test_bars_count_each_heard_site_once(self):
        for group in BUILT["groups"]:
            for label, ids in group["bars"]:
                self.assertEqual(len(ids), len(set(ids)), label)
                self.assertTrue(set(ids) <= set(BUILT["heard"]), label)
        self.assertEqual(sum(len(ids) for _, ids in BUILT["groups"][2]["bars"]), BUILT["metrics"]["heard"])

    def test_page_scripts_run(self):
        for file in PAGE_FILES:
            run = subprocess.run(["node", "-e", RUN, file], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, file + run.stderr)
            written = " ".join(json.loads(run.stdout).values())
            self.assertGreater(len(written), 2000, file)
            self.assertNotRegex(written, r"\bundefined\b|\bNaN\b|\[object ", file)

    def test_local_files_the_pages_load_exist(self):
        for file in PAGE_FILES + ("complaints.html",):
            html = (ROOT / "viz" / file).read_text()
            for ref in re.findall(r'<(?:script|link)[^>]* (?:src|href)="(?!https?:)([^"$]+)"', html):
                self.assertTrue((ROOT / "viz" / ref).resolve().is_file(), (file, ref))


if __name__ == "__main__":
    unittest.main()
