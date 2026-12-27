# Can public reports validate a modeled receiver?

[Inspect the Great Oak example](../viz/noise.html?twin=great-oak-aws-manassas#report-study). The chart documents community monitoring. The saved model estimates facility sound pressure under selected operating assumptions. The available evidence cannot support a measured model error or a retrofit effect.

## What the previous comparison actually did

At base `c78970317bec1869125804ef05dbe36848d9eae3`, [tools/noise.py](../tools/noise.py) copied the same `places` array from `data/noise_limits.json` into every payload. It came into this repository in `bd937f8`. This index is separate from `data/noise-cases.json` and the site-specific `data/measured_evidence.js` mirror. Multiple copies provide no independent observations.

The old viewer placed a marker relative to the selected model’s fence on the side loudest at the nominal 150 m lookup (actually 160 m), offset it laterally by row order, and compared the maximum of four side profiles at the nearest 20 m sample with the user’s benchmark. The plotted direction could even differ from the direction determining that maximum. The marker had no surveyed position. Neither the marker nor the resulting status established anything about the community in that row.

We checked each record for a distance, a numeric level, an explicit link to the selected model and an exact sample within the profile. A site link alone cannot match the receiver or measurement protocol.

| Check | Result |
|---|---:|
| Records / distinct source URLs | 20 / 18 |
| Records with distance / also with a numeric level | 11 / 6 |
| Records with distance and a model link / also with a numeric level | 5 / 4 |
| Exact matches to the 0–2,000 m grid in 20 m steps | 0 |
| Distances beyond the last sample | 2 |

Replaying all 4,904 saved results gives 53,944 possible report-to-profile rows. Only 462 had an explicit link to the selected model. Missing links do not prove a different site. The 2,414 m and 4,828 m records both used 2,000 m, or 9,808 possible endpoint substitutions. These counts describe repeated software lookups, not actual page views or independent readings. Interpolation cannot resolve mismatched sites or geometry.

The viewer retains the source links by county and related model links, omits personal labels, and no longer projects reports or assigns numerical verdicts to them. Links using only the retired places layer open the ordinary model layers. The source list includes secondary reporting and analogues. We did not independently verify each linked claim. The former generic 10–15 dB campus uplift lacked a defined source mix, geometry and operating case, so the viewer omits it.

## Great Oak figure audit

The primary record here is the **community presentation** hosted by Prince William County, *Great Oak Status – DCOAG, Proposed Ordinance Levels*, 19 March 2025. County hosting does not establish agency authorship, agreement with the presentation or a certified survey.

* [Slide 2](https://www.pwcva.gov/assets/2025-03/DCOAG%20Great%20Oak%20Status%20Proposed%20Ordinance%20Levels%20PowerPoint%2020250319.pdf#page=2) raises traffic masking during separate early-morning county tests. It supplies no background subtraction for the plotted community series.
* [Slide 8](https://www.pwcva.gov/assets/2025-03/DCOAG%20Great%20Oak%20Status%20Proposed%20Ordinance%20Levels%20PowerPoint%2020250319.pdf#page=8) spans January 2023 to March 2025. It marks fan work on 18 August 2023 and louver baffles on 8 October 2024. These are chart annotations. They do not isolate the contribution of either intervention.
* [Slide 9](https://www.pwcva.gov/assets/2025-03/DCOAG%20Great%20Oak%20Status%20Proposed%20Ordinance%20Levels%20PowerPoint%2020250319.pdf#page=9) spans 18 October 2024 to 14 March 2025, after both markers. The solid day and night curves are labeled 25-point averages. They appear roughly in the low 40s to around 50 dBA and the low 60s dBC. These are visual descriptions, not extracted extrema. Dashed lines are proposed references. The chart does not define a 25-minute LAeq, identify a tone or establish a facility-only level.

The previous viewer combined several claims, including a 58–65 dBA range at roughly 180 m and approximately 50 dBA after fan work. The cited presentation does not verify that matched pair. This is a gap in support, not a finding that residents' accounts were false. A useful field comparison would need matched microphone coordinates and height, equipment load and operating logs, synchronized time windows and weighting, averaging method, calibration, weather and a documented way to distinguish background. No residual, correction factor or compliance conclusion is justified here.

**Access receipt.** Checked the [publisher’s privacy and legal notice](https://www.pwcva.gov/privacy-policy) before the document. The robots request returned 403. No redistribution permission was established. On 2026-12-27 at 12:34:58 UTC the public PDF returned 4,270,199 bytes under a 4,300,000-byte cap. SHA-256 `f22ee298c8ccad8c735b9860ceaa589e8593c38c1606bc1dc1bd541ede9f2da8`. Searched all 15 pages of text and inspected slides 8 and 9 visually in memory. No source PDF, chart reproduction, private receiver or series was added.

## Dowagiac · What the complaint alleges

**Primary source.** The [filed complaint, paragraph 25, pp. 4–5](https://storage.courtlistener.com/recap/gov.uscourts.miwd.120988/gov.uscourts.miwd.120988.1.0.pdf#page=5) alleges that without adequate mitigation, sound from backup generators and cooling equipment can exceed 48–60 dBA in the community. The figure appears on page 5. Footnote 5 cites a general publication on data centers. Its underlying analysis was not independently verified here.

**Evidence limit.** Paragraph 25 supplies no measured sound level at a home, receiver location, averaging interval, background level or operating state for the figure. It provides no basis for calibrating the model, estimating actual exposure or determining compliance. The [viewer’s evidence card](../viz/noise.html?twin=dowagiac-mi#evcard) supersedes the interpretation in the unchanged `data/measured_evidence.js` entry, which cites [Michigan Advance, May 27, 2026](https://michiganadvance.com/2026/05/27/federal-class-action-lawsuit-filed-over-dowagiac-data-center-noise/). The county index is separate.

**Filing receipt.** U.S. District Court, Western District of Michigan, case 1:26-cv-01694, ECF No. 1, filed May 26, 2026. Retrieved the public CourtListener RECAP copy in memory on 2026-12-27 at 14:02:29 UTC. The PDF contained 274,618 bytes under a 2,000,000-byte cap. SHA-256 `1874790524ac33d2de5d148bd7d0d37000b6f51cabc6bd39c419941f2d9c506a`. Searched the text of all 20 pages for sound units and measurement terms and checked paragraph 25 and footnote 5. No PDF or personal details are included here.

**Model inputs.** The [Dowagiac viewer](../viz/noise.html?twin=dowagiac-mi#sitecard) uses the Granbury model as an analogy. Scaling 300 fan banks by the approximate load ratio of 30 to 250 MW gives 36 assumed banks. The 92 dBA standard and 84 dBA quiet values are estimated sound powers per fan bank. The saved source key is `chiller`. Its inherited cooling equipment references do not document these fan banks.

**Model output.** The original grid-powered layout with default propagation (`grid|base`) gives 33.0–50.0 dBA of modeled facility sound pressure across 19 home proxies. The configuration lists 16 proxies placed using imagery. That count describes a subset, and the saved results do not identify a microphone at any proxy. The viewer keeps this summary fixed when a user changes the selected scenario.

## Sound power at the source

In the Great Oak model, the configuration assumes 91 dBA sound power per roof fan and 85 dBA in a hypothetical quiet scenario. The cited analogue is a separate project. The original fan rating was not independently verified here. Grouping 424 assumed equal independent fans into 106 model sources adds 10 log₁₀(424 / 106) = 6.0206 dB per group. The saved grid case reports 97.0 and 91.0 dBA grouped sound power. The repeated 91 has two different meanings. Neither is measured sound pressure at a home. The model key `chiller` also represents roof fans in some payloads.

The audit found 14 grouped inputs in nine models. All 14 grouping gains agree to a tenth with the unit and group counts in their own metadata. One disagrees with the saved geometry. In Abilene the chiller note says 107 groups for 640 units, while the base grid geometry and worked example show 109 cooling points. The listed unit powers also conflict with the saved standard powers minus the stated grouping gains.

| Abilene source | Listed unit power | Group power | Stated gain | Implied unit power |
|---|---:|---:|---:|---:|
| Chillers | 97 dBA | 106.8 dBA | 7.8 dB | 99 dBA |
| Diesel | 115.8 dBA | 113.9 dBA | 2.9 dB | 111 dBA |

The subtractions only test internal consistency. The viewer flags both conflicts and preserves the original levels. Reconcile the count, layout and equipment selections with primary design records before considering an input revision.

## Local replay

Run `node tests/source_provenance.js` for the original page entry point with stubbed browser I/O, profile audit, grouped power arithmetic and stored data digest. Run `python3 -B -S -m unittest discover -s tests` for the full suite. The raw inputs remain unchanged.

| Input | SHA-256 |
|---|---|
| `data/noise_limits.json` | `ebd5916c934a52ed2aca1d1309c18a01a08f8f4552c744b6257a0f7abc495ea4` |
| `data/measured_evidence.js` | `20a0b1e6df1d6268fb77ef6fdd1be814ecb025b5c3ed4e0037ecaf4d75e0e7b9` |
| `twins/dowagiac-mi/noise.json` | `04ddd6dce9dbd880646902f060457266a04424aabdd07ec2e2f7e0931f43972e` |
| `data/noise-dowagiac-mi.js` | `4b8332f96c74b2b464dd8e3e4514872c7c643afa3ae35d59175ec454cc2caa88` |
| `twins/great-oak-aws-manassas/noise.json` | `1e785202bc70b4dc5e5c453eba78aeb81dd82429a908c6d6b2be66e4ff506c53` |
| `data/noise-great-oak-aws-manassas.js` | `aaa48a17fa60e9007124c134705fdc7e310c199181ff3e80bc18d22f9a3c1cbe` |
| `twins/stargate-abilene-tx/noise.json` | `1cdc20fbc8f08e088e2a4a4debbc54edb1a4e6db5c12d28c30b8db5eb0cc5650` |
| `data/noise-stargate-abilene-tx.js` | `ae6c71c4168c33c73d14b03083a90c301548a07198d6895ce48aeef3d5c004fb` |
