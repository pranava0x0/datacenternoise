# When could walls beat quieter equipment?

[Compare the six sites in the viewer](../viz/noise.html?twin=great-oak-aws-manassas#diesel-study). With the saved quiet package, **zero of 1,108 modeled home locations** switch which option gives the lower level between grid operation and an outage. Leave diesel unchanged and **308 switch at a 1 dB margin**. None switch at 3 dB. The practical question for a design review is whether the proposed generator package supports the assumed reduction at the relevant load, including the exhaust.

## Question and controls

Before counting, ask whether the ordering of walls alone and quieter equipment alone reverses at the **same** modeled home proxy. Require opposite leads of at least 1 dB each, then repeat at 3 dB. Use facility-only A-weighted levels, pairing by index within the same payload. Separately compare the wall reduction in A and C at four fixed points 150 m outward from the fence midpoints. These are the only points used for the weighting comparison. Home arrays store A alone.

Use the default ISO cases in main `6f77f4408909520538e44e4733cc89febe6cd6d7`. Of 20 payloads, eight lack mapped homes and six more lack at least one required result. Include all remaining proxies with equal weight. Require complete, finite, aligned arrays for `grid` and `outage` crossed with `base`, `wall` and `quiet`. Hold the source layout fixed. Compare each option separately with no other toggles, rating penalties or background. Both saved operating cases favor quiet equipment by at least 3 dB everywhere in this sample, even allowing for rounding.

## Follow-up sensitivity after the negative result

The six saved packages assume 6 dB less cooling sound power, 4 dB less transformer sound power where present, and 10 dB less diesel sound power. After seeing the initial result, specify a second test. Keep quiet grid equipment, give diesel **zero** reduction, and leave the wall case unchanged. First require reconstruction with the saved 10 dB reduction to agree within rounding at every proxy.

For an A-weighted level L use relative energy E(L) = 10^(L/10). Grid and outage share the non-diesel sources. Adding diesel changes the energy sum. For a uniform diesel reduction r in dB, compute

```text
D   = E(outage|base) − E(grid|base)
Qᵣ  = 10 log₁₀[ E(grid|quiet) + D × 10^(−r/10) ]
gap = Q₀ − (outage|wall)
```

Allow ±0.05 dB independently on every stored tenth. For the lower gap, decrease outage base and grid quiet, increase grid base and outage wall. Reverse those shifts for the upper gap. Reject a nonpositive diesel residual. The Q₁₀ interval overlaps the saved quiet outage interval at all 1,108 points. The source breakdowns available for just the first three proxies per site also show the 10 dB diesel change at all 18. This tests arithmetic consistency. It cannot establish the actual source spectrum or installed performance.

Count walls if the lower gap reaches the margin, equipment if the upper gap reaches its negative, otherwise unresolved. At 1 dB with unchanged diesel the outage counts are

| Sample | Proxies | Equipment lower | Unresolved | Walls lower |
|---|---:|---:|---:|---:|
| New Carlisle | 11 | 2 | 9 | 0 |
| Salem Township | 39 | 0 | 30 | 9 |
| Aurora | 35 | 2 | 33 | 0 |
| Chandler | 605 | 0 | 489 | 116 |
| Great Oak | 254 | 0 | 83 | 171 |
| Vantage VA2 | 164 | 0 | 152 | 12 |
| **All six** | **1,108** | **4** | **796** | **308** |

All 1,108 are unresolved at 3 dB in this sensitivity. Unresolved includes small differences. Chandler and Great Oak supply 859 points and 287 reversals. The pooled share cannot estimate population exposure or typical site performance. These are mapped buildings with uncertain occupancy. The model supplies no matched operating logs, outage duration, background, measurement window or field validation here. Neither margin is an audibility threshold or an ordinance test.

## Why a screen can change A and C differently

At each fixed point compute (base A − wall A) − (base C − wall C) in integer tenths of a decibel. Positive values mean the reduction is greater in A. Three of 24 grid and four of 24 outage comparisons reach +1 dB. Allowing ±0.2 dB from the four rounded inputs leaves only one grid comparison certain to reach that margin. Three outage values are negative at stored precision. The rounding allowance excludes uncertainty in the physical model.

The solver weights eight octaves from 63 Hz to 8 kHz. At 125 Hz it applies −16.1 dB for A and −0.2 dB for C. Longer wavelengths diffract farther into the shadow of a barrier, as illustrated by the [FHWA Noise Barrier Design Handbook, chapter 3, figure 9](https://www.fhwa.dot.gov/ENVIRonment/noise/noise_barriers/design_construction/design/design03.cfm). The solver considers paths over and around screens. Its generic 6 m ground screens and estimated diesel split at 3 and 6.5 m make the path geometry important. Both diesel grades use one fixed octave shape. A silencer that changes spectral shape or the power split could change the comparison. These broadband differences cannot isolate an octave, identify a tone or predict C at a home.

## Evidence and replay

The [July Coal City study, table 6, p. 8](https://coalcity-il.gov/wp-content/uploads/2026/07/44a.2026-0720-ADC-Coal-City-IL_Environmental-Noise-Study.pdf#page=8) and [October revision, table 7, p. 9](https://coalcity-il.gov/wp-content/uploads/2026/10/44a.261016-Project-Heartland-Environmental-Noise-Study_261410.0103_forAHJ-R2.pdf#page=9) give **111 dB linear and 101 dBA for one silenced 3516E input**. The filing derives sound power from silenced exhaust pressure data. The two weightings cannot establish an upgrade effect. The catalogue separately traces its generic 111 dBA baseline to a reported 3516C enclosure pressure and a surface conversion. Its 75 dBA at 7 m example plus the stated 32 dB conversion would give 107 dBA, distinct from the stored 101 dBA quiet input. These are different equipment references. Use the saved scenario differences only. The filed chiller discharge shape also leaves other radiation paths unverified.

SHA-256 of the July and October PDFs checked 2026-12-27, respectively

```text
2ef308f3384f5f00f8d02e5ec051a0746f95414b8c0f33517498672eeb00ede6
49a6acd4864515fc2df6e98de46a58fcb432b24682d1d116c44ff16baef49046
```

At the pinned revision see `data/noise_sources.json` under `diesel` for catalogue lineage and `tools/noise.py` lines 41–75, 288–359, 441–466, 511–553 and 618–678 for shapes, screens, operating modes, path losses and energy sums. Replay with Python 3.9+ and Node from the repository root.

```sh
python3 -B -S -m unittest discover -s tests -p test_diesel_study.py
```

The test selects from `data/noise-<id>.js`, checks the operating controls, recomputes all counts and compares the viewer script's labels, totals and bar proportions for both margins and all seven samples. No solver run, publication build or point export is required.
