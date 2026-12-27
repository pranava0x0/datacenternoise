# Does the highest modeled level change sides with frequency weighting?

Open [the four-side comparison](../viz/noise.html?twin=aws-new-carlisle-in&mode=outage&variant=inner#weighting). This stored scenario illustrates three different answers at 150 m. South has the highest A-weighted level, east the highest C-weighted level and west the largest C−A difference. Changing the comparison distance leaves the map, the 150 m headline and the underlying scenario unchanged. Copy link retains a nondefault distance in `weight_m`.

## Test declared before counting

Compare all stored cases at 150 m. Use the four model-axis points beyond the fence midpoints, each paired with its own A and C levels. Compare the A and C maxima independently, keep all ties at the stored precision and calculate the gap within each point. A split requires **no overlap** between the two sets of leading sides. These points sample neither the full perimeter nor a set of homes. Map axes can be rotated relative to geographic north.

The source is `tools/noise.py` at `54f18a4b924e83b054ad64f339da4c8508087ce5`, SHA-256 `081ecbc90bb66ba608158b31957e1e4d106593253f0a88ff00bba2981aa5a1f5`. See lines 41–43 for octave weightings, 545–554 and 618–637 for energy sums, 582–588 for points and 667–676 for stored fields. The solver sums weighted energies from eight modeled octaves (63 Hz to 8 kHz) and stores levels rounded to 0.1 dB. The viewer subtracts in integer tenths, before any hypothetical tonal rating adjustment. A gap can differ by up to 0.1 dB from subtracting the unrounded levels. That is a rounding bound only.

## Results

| Comparison at 150 m | Cases out of 4,904 |
|---|---:|
| A and C leaders disjoint | 661 |
| A, C and gap leaders all pairwise disjoint | 257 |
| Multiple sides tied for highest A | 283 |
| Multiple sides tied for highest C | 335 |
| First highest-A side in west, east, north, south order misses highest C | 807 |
| At least one paired gap reaches 15 dB | 774 |
| First highest-A side falls below 15 dB while another point reaches it | 524 |

The headline still selects the first highest-A side. The extra 146 misses beyond the 661 splits arise from tied A levels where another tied side also leads in C. The largest difference between highest C and C at the headline point is 5.0 dB in [one modeled generator test with the LBNL settings](../viz/noise.html?twin=stargate-abilene-tx&mode=test&method=lbnl#weighting). The four-side panel compares highest C with the **largest** C across all A leaders, so a shared leader always counts as agreement.

As a post hoc sensitivity check, require the A maximum to exceed A on every C leader by at least 1 dB and vice versa. Only 57 cases meet both margins. The chosen margin tests ranking stability. It has no perceptual, statistical or legal significance. The 20 payloads contribute different numbers of related scenarios, so counts cannot estimate prevalence at operating sites. No field measurement, calibration, background or matched averaging window is asserted.

## Why a gap cannot identify a tone

The [OSHA Technical Manual, section III, chapter 5, weighting networks](https://www.osha.gov/otm/section-3-health-hazards/chapter-5) explains the stronger low-frequency attenuation in A weighting. In a synthetic single-octave control, the model's C and A corrections coincide at 1 kHz. At 125 Hz they give a difference of −0.2 − (−16.1) = 15.9 dB. An octave total alone contains no information about how concentrated the sound was within that band. The same modeled difference can result with or without a narrow tone.

The viewer retains 15 dB only as a prompt to examine the spectrum. For technical context, [NSW EPA, Noise Policy for Industry, Fact Sheet C, Table C1, printed p. 57](https://www.epa.nsw.gov.au/sites/default/files/17p0524-noise-policy-for-industry.pdf#page=62) uses same-period source levels and additional one-third-octave evidence for low-frequency assessment. Tonality has separate spectral tests. The viewer does not apply that policy. The listening illustration synthesizes a spectrum and can add a tone. It cannot verify an operating sound.

The NSW EPA PDF was checked in memory on 2026-12-27 at 08:02 UTC, including visual review of PDF page 62. SHA-256 of 1,481,577 bytes was `64538706bf6535dd2284b83016fb5f8b5aac5c04edc70db0e8fb2fd48a5b15ee`. OSHA was checked by section only.

## Replay

Run `python3 -B -S -m unittest discover -s tests -p test_weighting.py`. Python independently compares all levels, paired differences and leader sets with the actual JavaScript comparison at 50, 150, 300 and 600 m. The 19,616 comparisons cover 78,464 paired points. Synthetic checks exercise missing and duplicate points, ties, nonfinite values, the 15 dB boundary and the octave controls. The regression reads existing payloads without running the solver.
