# When a farther sample is louder

[Inspect the Wilmington model at 160 m](../viz/noise.html?twin=aws-wilmington-oh&mode=grid&variant=base&lim=50&profile_m=160#distance-study). Along its north model axis, grid/base falls to 39.2 dBA at 120 m, rises to 46.2 at 140 m and reaches 51.4 at 160 m. The first sample after the last one above 50 dBA is at **700 m**. Stopping at 120 m would give a different answer. This example was selected after counting to illustrate the pattern. The saved totals alone do not identify its cause.

## Tests fixed before counting

1. Does every modeled side profile decline or stay level? Look for at least one increase of 1 dB or more in a single 20 m step, allowing ±0.05 dB per stored tenth. This requires a stored increase of at least 1.1 dB. Smaller rises can also break monotonicity.
2. After a point at or below 50 dBA, does any later point exceed 50? Count once per path, including paths starting at or below 50. For a rounding check require an earlier point strictly below and a later point strictly above. The benchmark is an analytical choice. No rating adjustment is applied.
3. In default grid/base cases with mapped homes, does the nearest proxy differ by 3 dB or more from the same side’s 150 m point or either profile sample bracketing its fence offset? Require at least 3.1 dB stored separation to allow for rounding. Separate corners and points on or inside the fence.

Use all four paths in each of 4,904 saved scenarios, then separate the default grid/base subset to limit repeated variants. The paths run outward from modeled fence midpoints, with 101 samples from 0 through 2,000 m. Each sample is a modeled facility-only A-weighted sound pressure level at 1.5 m. The fixed 150 m receiver sits between the 140 and 160 m samples. Use its own result. As a geometry control, all 39,232 fixed 300 and 600 m values agree with their co-located profile samples.

| Profile result | All scenarios | Grid power, base layout, default method |
|---|---:|---:|
| Side profiles | 19,616 | 72 |
| At least one 1 dB step up after rounding allowance | 3,148 | 23 |
| Above after at or below 50 | 791 | 7 |
| Above after strictly below 50 | 769 | 7 |
| No sample above 50 | 6,295 | 13 |
| Still above 50 at 2,000 m | 7 | 0 |

Rows can overlap. In a follow-up check, 286 of the 769 clear cases had a later above-benchmark sample at least 100 m beyond a below-benchmark one. Six of the seven grid/base cases met that separation. These are related simulations with uneven coverage across 20 payloads. No prevalence estimate follows.

The viewer retains the existing sampled setback calculation. It uses the next sample after the last above, zero when none are above, and an unresolved distance when the last sample is still above. The four-path summary takes the largest such distance. The previous chart ended at 1,500 m and put dots on the benchmark at the reported distances, even for paths never above. The new cursor marks saved values through 2,000 m. “Jump to rise” selects the earliest at-or-below to above transition, breaking simultaneous ties in west, east, north, south order. Changing the optional tonal rating moves the comparison line. The plotted levels stay unadjusted. Copy link preserves a nonzero sample in metres as `profile_m`.

## Nearest mapped proxy versus fixed points

Use the stored point with the shortest plan distance to the modeled fence rectangle. Clamp each coordinate to the corresponding interval and take the Euclidean distance to that clamped point. Use stored coordinates before display rounding and keep the first equal-distance point. Compare levels by the same index in the same result. The points represent mapped buildings. Occupancy, façade location, access and property boundaries are unverified.

Eighteen payloads have `grid|base`. Ten of those also have mapped proxies. Four nearest points project onto a single side, five lie beyond a corner and one case has two points tied at zero distance. Keep the zero-distance case separate. For the four single-side matches, all four nearest offsets were shorter than 150 m. Absolute differences were at most 0.8 dB against that side’s fixed 150 m point and at most 2.3 dB against either adjacent distance sample. **None met the 3 dB margin.** The adjacent samples bracket distance only. A point displaced along the fence has a different propagation path.

Given the small single-side subset, a second comparison was specified before checking the four-point range. Among nine exterior cases, four nearest proxies were within the range of the four 150 m levels, three below and two above. One was outside by at least 3 dB after rounding allowance. This changes both direction and distance. It cannot isolate a distance effect, establish a conservative bound or validate a proxy. The viewer shows the selected case separately from the fixed study. It assigns no single side to a corner.

## Implications for measurement siting

A farther sample can have different contributions from equipment, intervening structures and ground. The solver includes distance, screening, diffraction and ground terms. Identifying which mechanism caused a particular rise would need matched source and path diagnostics or controlled reruns. The shape between points and beyond the final sample is unknown.

- Establish the intended receiver, source positions, operating load and time window first. Record ground, topography, intervening structures, reflective surfaces, microphone height and orientation, calibration, residual sound and weather. Keep a private survey sketch. For a suspected reversal, measure on both sides of it under comparable conditions and check the actual receiver separately.
- [Illinois Administrative Code, title 35, § 910.105(a)–(c)](https://ilga.gov/commission/jcar/admincode/035/035009100001050R.html) illustrates the geometry distinction. Its receiving-land procedure measures the 25 ft separation from the noise source. That origin coincides with the property line only when the source is contiguous to it. The text distinguishes reflective-surface precautions for audible discrete tones and specifies a 1.12–1.47 m tripod height. The model’s 1.5 m assumption does not reproduce that setup.
- [Environment Agency guidance on BS 4142, §§ 6.2 and 7.3](https://www.gov.uk/government/publications/method-implementation-document-mid-for-bs-4142/method-implementation-document-mid-for-bs-4142) discusses documenting locations and justifying a substitute using elevation, terrain, screening and residual sources. Use the applicable local procedure for any field work. Neither example establishes jurisdiction, actual exposure or compliance.

## Lineage and replay

At `82eb0781ff82a3cfe51ea2ca912b9c1d9b7a9bf3`, see [tools/noise.py](../tools/noise.py) lines 48, 100, 119, 441–466, 511–553, 582–588, 667–678 and 728–730. Solver SHA-256 is `081ecbc90bb66ba608158b31957e1e4d106593253f0a88ff00bba2981aa5a1f5`. Inputs are the 20 saved `data/noise-<id>.js` payloads listed by `tools/noise_data.py`. No solver or field measurements were run.

```sh
python3 -B -S -m unittest discover -s tests -p test_distance_study.py
```

The [test](../tests/test_distance_study.py) independently calculates the indices, step increases, sampled setbacks and matched comparisons in Python. It compares a digest of these results with JavaScript extracted from the viewer for every scenario. Synthetic cases cover ties, exact samples, corners, missing values and repeated crossings. No point coordinates are exported.

Selected source sections checked 2026-12-27 UTC. The Illinois text was available through the indexed official publication. Direct requests failed, so no original byte hash was verified. The UK HTML captured at 10:17 UTC had SHA-256 `2fa11763fa8522d89a0583960f49d4e5c8f5bda46f3d8f3f978663d436bdb04c`.
