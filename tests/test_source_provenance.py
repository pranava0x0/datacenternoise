"""Offline evidence and numerical checks for the 06541f5 metadata correction."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import noise_data
import screen_national
import screen_proposal
from publish_noise import publication_script


class SourceProvenance(unittest.TestCase):
    def test_proposal_spectra_and_cli(self):
        # The single-band filing and the generic broadband model have different bases.
        self.assertAlmostEqual(79 + screen_proposal.AW[1], 62.9)
        for quiet, powers, expected in [
            (False, {'xfmr': 79, 'chiller': 99}, (49.8, 54.1)),
            (True, {'xfmr': 75, 'chiller': 93}, (43.8, 48.1)),
        ]:
            site = screen_proposal.build_proposal_site(dict(it_mw=10, mitigations=dict(quiet=quiet)))
            levels = {kind: bands for kind, x, z, h, bands in site['srcs']}
            for kind, power in powers.items():
                self.assertEqual(screen_proposal.KINDS[kind]['confidence'], 'estimate')
                energy = sum(10 ** ((level + weight) / 10)
                             for level, weight in zip(levels[kind], screen_proposal.AW))
                self.assertAlmostEqual(10 * math.log10(energy), power)
            args = [sys.executable, '-B', '-S', 'tools/screen_proposal.py', '--it-mw', '10']
            result = json.loads(subprocess.check_output(args + (['--quiet'] if quiet else []), cwd=ROOT))
            self.assertEqual((result['dba'], result['dbc']), expected)

    def test_payload_sources_and_results(self):
        catalog = json.loads((ROOT / 'data/noise_sources.json').read_text())
        transformer = catalog['xfmr']
        for text in ('79 dB linear', '125 Hz', '63 dB(A)', '75 dB specification', 'uncertain'):
            self.assertIn(text, transformer['basis'])
        self.assertEqual({url.split('#')[-1] for url in transformer['source_urls']},
                         {'page=2', 'page=8', 'page=9'})
        for text in ('range averages', 'XE 280', '100 standard', '94 extra-low', 'not universal'):
            self.assertIn(text, catalog['chiller']['basis'])

        # Hash the original result bytes including grid strings and numeric spelling.
        digest = hashlib.sha256()
        count = generic = labeled = 0
        changed_point = {}
        for tid in noise_data.twins(ROOT):
            cfg = json.loads((ROOT / 'twins' / tid / 'noise.json').read_text())
            script = Path(noise_data.path(ROOT, tid)).read_text()
            data = json.loads(script.removeprefix(noise_data.PREFIX).strip().removesuffix(';'))
            self.assertEqual(data['config'], cfg.get('config', []), tid)
            self.assertEqual(data['site_note'], cfg.get('site_note', ''), tid)
            self.assertEqual(data['ordinance'], cfg.get('ordinance'), tid)
            if data['homes']:
                # Independently clamp the point to the modeled rectangle, then
                # compare unrounded distances with the array index as tie break.
                x0, z0, x1, z1 = data['site']['fence']
                def distance(h):
                    x, z = h['x'], h['z']
                    return math.dist((x, z), (min(max(x, x0), x1), min(max(z, z0), z1)))
                distances = [distance(h) for h in data['homes']]
                d, index = min((d, i) for i, d in enumerate(distances) if math.isfinite(d))
                if index and tid in noise_data.studied(ROOT):
                    changed_point[tid] = index
                for result in data['results'].values():
                    self.assertTrue(math.isfinite(result['homes'][index]))
                    self.assertEqual(len(result['home_kinds']), min(3, len(distances)))
                if tid == 'xai-southaven-colonial-hills':
                    self.assertEqual((round(distances[0]), round(d)), (476, 382))
                    base = data['results']['grid|base']
                    self.assertEqual(base['home_kinds'][index]['chiller'], 46.2)
            if tid == 'cyrusone-chandler-az':
                row = next(r for r in data['config'] if 'chillers' in r['element'])
                self.assertEqual((row['count'], row['basis']), (24, 'reported'))
                self.assertIn('assumed', row['level'])
                self.assertIn('screening benchmark only', data['site_note'])
                self.assertEqual(data['default_limit']['dba'], 50)
                self.assertEqual(data['results']['grid|quiet']['home_kinds'][0]['chiller'], 43.5)
            for kind in ('xfmr', 'chiller'):
                override = cfg.get('kind_overrides', {}).get(kind, {})
                self.assertEqual(data['kinds'][kind], {**catalog[kind], **override}, tid)
            xfmr = data['kinds']['xfmr']
            self.assertEqual(xfmr['confidence'], 'estimate')
            studied = tid in noise_data.studied(ROOT)
            if tid == 'martin-santa-clara-ca':
                self.assertEqual((xfmr['std'], xfmr['quiet']), (95, 95))
                self.assertIn('100 MVA', xfmr['name'])
                self.assertEqual(xfmr['source_urls'], [])
                self.assertNotIn('trane.com', str(data['kinds']['chiller']))
            else:
                self.assertEqual(xfmr, transformer)
                generic += studied
            for row in data['config']:
                self.assertNotIn('Coal City filing', row.get('level', ''))
                labeled += studied and 'assumed broadband hum' in row.get('level', '')
            self.assertNotIn('Lowest-noise catalogue', script)
            self.assertTrue(publication_script(script) == script, tid)
            if not studied:    # sites added from complaints are outside the pinned result set
                continue
            script = Path(noise_data.study_path(ROOT, tid)).read_text()    # what the published studies used
            raw = script.split(',"results":', 1)[1].split(',"profile_d":', 1)[0]
            digest.update((tid + '\0' + raw + '\n').encode())
            count += len(json.loads(raw))
        self.assertEqual((count, generic, labeled), (4904, 19, 7))
        self.assertEqual(changed_point, {'xai-southaven-colonial-hills': 1, 'marathon-granbury-tx': 1,
                                         'dowagiac-mi': 5, 'great-oak-aws-manassas': 4})
        self.assertEqual(digest.hexdigest(), '48b430d22bcdcbf08f293d2dd50893dcf50b28b9fce19fada9a805eca375704f')

    def test_public_links_and_exports(self):
        screen = (ROOT / 'viz/screener.html').read_text()
        site = (ROOT / 'viz/noise.html').read_text()
        for page in (screen, site):
            self.assertNotIn('noise_sources.json', page)
            self.assertNotIn('martin-york-acoustics', page)
            self.assertIn('© OpenStreetMap contributors', page)
            self.assertIn('opendatacommons.org/licenses/odbl/1-0/', page)
        self.assertIn('github.com/microsoft/GlobalMLBuildingFootprints', site)
        self.assertIn('RTAF-SLB001-GB_0620.pdf#page=7', screen)
        self.assertIn('forAHJ-R2.pdf#page=9', screen)
        self.assertNotIn('Ordinance limit tested', site)
        csv = screen.split("$('btncsv').addEventListener", 1)[1].split('\n  });', 1)[0]
        self.assertEqual(hashlib.sha256(csv.encode()).hexdigest(),
                         '9531d25fda6fb0f44ba0414f26ee3d289c8fd072771cb99945959f519b57ab9a')

    def test_national_evidence_projection(self):
        # PR12 (da7e792) snapshots hashed with just the six approved strings
        # replaced by null. This check also runs in a shallow checkout.
        frozen = {
            'cases': '319ba63feea4256630e591028a0bfd7b85fed9373d25115a8a349b67cae31941',
            'national': '1f15e7f368ecd0573790188d8bef0a225837d0b8bbcb324b5dc826dd011f7e40',
        }
        sites = {'dowagiac-mi', 'great-oak-aws-manassas'}
        for name, digest in frozen.items():
            path = ROOT / 'data' / f'noise-{name}.json'
            data = json.loads(path.read_bytes())
            rows = data if name == 'cases' else data['checks']
            if name == 'national':
                for row in rows:
                    # Project only the authored context onto the saved results.
                    text, level = screen_national.MEASURED.get(row['twin'], (None, None))
                    self.assertIsNone(level)
                    self.assertIsNone(row['measured_dba'])
                    row['measured'] = text

            indent = 1 if name == 'cases' else 0
            expected = json.dumps(data, indent=indent).encode()
            mirror = f'window.{name.upper()} = {json.dumps(data)};\n'.encode()
            for file, content in [(path, expected), (path.with_suffix('.js'), mirror)]:
                self.assertEqual(hashlib.sha256(file.read_bytes()).digest(),
                                 hashlib.sha256(content).digest(), file.name)

            corrected = [r for r in rows if r['twin'] in sites]
            self.assertCountEqual([r['twin'] for r in corrected], sites)
            for row in corrected:
                self.assertEqual(row['measured'], screen_national.MEASURED[row['twin']][0])
                row['measured'] = None
                if name == 'cases':
                    row['action'] = None
            masked = json.dumps(data, indent=indent).encode()
            self.assertEqual(hashlib.sha256(masked).hexdigest(), digest)

        # Keep the complete national artifact pins as well as the PR12 invariant.
        for suffix, sha in [('js', '1223864e635462f46fd133302a7daa4b164c492c4351c8f549177c3db0d08ad6'),
                            ('json', 'd078496b079a6f3be1ff2f01cd6087c23180103165fd2158af828758c9ffe977')]:
            self.assertEqual(hashlib.sha256((ROOT / f'data/noise-national.{suffix}').read_bytes()).hexdigest(), sha)

    def test_browser_sources_and_selectors(self):
        subprocess.run(['node', 'tests/source_provenance.js'], cwd=ROOT, check=True)
