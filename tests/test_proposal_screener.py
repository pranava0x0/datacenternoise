import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import screen_proposal as sp


class ProposalScreenerTests(unittest.TestCase):
    def test_csv_download_preserves_failure_and_unknown_outcomes(self):
        import csv
        import io
        script = r"""
const fs=require('fs');
const html=fs.readFileSync(process.argv[1], 'utf8');
const start=html.indexOf("$('btncsv').addEventListener");
const end=html.indexOf("\n  });",start)+6;
let callback, blob;
const $=()=>({addEventListener:(_,fn)=>callback=fn});
const URL={createObjectURL:b=>{blob=b;return 'blob:test'}};
const document={createElement:()=>({click(){}})};
const LAST_STATE={evalRes:{receivers:JSON.parse(process.argv[2])}};
eval(html.slice(start,end));callback();blob.text().then(t=>process.stdout.write(t));
"""
        base = dict(label='Receiver "A"', dist_m=100, dba=45, eff_dba=45,
                    dbc=50, ca_gap=5, top='fan', fail_night=False,
                    fail_dbc=False, lf_flag=False, fail_day=False,
                    fail_setback=False, equip_dist_m=70, incomplete=False)
        receivers = [dict(base, fail_day=True), dict(base, fail_setback=True),
                     dict(base, incomplete=True, equip_dist_m=None)]
        output = subprocess.check_output(['node', '-e', script,
                  str(ROOT/'viz/screener.html'), json.dumps(receivers)], text=True)
        rows = list(csv.DictReader(io.StringIO(output)))
        self.assertEqual(rows[0]['fail_day'], 'true')
        self.assertEqual(rows[1]['fail_setback'], 'true')
        self.assertEqual(rows[1]['equip_dist_m'], '70')
        self.assertEqual(rows[2]['incomplete'], 'true')
        self.assertEqual(rows[2]['equip_dist_m'], '')
        self.assertEqual(rows[0]['receiver'], base['label'])

    def test_shared_receiver_verdict_fixtures(self):
        fixture = ROOT / 'data/ordinance_verdict_cases.json'
        cases = json.loads(fixture.read_text())['cases']
        script = """
const iso=require(process.argv[1]),cases=require(process.argv[2]).cases;
const p={ds:[0,25],dba:{W:[80,70],E:[80,70],N:[80,70],S:[80,70]},dbc:{W:[85,75],E:[85,75],N:[85,75],S:[85,75]}};
console.log(JSON.stringify(cases.map(c=>iso.evaluateOrdinance(p,c.receivers,c.ordinance))));
"""
        js = json.loads(subprocess.check_output(['node', '-e', script, str(ROOT/'viz/iso9613.js'), str(fixture)]))
        for case, result in zip(cases, js):
            with self.subTest(case=case['id']):
                py = sp.evaluate_ordinance(case['receivers'], case['ordinance'])
                self.assertEqual(py['pass_ordinance'], case['expected_pass'])
                self.assertEqual(result['pass'], case['expected_pass'])
                self.assertEqual(py['counts'], case['expected_counts'])
                self.assertEqual(result['counts'], case['expected_counts'])
                self.assertEqual(py['evaluation_status'], result['evaluation_status'])

    def test_complete_proposal_verdicts_match_browser(self):
        cases = [
            dict(cfg=dict(it_mw=10,cooling='chiller',mode='grid',home_dist_m=150), rule=dict(day_dba=45,night_dba=55)),
            dict(cfg=dict(it_mw=10,cooling='chiller',mode='grid',home_dist_m=150), rule=dict(day_dba=100,night_dba=100,setback_m=305)),
            dict(cfg=dict(it_mw=50,cooling='drycooler',mode='outage',home_dist_m=200), rule=dict(day_dba=100,night_dba=100,gen_test_rule='exempt')),
            dict(cfg=dict(it_mw=50,cooling='drycooler',mode='outage',home_dist_m=100), rule=dict(day_dba=35,night_dba=35,gen_test_rule='exempt')),
            dict(cfg=dict(it_mw=50,cooling='drycooler',mode='test',home_dist_m=200), rule=dict(day_dba=100,night_dba=35,max_dbc=35,gen_test_rule='daytime_only')),
            dict(cfg=dict(it_mw=10,cooling='chiller',mode='grid',home_dist_m=500), rule=dict(day_dba=60,night_dba=50,measurement_point='fence')),
        ]
        script = """
const iso=require(process.argv[1]),cases=JSON.parse(process.argv[2]);
console.log(JSON.stringify(cases.map(c=>{
 const s=iso.buildProposalSite(c.cfg),f=s.fence,cx=(f[0]+f[2])/2,cz=(f[1]+f[3])/2,d=c.rule.measurement_point==='fence'?0:c.cfg.home_dist_m;
 const pts=[[f[0]-d,cz],[f[2]+d,cz],[cx,f[3]+d],[cx,f[1]-d]];
 const receivers=pts.map(([x,z])=>{
  const lv=iso.levelAt(x,z,s.srcs,s.barriers,s.veg,'iso');
  const ne=iso.levelAt(x,z,s.srcs.filter(p=>p[0]!=='diesel'),s.barriers,s.veg,'iso');
  const ds=s.installedEquipPoints.map(p=>Math.hypot(x-p[1],z-p[2]));
  return {...lv,dist_m:Math.round(d),equip_dist_m:Math.round(ds.length?Math.min(...ds):d),non_exempt_dba:ne.dba,non_exempt_dbc:ne.dbc};
 });
 return iso.evaluateOrdinance(iso.computeProfiles(s,'iso',1500,25),receivers,{...c.rule,mode:c.cfg.mode});
})));
"""
        js = json.loads(subprocess.check_output(['node','-e',script,str(ROOT/'viz/iso9613.js'),json.dumps(cases)]))
        for case, result in zip(cases, js):
            with self.subTest(case=case):
                py = sp.screen_proposal(case['cfg'], case['rule'])
                self.assertEqual(py['pass_ordinance'], result['pass'])
                self.assertEqual(py['ordinance_counts'], result['counts'])
                self.assertEqual(py['evaluation_status'], result['evaluation_status'])
        self.assertFalse(sp.screen_proposal(cases[0]['cfg'],cases[0]['rule'])['pass_ordinance'])
        self.assertFalse(sp.screen_proposal(cases[1]['cfg'],cases[1]['rule'])['pass_ordinance'])

    def test_fence_measurement_uses_boundary_receivers(self):
        cfg=dict(it_mw=10,cooling='chiller',mode='grid',home_dist_m=500)
        limits=dict(day_dba=60,night_dba=50)
        home=sp.screen_proposal(cfg,limits)
        fence=sp.screen_proposal(cfg,dict(limits,measurement_point='fence'))
        at_boundary=sp.screen_proposal(dict(cfg,home_dist_m=0),limits)
        self.assertTrue(home['pass_ordinance'])
        self.assertFalse(fence['pass_ordinance'])
        self.assertEqual(fence['dba'],at_boundary['dba'])
        self.assertEqual((fence['home_dist_m'],fence['receiver_dist_m']),(500,0))
        self.assertTrue(all(r['dist_m']==0 for r in fence['receivers']))

    def test_invalid_limits_are_rejected_in_both_engines(self):
        for value in [None, '50', float('nan'), float('inf')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                sp.evaluate_ordinance([], dict(day_dba=value))
        script = """
const iso=require(process.argv[1]);let rejected=0;
for(const value of [null,'50',NaN,Infinity]){try{iso.evaluateOrdinance({},[],{day_dba:value})}catch(e){if(e instanceof TypeError)rejected++}}
console.log(rejected);
"""
        self.assertEqual(subprocess.check_output(['node','-e',script,str(ROOT/'viz/iso9613.js')]).decode().strip(),'4')

    def test_presets_are_identified_as_illustrative(self):
        script = "const iso=require(process.argv[1]);console.log(JSON.stringify(iso.ORDINANCE_TEMPLATES));"
        presets = json.loads(subprocess.check_output(['node','-e',script,str(ROOT/'viz/iso9613.js')]))
        self.assertTrue(all(p['source_status'] in ('unverified_illustrative','hypothetical') for p in presets))
        self.assertNotIn('real US ordinance',(ROOT/'viz/screener.html').read_text())

    def test_physics_mitigations_reduce_noise(self):
        base = sp.screen_proposal({"it_mw": 50, "cooling": "chiller", "mode": "grid", "home_dist_m": 150})
        quiet_wall = sp.screen_proposal({
            "it_mw": 50, "cooling": "chiller", "mode": "grid", "home_dist_m": 150,
            "mitigations": {"quiet": True, "wall": True, "night": True},
        })
        self.assertGreater(base["dba"], quiet_wall["dba"] + 5.0)
        self.assertGreater(base["dbc"], base["dba"])
        self.assertGreaterEqual(base["ca_gap"], round(base["dbc"] - base["dba"], 1))

    def test_ordinance_tonal_and_dbc_evaluation(self):
        res_plain = sp.screen_proposal(
            {"it_mw": 100, "cooling": "chiller", "mode": "grid", "home_dist_m": 200},
            {"night_dba": 55, "tonal_penalty": 0},
        )
        res_tonal = sp.screen_proposal(
            {"it_mw": 100, "cooling": "chiller", "mode": "grid", "home_dist_m": 200},
            {"night_dba": 55, "tonal_penalty": 5},
        )
        self.assertEqual(round(res_tonal["eff_dba"] - res_plain["eff_dba"], 1), 5.0)
        if res_plain["setback_night_m"] is not None and res_tonal["setback_night_m"] is not None:
            self.assertGreaterEqual(res_tonal["setback_night_m"], res_plain["setback_night_m"])

    def test_dbc_cap_checked_across_all_sides(self):
        """Regression: highest dB(C) can occur on a different side than highest dB(A) (e.g. drycooler east + diesel west)."""
        res = sp.screen_proposal(
            {"it_mw": 50, "cooling": "drycooler", "mode": "test", "home_dist_m": 200},
            {"night_dba": 55, "max_dbc": 58, "gen_test_rule": "full_limits"},
        )
        self.assertGreater(res["dbc"], 58.0)
        self.assertFalse(res["pass_ordinance"])

    def test_daytime_violation_and_generator_exemption(self):
        """Regression: daytime violations fail overallPass, exempt outage still checks non-exempt cooling, and installed standby gens are included in zoning setback."""
        script = (
            "const iso = require(process.argv[1]);\n"
            "const site = iso.buildProposalSite({it_mw:50, cooling:'chiller', mode:'grid'});\n"
            "const prof = iso.computeProfiles(site, 'iso', 1500, 50);\n"
            "const f = site.fence, cz = (f[1]+f[3])/2;\n"
            "const lv = iso.levelAt(f[2]+200, cz, site.srcs, site.barriers, site.veg, 'iso');\n"
            "const evDay = iso.evaluateOrdinance(prof, [Object.assign({label:'E200', dist_m:200, equip_dist_m:240}, lv)], {day_dba:50, night_dba:55, max_dbc:null, setback_m:null, mode:'grid'});\n"
            "const evExPass = iso.evaluateOrdinance(prof, [{label:'E200', dist_m:200, equip_dist_m:240, dba:65, dbc:72, ca_gap:7, non_exempt_dba:54.0, non_exempt_dbc:58.0}], {day_dba:55, night_dba:55, max_dbc:null, setback_m:null, mode:'outage', gen_test_rule:'exempt'});\n"
            "const evExFail = iso.evaluateOrdinance(prof, [{label:'E100', dist_m:100, equip_dist_m:140, dba:65, dbc:72, ca_gap:7, non_exempt_dba:59.5, non_exempt_dbc:64.0}], {day_dba:55, night_dba:55, max_dbc:null, setback_m:null, mode:'outage', gen_test_rule:'exempt'});\n"
            "const hasStandbyInInstalled = site.installedEquipPoints.some(p => p[0] === 'diesel');\n"
            "console.log(JSON.stringify({dayPass: evDay.pass, overDay: evDay.counts.over_day, exPass: evExPass.pass, exFail: evExFail.pass, hasStandbyInInstalled}));\n"
        )
        proc = subprocess.run(["node", "-e", script, str(ROOT / "viz" / "iso9613.js")], capture_output=True, text=True, check=True)
        res = json.loads(proc.stdout)
        self.assertFalse(res["dayPass"])
        self.assertEqual(res["overDay"], 1)
        self.assertTrue(res["exPass"])
        self.assertFalse(res["exFail"])
        self.assertTrue(res["hasStandbyInInstalled"])

    def test_zoning_setback_violation_fails_verdict(self):
        """Regression: meeting sound limits while violating physical zoning setback must fail evaluateOrdinance."""
        script = (
            "const iso = require(process.argv[1]);\n"
            "const site = iso.buildProposalSite({it_mw:10, cooling:'chiller', mode:'grid', mitigations:{quiet:true, wall:true}});\n"
            "const prof = iso.computeProfiles(site, 'iso', 1500, 50);\n"
            "const f = site.fence, cz = (f[1]+f[3])/2;\n"
            "const lv = iso.levelAt(f[2]+100, cz, site.srcs, site.barriers, site.veg, 'iso');\n"
            "const ev = iso.evaluateOrdinance(prof, [Object.assign({label:'East 100 m', dist_m:100}, lv)], {day_dba:60, night_dba:55, setback_m:305, measurement_point:'property_line'});\n"
            "console.log(JSON.stringify({pass: ev.pass, setback_meets_rule: ev.setback_meets_rule, over_setback: ev.counts.over_setback}));\n"
        )
        proc = subprocess.run(["node", "-e", script, str(ROOT / "viz" / "iso9613.js")], capture_output=True, text=True, check=True)
        res = json.loads(proc.stdout)
        self.assertFalse(res["pass"])
        self.assertFalse(res["setback_meets_rule"])
        self.assertEqual(res["over_setback"], 1)

    def test_tower_count_override_respected(self):
        """Regression: tower_count override must control cooling tower cell count in both Python and JS."""
        auto = sp.screen_proposal({"it_mw": 50, "cooling": "tower", "mode": "grid", "home_dist_m": 200})
        one = sp.screen_proposal({"it_mw": 50, "cooling": "tower", "mode": "grid", "home_dist_m": 200, "tower_count": 1})
        self.assertGreater(auto["counts"]["tower"], 1)
        self.assertEqual(one["counts"]["tower"], 1)
        self.assertGreater(auto["dba"], one["dba"] + 5.0)
        proc = subprocess.run(
            ["node", "-e", "const iso=require(process.argv[1]); const s=iso.buildProposalSite({it_mw:50,cooling:'tower',tower_count:1}); console.log(s.summary.counts.tower);", str(ROOT / "viz" / "iso9613.js")],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(int(proc.stdout.strip()), 1)

    def test_campus_layouts_js_python_parity(self):
        """Verify 'far' and 'inner' campus layouts match within 0.1 dB between JS and Python."""
        cases = [
            {"it_mw": 50, "cooling": "chiller", "mode": "grid", "layout": "far", "home_dist_m": 200},
            {"it_mw": 50, "cooling": "chiller", "mode": "grid", "layout": "inner", "home_dist_m": 200},
        ]
        script = (
            "const iso = require(process.argv[1]);\n"
            "const cases = JSON.parse(process.argv[2]);\n"
            "const out = cases.map(c => {\n"
            "  const site = iso.buildProposalSite(c);\n"
            "  const f = site.fence, cx = (f[0]+f[2])/2, cz = (f[1]+f[3])/2, d = c.home_dist_m;\n"
            "  const pts = {W:[f[0]-d,cz], E:[f[2]+d,cz], N:[cx,f[3]+d], S:[cx,f[1]-d]};\n"
            "  const lvs = Object.fromEntries(Object.entries(pts).map(([k,p]) => [k, iso.levelAt(p[0],p[1],site.srcs,site.barriers,site.veg,'iso')]));\n"
            "  const side = Object.keys(lvs).reduce((a,b) => lvs[b].dba > lvs[a].dba ? b : a);\n"
            "  return { side, dba: lvs[side].dba, east: lvs.E.dba };\n"
            "});\n"
            "console.log(JSON.stringify(out));\n"
        )
        proc = subprocess.run(["node", "-e", script, str(ROOT / "viz" / "iso9613.js"), json.dumps(cases)], capture_output=True, text=True, check=True)
        js_out = json.loads(proc.stdout)
        std = sp.screen_proposal({"it_mw": 50, "cooling": "chiller", "mode": "grid", "layout": "standard", "home_dist_m": 200})
        for cfg, js_r in zip(cases, js_out):
            py_r = sp.screen_proposal(cfg)
            self.assertAlmostEqual(py_r["dba"], js_r["dba"], delta=0.11)
        # Inner ring layout should meaningfully reduce loudest side compared to standard open yards
        inner_py = sp.screen_proposal(cases[1])
        self.assertLess(inner_py["dba"], std["dba"])

        # Regression: 10 MW hybrid inner layout must keep all equipment strictly inside the central yard (not inside perimeter halls)
        # AND 500 MW inner layout must preserve the exact requested footprint_m2.
        yard_script = (
            "const iso = require(process.argv[1]);\n"
            "const s = iso.buildProposalSite({it_mw:10, cooling:'hybrid', mode:'outage', layout:'inner'});\n"
            "const bad = s.equipPoints.filter(p => s.buildings.some(b => p[1] >= b[0] && p[1] <= b[2] && p[2] >= b[1] && p[2] <= b[3]));\n"
            "const s500 = iso.buildProposalSite({it_mw:500, cooling:'drycooler', mode:'grid', layout:'inner'});\n"
            "const area500 = s500.buildings.reduce((acc, b) => acc + (b[2]-b[0])*(b[3]-b[1]), 0);\n"
            "console.log(JSON.stringify({bad: bad.length, area500, target500: s500.summary.footprint_m2}));\n"
        )
        yard_proc = subprocess.run(["node", "-e", yard_script, str(ROOT / "viz" / "iso9613.js")], capture_output=True, text=True, check=True)
        yr = json.loads(yard_proc.stdout)
        self.assertEqual(yr["bad"], 0)
        self.assertAlmostEqual(yr["area500"], yr["target500"], delta=1.0)

    def test_auralize_and_measured_evidence_mirror(self):
        """Verify viz/auralize.js pure gain math and measured_evidence.js mirror parity."""
        script = (
            "const a = require(process.argv[1]);\n"
            "const b45 = a.estimateBands(45, 51, 'chiller');\n"
            "const b60 = a.estimateBands(60, 72, 'diesel');\n"
            "const g45 = a.computeBandGains(b45);\n"
            "const g60 = a.computeBandGains(b60);\n"
            "const normRatio = a.bandBandwidthNorm(125) / a.bandBandwidthNorm(1000);\n"
            "console.log(JSON.stringify({len: g45.length, g45sum: g45.reduce((x,y)=>x+y,0), g60sum: g60.reduce((x,y)=>x+y,0), normRatio}));\n"
        )
        proc = subprocess.run(["node", "-e", script, str(ROOT / "viz" / "auralize.js")], capture_output=True, text=True, check=True)
        res = json.loads(proc.stdout)
        self.assertEqual(res["len"], 8)
        self.assertGreater(res["g60sum"], res["g45sum"])
        self.assertAlmostEqual(res["normRatio"], (1000.0 / 125.0) ** 0.5, places=4)

        raw_json = json.loads((ROOT / "research" / "datasets" / "measured-noise-readings.json").read_text(encoding="utf-8"))
        js_txt = (ROOT / "data" / "measured_evidence.js").read_text(encoding="utf-8")
        mirror = json.loads(js_txt[js_txt.index("=") + 1:].strip().rstrip(";"))
        self.assertEqual(raw_json, mirror)

    def test_batch_csv_cli(self):
        with tempfile.TemporaryDirectory() as td:
            in_csv = Path(td) / "in.csv"
            out_csv = Path(td) / "out.csv"
            in_csv.write_text("name,it_mw,cooling,mode,home_dist_m\nSite A,25,chiller,grid,200\nSite B,150,drycooler,grid,400\n")
            rc = sp.main(["--batch", str(in_csv), "--out", str(out_csv), "--night-dba", "50"])
            self.assertEqual(rc, 0)
            lines = out_csv.read_text().strip().splitlines()
            self.assertEqual(len(lines), 3)
            self.assertIn("Site A", lines[1])
            self.assertIn("Site B", lines[2])

    def test_js_matches_canonical_sources_and_noise_py(self):
        """Verify viz/iso9613.js constants match data/noise_sources.json and tools/noise.py bit-for-bit."""
        sources = json.loads((ROOT / "data" / "noise_sources.json").read_text(encoding="utf-8"))
        # Read constant arrays from tools/noise.py via AST/regex without triggering its top-level twin load
        import ast
        tree = ast.parse((ROOT / "tools" / "noise.py").read_text(encoding="utf-8"))
        noise_consts = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("BANDS", "AW", "CW", "ALPHA", "FOL_SHORT", "FOL_PER_M", "SHAPES", "RX_H"):
                    noise_consts[name] = ast.literal_eval(node.value)

        script = (
            "const iso = require(process.argv[1]);\n"
            "console.log(JSON.stringify({\n"
            "  BANDS: iso.BANDS, AW: iso.AW, CW: iso.CW, ALPHA: iso.ALPHA, RX_H: iso.RX_H,\n"
            "  SHAPES: iso.SHAPES, KINDS: iso.KINDS\n"
            "}));\n"
        )
        proc = subprocess.run(["node", "-e", script, str(ROOT / "viz" / "iso9613.js")], capture_output=True, text=True, check=True)
        js = json.loads(proc.stdout)

        for key in ("BANDS", "AW", "CW", "ALPHA", "RX_H", "SHAPES"):
            self.assertEqual(js[key], noise_consts[key], f"viz/iso9613.js {key} drifted from tools/noise.py")
        for kind, ref in sources.items():
            self.assertIn(kind, js["KINDS"], f"Missing kind {kind} in viz/iso9613.js")
            self.assertEqual(js["KINDS"][kind]["std"], ref["std"], f"{kind}.std drifted from data/noise_sources.json")
            self.assertEqual(js["KINDS"][kind]["quiet"], ref["quiet"], f"{kind}.quiet drifted from data/noise_sources.json")
            self.assertEqual(js["KINDS"][kind]["parts"], ref["parts"], f"{kind}.parts drifted from data/noise_sources.json")

    def test_js_python_numerical_parity(self):
        """Verify viz/iso9613.js and tools/screen_proposal.py match within 0.1 dB across modes and mitigations."""
        cases = [
            {"it_mw": 50, "cooling": "chiller", "mode": "grid", "home_dist_m": 150, "mitigations": {}},
            {"it_mw": 150, "cooling": "drycooler", "mode": "grid", "home_dist_m": 250, "mitigations": {"quiet": True, "wall": True}},
            {"it_mw": 40, "cooling": "chiller", "mode": "outage", "home_dist_m": 300, "mitigations": {"berm": True, "veg": True}},
            {"it_mw": 100, "cooling": "hybrid", "mode": "gas_turbine", "home_dist_m": 400, "mitigations": {"night": True}},
        ]
        script = (
            "const iso = require(process.argv[1]);\n"
            "const cases = JSON.parse(process.argv[2]);\n"
            "const out = cases.map(c => {\n"
            "  const site = iso.buildProposalSite(c);\n"
            "  const f = site.fence, cx = (f[0]+f[2])/2, cz = (f[1]+f[3])/2, d = c.home_dist_m;\n"
            "  const pts = {W:[f[0]-d,cz], E:[f[2]+d,cz], N:[cx,f[3]+d], S:[cx,f[1]-d]};\n"
            "  const lvs = Object.fromEntries(Object.entries(pts).map(([k,p]) => [k, iso.levelAt(p[0],p[1],site.srcs,site.barriers,site.veg,'iso')]));\n"
            "  const side = Object.keys(lvs).reduce((a,b) => lvs[b].dba > lvs[a].dba ? b : a);\n"
            "  const maxDbc = Math.max(...Object.values(lvs).map(x => x.dbc));\n"
            "  const maxCa = Math.max(...Object.values(lvs).map(x => x.ca_gap));\n"
            "  return { side, dba: lvs[side].dba, dbc: maxDbc, ca_gap: maxCa };\n"
            "});\n"
            "console.log(JSON.stringify(out));\n"
        )
        proc = subprocess.run(
            ["node", "-e", script, str(ROOT / "viz" / "iso9613.js"), json.dumps(cases)],
            capture_output=True, text=True, check=True,
        )
        js_results = json.loads(proc.stdout)
        for cfg, js_r in zip(cases, js_results):
            py_r = sp.screen_proposal(cfg)
            self.assertAlmostEqual(py_r["dba"], js_r["dba"], delta=0.11, msg=f"dBA mismatch for {cfg}")
            self.assertAlmostEqual(py_r["dbc"], js_r["dbc"], delta=0.11, msg=f"dBC mismatch for {cfg}")
            self.assertAlmostEqual(py_r["ca_gap"], js_r["ca_gap"], delta=0.11, msg=f"C-A mismatch for {cfg}")

    def test_worker_message_contract_and_parity(self):
        """Verify viz/iso9613-worker.js handles {id, payload} via importScripts and matches screen_proposal.py."""
        script = """
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const vizDir = process.argv[1];
const msgs = [];
const sandbox = {
  setTimeout, clearTimeout, Float32Array, Math, Number, Object, Array, String, Set, TypeError, Error, Infinity, isFinite,
  postMessage(data, transfer) { msgs.push({ data, transferLen: (transfer || []).length }); },
  importScripts(rel) {
    const code = fs.readFileSync(path.join(vizDir, rel), 'utf8');
    vm.runInContext(code, ctx, { filename: rel });
  },
};
sandbox.self = sandbox;
sandbox.globalThis = sandbox;
const ctx = vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(vizDir, 'iso9613-worker.js'), 'utf8'), ctx, { filename: 'iso9613-worker.js' });

// Burst two messages back-to-back: worker coalesces and processes latest, then test an invalid ordinance error reply
sandbox.onmessage({ data: { id: 1, payload: { cfg: { it_mw: 10, cooling: 'chiller', mode: 'grid', method: 'iso', home_dist_m: 200, mitigations: { wall_height_m: 6, berm_height_m: 5 } }, ord: { day_dba: 60, night_dba: 50, max_dbc: 65, max_ca_gap: 15, tonal_penalty: 0, setback_m: 152, measurement_point: 'property_line', gen_test_rule: 'daytime_only' }, unit: 'ft' } } });
sandbox.onmessage({ data: { id: 2, payload: { cfg: { it_mw: 50, cooling: 'chiller', mode: 'grid', method: 'iso', home_dist_m: 150, mitigations: { wall_height_m: 6, berm_height_m: 5 } }, ord: { day_dba: 60, night_dba: 50, max_dbc: 65, max_ca_gap: 15, tonal_penalty: 0, setback_m: 152, measurement_point: 'property_line', gen_test_rule: 'daytime_only' }, unit: 'ft' } } });
setTimeout(() => {
  sandbox.onmessage({ data: { id: 3, payload: { cfg: { it_mw: 10, mitigations: {} }, ord: { day_dba: 'bad' } } } });
  setTimeout(() => {
    const ok = msgs[0];
    const err = msgs[1];
    console.log(JSON.stringify({
      count: msgs.length,
      okId: ok.data.id,
      transferLen: ok.transferLen,
      gridLen: ok.data.result.grid.gridA.length,
      mitLen: ok.data.result.mitRows.length,
      maxDba: ok.data.result.evalRes.max.dba,
      maxDbc: ok.data.result.evalRes.max.dbc,
      pass: ok.data.result.evalRes.pass,
      errId: err.data.id,
      hasError: typeof err.data.error === 'string' && err.data.error.length > 0,
    }));
  }, 30);
}, 30);
"""
        proc = subprocess.run(
            ["node", "-e", script, str(ROOT / "viz")],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(proc.stdout)
        py = sp.screen_proposal(
            {"it_mw": 50, "cooling": "chiller", "mode": "grid", "home_dist_m": 150},
            {"day_dba": 60, "night_dba": 50, "max_dbc": 65, "max_ca_gap": 15, "tonal_penalty": 0, "setback_m": 152},
        )
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["okId"], 2)
        self.assertEqual(out["transferLen"], 2)
        self.assertEqual(out["gridLen"], 68 * 52)
        self.assertEqual(out["mitLen"], 7)
        self.assertAlmostEqual(out["maxDba"], py["dba"], delta=0.11)
        self.assertAlmostEqual(out["maxDbc"], py["dbc"], delta=0.11)
        self.assertEqual(out["pass"], py["pass_ordinance"])
        self.assertEqual(out["errId"], 3)
        self.assertTrue(out["hasError"])


if __name__ == "__main__":
    unittest.main()
