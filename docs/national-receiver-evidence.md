# National screen receiver check

## What the two numbers mean

The distance runs from a mapped building outline to the nearest eligible sample. The level is the highest modelled value among the sampled candidates. The aggregate does not identify which point produced that value. These numbers cannot be paired to infer attenuation or a setback.

The generator independently selects up to 30 nearest candidates under each building rule or 60 under the combined rule. A nearer candidate can displace a louder one when eligibility changes. The maxima have no guaranteed ordering. The generator excludes points closer than 40 m, counts tagged exclusions separately, and excludes probable homes inside 100 m. A missing level leaves the threshold result unknown. Occupancy is unverified. The page replaces section 5 of the archived method for display only. The snapshot retains the original wording.

| Receiver rule | Input distance field | Scored | Previous table distance different or missing | Above 55 dB(A) | Above 55 after assumed +5 dB |
|---|---|---:|---:|---:|---:|
| tagged homes | nearest_tagged_home_m | 735 | 451 | 47 | 106 |
| tagged and probable homes | nearest_building_home_m | 866 | 0 | 50 | 175 |
| both groups and residential edges | nearest_home_m | 884 | 357 | 102 | 239 |

Counts use the fitted setting in the 955-row OpenStreetMap snapshot dated 2026-11-22. The previous table always used the building distance. Eighteen rows have only an edge candidate. Distance mismatches alone cannot tell us how often the loudest point differs from the nearest.

The CSV retains its first ten columns. For every rule, legacy `nearest_home_m` copies the snapshot's `nearest_building_home_m` (tagged or probable), including blanks. The snapshot's similarly named `nearest_home_m` includes residential edges. Use CSV `nearest_receiver_m` with `nearest_receiver_kind` and `receiver_rule` for the selected set. The raw maximum is `highest_modeled_dba`. The effective and low/high CSV values include the selected adjustment. Equality does not exceed the threshold. The map and table show unadjusted levels with a separate comparison.

Proposal links start a separate scenario because outline distance cannot determine distance from a proposed fence. Sharing that scenario retains `from=national` and the proposal's own distance.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The map credits the source beside the graphic. Each exported row includes `osm_attribution` and `osm_license` so the notice travels with filtered records. See the [OSMF attribution guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines).

## Independent arithmetic and evidence limits

[Project Heartland, Coal City filing, 20 July 2026, pp. 7–8, Table 6](https://coalcity-il.gov/wp-content/uploads/2026/07/44a.2026-0720-ADC-Coal-City-IL_Environmental-Noise-Study.pdf) supplies the model input for the unattenuated chiller discharge. Summing the eight published octave powers after A weighting gives 104.5802 dB(A), consistent with the rounded 105. This tests the borrowed shape. The filing separates inlet and casing paths. Its equipment selection and operating fraction cannot establish national loading.

A synthetic 300 × 40 m outline at fitted K = 68 gives **49.8 dB(A) at 105 m** and **50.4 dB(A) at 110 m**. The farther point alone crosses 50. The test sums energy independently for 34 outline sources, applying the same far-side exclusion, heights of 10 and 1.5 m, spreading, fixed atmospheric absorption, soft ground and ground reflection. No explicit terrain, vegetation, barriers, local weather, ambient background or generator operation enters this calculation. It tests the implementation under its own assumptions.

[Trane RTAF, p. 17, column 280](https://www.trane.com/Resources/Partners/a41a3b61-a631-48b1-a8d8-3f25d0783c05/documents/RTAF-SLB001-GB_0620.pdf) lists 1,002 kW and 100/97 dB(A) standard/low sound power. This selection gives a 3 dB difference. It cannot validate a universal 6 dB scenario shift or the Munters spectrum. No coefficients were refitted.

The filing's pp. 4–5 report ambient samples at one-second intervals summarized as hourly L90 over approximately one day. These background statistics cannot validate facility-only sound, an equivalent continuous level, a maximum or tonality. No matched operating state, receptor, calibration and weather record was established. All 14 national check rows have null numeric field observations. The five paired cooling models yield mean screen minus model +1.02 dB, sample SD 7.72 dB and mean absolute difference 5.98 dB. The nominal ±18 dB single-campus interval uses those same five sites. Field coverage remains unknown. No ordinance or legal conclusion follows.

**Separate source issue for review.** Table 6 places 79 dB linear transformer power in the 125 Hz band, yielding 62.9 dB(A) with the project's −16.1 dB weighting. The generic site and proposal template instead normalizes a broadband hum to 79 dB(A). This discrepancy concerns source power. It cannot be subtracted from a campus result. Check equipment applicability and rerun affected models before revising that template. The national calculation uses only the chiller shape directly.

## Lineage and replay

The original national screen entered in PR #2, the proposal handoff in #16 and evidence reconciliation in #24. The November 30 audit flagged model fit and unmatched observations. The extraction pins source `6f4b9d239a13a7c862d52456f156c84363755ca1`. All 74 manifest entries match extraction commit `16174470bd2910a2d229f9afd2cbf078074fa53e`. The subsequent proposal CSV patch `baf65e38c00eee9264db5b0ef73f645c659fbc65` accounts for both pre-existing differences at component baseline `bd937f81eca2df936f7ece6b3ec566eab685de21`.

| Input | SHA-256 |
|---|---|
| extraction.json | f66f103f18bb609df23ec8a8f554821d383becbe421d8f7a3710e962d5caf1d3 |
| tools/screen_national.py | 7ef5ffdbd446a22be949b1476f0f45edc5b06d76ef4f6b14122751ae25b1e4b7 |
| data/noise-national.json | 6f86c1f3f6f92c15f6ae8aa07b2071150f091c1472d349c6736c6aea48395ff8 |
| data/noise-national.js | b37ae5b7ac34e153607f5db3ce51b128a33b49548d6f92c7d7ba8bac68145cdb |
| Baseline viz/national.html | 7a0cffdd7d2e142292f0def08afef6a0e1dae61764d6366fd2261b954322c40a |
| Baseline viz/screener.html | b4666b37497f3d7affc3969670b04c48b448ad43c2e2fa22531557961171de85 |
| Filed discharge bands, ASCII `97,104,99,100,101,97,93,88` | d9fd7cd790006d44ff718a147e8679e6180b85af708c5d85a24e2019c521d80b |
| Trane selection, ASCII `280,1002,100,97` | 4f5e2e9aaf03d35fde4e649fa69e5d1fec5e408a4267d8becc6ceb0839e3996b |

The last two hashes cover numeric transcriptions without a trailing newline. PDF byte hashes were unavailable. The offline replay executes the national page script with a stub DOM and compares its CSV against the JSON snapshot. It neither fetches map tiles nor regenerates the snapshot.

For the compatibility check, the original page at `bd937f81` and revised page ran against the same unmodified data in memory. Each sort covered 955 campuses × 3 equipment settings × 3 receiver rules × 2 tonal settings at 55 dB(A). All ten original columns matched in order for the default sort and as complete rows with duplicate counts for the revised distance sort. In tagged mode, 451 distances differ from the legacy building distance and 131 other rows have probable homes but no eligible tagged home. All 582 retain the legacy value. Two combined-rule edge distances tie the rounded building distance. The recorded receiver kind resolves those ties.

```sh
python3 -B -S -m unittest discover -s tests -p test_national_receivers.py
python3 -B -S -m unittest discover -s tests
```
