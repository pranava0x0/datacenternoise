"""Fixed, rounded comparisons only. All acoustic inputs in these tests are synthetic."""
import math
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'viz/noise.html').read_text()
PANEL = HTML.split('id="ambient"', 1)[1].split('</section>', 1)[0]
DOC = (ROOT / 'docs/ambient-replay.md').read_text()
SUMMARIES = [
    ('LT-1 · Jun 29', '0.5', '1.2'),
    ('LT-1 · Jun 30', '0.7', '1.2'),
    ('LT-2 · Jun 29', '0.4', '4.1'),
    ('LT-2 · Jun 30', '0.5', '7.0'),
]


def dnl(levels):
    if len(levels) != 24 or not all(map(math.isfinite, levels)):
        raise ValueError('Expected a complete day')
    energy = [10 ** (level / 10) for level in levels]
    day = sum(energy[7:22])
    night = sum(energy[:7] + energy[22:])
    return 10 * math.log10((day + 10 * night) / 24)


def add(a, b):
    return 10 * math.log10(10 ** (a / 10) + 10 ** (b / 10))


class AmbientReplay(unittest.TestCase):
    def test_labels_match_graphic_and_documentation(self):
        rows = re.findall(r'<div class="row">(.*?)</div>', PANEL, re.S)
        self.assertEqual(len(rows), len(SUMMARIES))
        for row, (label, daily, largest) in zip(rows, SUMMARIES):
            self.assertIn(f'<span>{label}</span>', row)
            self.assertIn(f'style="--dnl:{daily};--max-rise:{largest}"', row)
            self.assertIn(f'class="daily">+{daily}</span>', row)
            self.assertIn(f'class="hourly">+{largest}</span>', row)
            self.assertIn(f'| {label} | +{daily} dB | +{largest} dB |', DOC)
        for phrase in ('50 dB(A)', '0.4–0.6 dB', '6.5–7.4 dB', 'tn=245768#page=28'):
            self.assertIn(phrase, PANEL)
            self.assertIn(phrase, DOC)
        self.assertIn('0.4163 dB', DOC)

    def test_static_aggregate_only(self):
        self.assertNotRegex(PANEL, r'<(?:script|input|select|canvas|button|iframe)\b|data-')
        self.assertNotRegex(HTML, r'id="ambient-(?:records|experiment|source|hour|day)"')
        self.assertNotIn('rise-plot', HTML)
        for text in (PANEL, DOC, Path(__file__).read_text()):
            self.assertNotRegex(text, r'(?:\b\d{2}\s*,\s*){12}')
        self.assertEqual(PANEL.count('class="track"'), 4)

    def test_constant_synthetic_pair(self):
        # Equal levels double the energy in every hour and in weighted DNL.
        a = 38
        self.assertAlmostEqual(dnl([a] * 24), a + 10 * math.log10(105 / 24))
        self.assertAlmostEqual(dnl([add(a, a)] * 24) - dnl([a] * 24), 10 * math.log10(2))

    def test_synthetic_loud_day_quiet_night(self):
        hours = [39] * 7 + [72] * 15 + [39] * 2
        source = 50
        combined = [add(h, source) for h in hours]
        rise = dnl(combined) - dnl(hours)
        source_dnl = source + 10 * math.log10(105 / 24)
        self.assertAlmostEqual(rise, add(dnl(hours), source_dnl) - dnl(hours))
        self.assertLess(rise, 1)
        self.assertGreater(max(y - x for x, y in zip(hours, combined)), 11)
        self.assertGreater(dnl(hours), sum(hours) / 24 + 5)

    def test_night_boundaries_and_missing_hours(self):
        def pulse(h):
            levels = [30] * 24
            levels[h] = 65
            return dnl(levels)
        self.assertGreater(pulse(6), pulse(7))
        self.assertGreater(pulse(22), pulse(21))
        self.assertEqual(pulse(6), pulse(22))
        for bad in ([35] * 23, [35] * 23 + [math.nan]):
            with self.assertRaises(ValueError):
                dnl(bad)
