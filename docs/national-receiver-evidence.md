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

[Trane RTAF, p. 17, column 280](https://www.trane.com/Resources/Partners/a41a3b61-a631-48b1-a8d8-3f25d0783c05/documents/RTAF-SLB001-GB_0620.pdf) lists 1,002 kW and 100/97 dB(A) standard/low sound power. For the same XE 280 selection, [p. 16](https://www.trane.com/Resources/Partners/a41a3b61-a631-48b1-a8d8-3f25d0783c05/documents/RTAF-SLB001-GB_0620.pdf#page=16) lists 94 dB(A) for extra-low EC. Standard to low is 3 dB. Standard to extra-low EC is 6 dB. The generic 99 and 93 dB(A) inputs use the [range averages on p. 7](https://www.trane.com/Resources/Partners/a41a3b61-a631-48b1-a8d8-3f25d0783c05/documents/RTAF-SLB001-GB_0620.pdf#page=7). The reduction depends on equipment selection. These totals do not verify a transferred Munters spectrum or a national equipment shift. No coefficients were refitted.

The filing's pp. 4–5 report ambient samples at one-second intervals summarized as hourly L90 over approximately one day. These background statistics cannot validate facility-only sound, an equivalent continuous level, a maximum or tonality. No matched operating state, receptor, calibration and weather record was established. All 14 national check rows have null numeric field observations. The five paired cooling models yield mean screen minus model +1.02 dB, sample SD 7.72 dB and mean absolute difference 5.98 dB. The nominal ±18 dB single-campus interval uses those same five sites. Field coverage remains unknown. No ordinance or legal conclusion follows.

### Evidence in the national tables

The [model checks](../viz/national.html#s-checks) use stored model values. The ranges in the screen column come from quiet and loud equipment assumptions. The [case list](../viz/national.html#s-cases) summarizes reported actions. Neither table pairs a model result with a field reading.

The legacy `measured` field contains free text. PR #12 corrected two sites in the viewer. The national JSON and JavaScript records now carry the same qualifications, plus a source locator and link for direct consumers.

- **Dowagiac** (`dowagiac-mi`). [Complaint ¶25, pp. 4–5](https://storage.courtlistener.com/recap/gov.uscourts.miwd.120988/gov.uscourts.miwd.120988.1.0.pdf#page=5) makes a conditional allegation about community noise without adequate mitigation. The historical entries misclassified it as a reading outside homes. The paragraph gives no measured home level or receiver location.
- **Great Oak** (`great-oak-aws-manassas`). The [county-hosted community presentation, slide 9](https://www.pwcva.gov/assets/2025-03/DCOAG%20Great%20Oak%20Status%20Proposed%20Ordinance%20Levels%20PowerPoint%2020250319.pdf#page=9) shows 25-point averages. The historical entries attributed levels to a receiver about 180 m away. The chart cannot verify that location or isolate a change from fan work at a matched receiver. See the [source audit and PDF hashes](report-evidence.md).

The two case summaries also omit a personal name and a claim about violation levels. Their action tags, original reporting links and filter membership are unchanged. The presentation guard uses site IDs so similar wording in unrelated records remains intact.

**Evidence projection.** The original national records are preserved at PR #12 commit `da7e79210f9cf6c15f91ac360fab379f7ab1de18` and pinned by `extraction.json`. Only text for the two IDs above changed. Select by `twin`, regardless of row order.

- The authored case list is `data/noise-cases.json` in this checkout. Its `measured` and `action` fields changed for both records. The existing `url` identifies the reporting on the action. The primary acoustic source is linked in the evidence text. The action reports have not been independently reverified.
- In `tools/screen_national.py`, `site_checks` reads the pair `MEASURED[twin]` as descriptive text and optional numeric level. Only the first element changed for each site. All 14 `checks[].measured_dba` values remain null. The fit uses only `screen_dba` and `full_model_dba`.
- The separate site archive `research/datasets/measured-noise-readings.json` and its mirror `data/measured_evidence.js` still contain historical interpretations. Neither feeds the national projection. Use the [source audit](report-evidence.md) for those records.

**Replay without a solver run.** Read `data/noise-national.json` from the pinned commit. For each check, assign only `row["measured"] = MEASURED.get(row["twin"], (None, None))[0]` from the corrected generator. Serialize with Python `json.dumps` defaults and `indent=0`. Use `indent=1` for the corrected 20-case array. Neither JSON file has a final newline. Produce each mirror with `"window." + name.upper() + " = " + json.dumps(data) + ";\n"` for `cases` and `national`. No fetch, geometry, fit or acoustic calculation enters this replay.

The projection test verifies both encodings and compares against PR #12 hashes computed with just the six corrected strings replaced by null in memory. This also checks the original numeric spellings and every unrelated record. The viewer test compares both rendered columns and links to the raw records after each case filter change.

## Transformer source evidence

The [July equipment summary, Table 1 and footnote, p. 2](https://coalcity-il.gov/wp-content/uploads/2026/07/44b.2026-0720-ADC-Coal-City-IL_Sound-Modeling-Conditions.pdf#page=2) reports a 75 dB specification and field levels up to about 79 dB. Its overall column is headed dBA but the footnote leaves weighting, measurement distance and octave data unresolved. The [July study, Table 6, p. 8](https://coalcity-il.gov/wp-content/uploads/2026/07/44a.2026-0720-ADC-Coal-City-IL_Environmental-Noise-Study.pdf#page=8) and [October revision, Table 7, p. 9](https://coalcity-il.gov/wp-content/uploads/2026/10/44a.261016-Project-Heartland-Environmental-Noise-Study_261410.0103_forAHJ-R2.pdf#page=9) assign 79 dB linear sound power entirely to the 125 Hz octave. That assumption gives 79 − 16.1 = 62.9 dB(A), printed as 63. October also describes the original ratings as dBA. The underlying measurement basis remains uncertain.

The generic site and proposal scenarios normalize an assumed broadband hum to 79 or 75 dB(A) sound power. Neither the reported field value nor the specification verifies these scenario inputs. Applying the octave correction to an already weighted value would double count weighting. The difference between source assumptions cannot be subtracted from a campus result. The national screen directly uses only the chiller shape.

Martin Santa Clara has its own assumed 95 dB(A) transformer in both scenarios. Its equipment description comes from the [final EIR, §3.3.1](https://efiling.energy.ca.gov/GetDocument.aspx?DocumentContentId=92396&tn=256587). That citation does not supply the 95 dB(A) input. The separate source comparison applies hypothetical changes relative to generic defaults, including for renamed Martin equipment. It leaves the stored scenarios unchanged.

### Site comparison and receptor coverage

The site panel selects the included point with the smallest unrounded distance to the modeled fence rectangle. Points on or inside it have distance zero. The earlier array index wins ties. This is separate from the national sampling rules. The site solver stores totals for every included point and source contributions for only the first three. At Dowagiac and Great Oak the nearest point has only a total, so its source comparison is unavailable. At Southaven the second point is nearest. In the default turbine scenario the selected modeled level changes from 54.0 to 69.8 dB(A). No stored level changes.

The [Minooka study, September 3, 2025, pp. 3–4](https://www.minooka.com/media/nmcpzgnm/pages-from-sound-study-planning-zoning-sept-9-2025.pdf#page=3) models a York chiller at 95 dB(A) sound power at full load under nighttime conditions. It assigns an 85 dB(A) package to half the chillers. The comparison applies 85 − 99 = −14 dB to the entire eligible chiller contribution in the selected scenario. This differs from the study's roughly 10 dB package reduction. Martin starts with a [filed 104 dB(A) selection](https://efiling.energy.ca.gov/GetDocument.aspx?DocumentContentId=81714&tn=247326#page=55). Chandler with quiet equipment selected already uses 93 dB(A). The extra shift in both cases is hypothetical and cannot establish an available equipment grade.

Chandler's site record reports 24 chillers. The count remains independently unverified. The Trane reference supports only a generic level assumption. [Chandler Ordinance 5033, pp. 2–3, paragraphs (4)–(5)](https://www.chandleraz.gov/sites/default/files/departments/development-services/PLH22-0053-Ordinance-No-5033-Data-Center.pdf#page=2) describes a measured baseline and a noise-sensitive property line. The model lacks this baseline. The default 50 dB(A) is a screening benchmark only. Site footprint sources can include [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and [Microsoft Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints#license). Mixed records do not establish individual footprint provenance or occupancy.

### Primary PDF checksums

SHA-256 of the public PDF bytes, checked in memory.

| Document | SHA-256 |
|---|---|
| Coal City equipment summary | c35ceddb3096047a4fdcab0d65c0db8bf70491b581c780e23c0e5a1384239ae2 |
| Coal City July study | 2ef308f3384f5f00f8d02e5ec051a0746f95414b8c0f33517498672eeb00ede6 |
| Coal City October revision | 49a6acd4864515fc2df6e98de46a58fcb432b24682d1d116c44ff16baef49046 |
| Trane RTAF-SLB001-GB, June 2020 | 562302c0f1ce735e35e22dcd7b518e1c119cfe306fe36a0a150d9f2cd2578aab |
| Chandler Ordinance 5033 | cc95ebb6c1993ac578a5b9a08f636eec705ae0c9c1d7d0eb9bf710ff7fceeabb |

Minooka was checked from the municipal PDF text on pp. 3–4. No complete file hash was collected for that study.

## Lineage and replay

The original national screen entered in PR #2, the proposal handoff in #16 and evidence reconciliation in #24. The November 30 audit flagged model fit and unmatched observations. The extraction pins source `6f4b9d239a13a7c862d52456f156c84363755ca1`. All 74 manifest entries match extraction commit `16174470bd2910a2d229f9afd2cbf078074fa53e`. The subsequent proposal CSV patch `baf65e38c00eee9264db5b0ef73f645c659fbc65` accounts for both pre-existing differences at component baseline `bd937f81eca2df936f7ece6b3ec566eab685de21`.

| Historical input | SHA-256 |
|---|---|
| extraction.json | f66f103f18bb609df23ec8a8f554821d383becbe421d8f7a3710e962d5caf1d3 |
| tools/screen_national.py | 7ef5ffdbd446a22be949b1476f0f45edc5b06d76ef4f6b14122751ae25b1e4b7 |
| data/noise-cases.json | 6f0b52de20e155acb922849536587525c2c4a44e471c4a20c2cbc2206ada6574 |
| data/noise-cases.js | 4d58ed07f53dabed2ed85abd18a1a7370cda0bebd1098580d20a16f3db38b6e5 |
| data/noise-national.json | 6f86c1f3f6f92c15f6ae8aa07b2071150f091c1472d349c6736c6aea48395ff8 |
| data/noise-national.js | b37ae5b7ac34e153607f5db3ce51b128a33b49548d6f92c7d7ba8bac68145cdb |
| Baseline viz/national.html | 7a0cffdd7d2e142292f0def08afef6a0e1dae61764d6366fd2261b954322c40a |
| Baseline viz/screener.html | b4666b37497f3d7affc3969670b04c48b448ad43c2e2fa22531557961171de85 |
| Filed discharge bands, ASCII `97,104,99,100,101,97,93,88` | d9fd7cd790006d44ff718a147e8679e6180b85af708c5d85a24e2019c521d80b |
| Trane selection, ASCII `280,1002,100,97` | 4f5e2e9aaf03d35fde4e649fa69e5d1fec5e408a4267d8becc6ceb0839e3996b |

The last two hashes cover numeric transcriptions without a trailing newline. The offline replay executes the national page script with a stub DOM and compares its CSV against the JSON snapshot. It neither fetches map tiles nor regenerates the snapshot.

For the compatibility check, the original page at `bd937f81` and revised page ran against the same unmodified data in memory. Each sort covered 955 campuses × 3 equipment settings × 3 receiver rules × 2 tonal settings at 55 dB(A). All ten original columns matched in order for the default sort and as complete rows with duplicate counts for the revised distance sort. In tagged mode, 451 distances differ from the legacy building distance and 131 other rows have probable homes but no eligible tagged home. All 582 retain the legacy value. Two combined-rule edge distances tie the rounded building distance. The recorded receiver kind resolves those ties.

```sh
python3 -B -S -m unittest discover -s tests -k national
python3 -B -S -m unittest discover -s tests
```

The 2023 Great Oak action is limited to the reported replacement of 424 roof exhaust fans. A later countywide complaint count is not attributed to this site or date.
