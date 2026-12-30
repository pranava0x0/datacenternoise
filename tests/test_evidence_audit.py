"""Regression tests for acoustic source routing, public provenance, and source catalog completeness."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_js_assignment(path: Path):
    text = path.read_text(encoding='utf-8')
    return json.loads(text.split('=', 1)[1].strip().rstrip(';'))


class NoiseEvidenceAuditTests(unittest.TestCase):
    def test_adiabatic_drycoolers_routed_as_drycooler_not_chiller(self):
        expected = {
            'amd-helios-rd121': (3, 10),
            'schneider-rd115-rapidscale': (2, 11),
        }
        for tid, (n_chiller, n_drycooler) in expected.items():
            with self.subTest(twin=tid):
                cfg = json.loads((ROOT / f'twins/{tid}/noise.json').read_text(encoding='utf-8'))
                self.assertIn('drycooler', cfg['keys'])
                self.assertNotIn('drycooler', cfg['keys']['chiller'])
                payload = load_js_assignment(ROOT / f'data/noise-{tid}.js')
                grid = payload['geometry']['base']['sources']['grid']
                self.assertEqual(sum(1 for s in grid if s[0] == 'chiller'), n_chiller)
                self.assertEqual(sum(1 for s in grid if s[0] == 'drycooler'), n_drycooler)

    def test_aurora_public_provenance_and_chiller_level(self):
        text = (ROOT / 'twins/cyrusone-aurora-il/noise.json').read_text(encoding='utf-8')
        self.assertNotIn('research/raw/', text)
        cfg = json.loads(text)
        chiller_row = next(r for r in cfg['config'] if r['element'] == 'Air-cooled chillers')
        self.assertIn('99 dB(A)', chiller_row['level'])

    def test_vantage_real_site_flag_and_ordinance_caveat(self):
        cfg = json.loads((ROOT / 'twins/vantage-va2/noise.json').read_text(encoding='utf-8'))
        self.assertTrue(cfg.get('real_site'))
        self.assertIn('assumption', cfg['ordinance']['text'].lower())

    def test_source_catalog_includes_tower_and_used_options_have_urls(self):
        sources = json.loads((ROOT / 'data/noise_sources.json').read_text(encoding='utf-8'))
        self.assertIn('tower', sources)
        self.assertTrue(sources['tower']['source_urls'])
        srcopt = load_js_assignment(ROOT / 'data/source_options.js')
        for row in srcopt['table']:
            if row.get('used'):
                self.assertTrue(row.get('url', '').startswith('https://'), f"missing url on {row['component']}")


if __name__ == '__main__':
    unittest.main()
