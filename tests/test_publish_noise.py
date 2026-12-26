import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from publish_noise import publication_script, PREFIX


class PublicationMetadataTests(unittest.TestCase):
    def test_erratum_changes_only_legacy_descriptive_metadata(self):
        original = {'results': {'grid': [0, -0.0, 61.7333333333333]},
                    'provenance': [{'item': 'Frequency spectra', 'value': 'measured', 'confidence': 'confirmed', 'source': 'legacy'},
                                   {'item': 'Other', 'confidence': 'confirmed'}]}
        expected = copy.deepcopy(original)
        result = json.loads(publication_script(PREFIX + json.dumps(original) + ';')[len(PREFIX):].strip().removesuffix(';'))
        self.assertEqual(result.pop('provenance_erratum').split('.')[0], 'The legacy raw solver artifact labels catalogue spectra as measured/confirmed')
        row = result['provenance'][0]
        self.assertEqual(row['confidence'], 'estimate')
        self.assertIn('not measurements at this site', row['value'])
        result['provenance'][0] = expected['provenance'][0]
        self.assertEqual(result, expected)
        self.assertEqual(json.dumps(result['results']), json.dumps(original['results']))

    def test_other_global_scripts_are_unchanged(self):
        script = 'window.NATIONAL = {"checks": []};\n'
        self.assertEqual(publication_script(script), script)


if __name__ == '__main__':
    unittest.main()
