# Noise complaints by state

[The complaints page](../viz/complaints.html) lists published noise complaints about data centers and crypto mines, and the mapped data centers closest to homes. The searches were run on December 30, 2026 and cover all 50 states and the District of Columbia.

## What is recorded

- **Actual:** someone reports hearing noise from an identified site that is running or being built.
- **Anticipatory:** people object to noise they expect.
- **General:** no single site is named.

[The dataset](../research/datasets/noise-complaints.json) holds each record's evidence, sources and location, plus a search log for every state. A source marked `verified` has a short quote that was read on the page. `snippet-only` means the page could not be opened, so its claim comes from search results.

A site's status is its status when last reported, not today.

## How sites are modeled

| Result | Meaning |
|---|---|
| Full model | The site has a detailed model in this repository |
| Screened | The site's own coordinates fall on a campus in the national screen, so it shows that screen's low, typical and high level |
| No home | On a screened campus, but the map data shows no home within 1.5 km |
| No footprint | Located, but no building outline is available |
| Not located | Only the town is known. Town centers are never matched to a campus |

The screen covers cooling and transformers at full load. It leaves out generators, turbines and construction, and it was fitted to data centers rather than crypto mines. Each site states whether that fits the complaint.

Complaints do not adjust any model. A modeled level does not confirm or refute a complaint.

## Sites modeled because of a complaint

Five sites were modeled in detail on December 30, 2026. Their inputs, sources and basis for each number are in [research/sites](../research/sites), and `tools/site_model.py` turns them into a model.

| Site | Equipment used in the model | Least certain input |
|---|---|---|
| Digihost, North Tonawanda NY | 14 apparent mining blocks and a reported 26 ft wall | Container stack counts and sound power per block |
| US Bitcoin, Niagara Falls NY | 26 containers | Sound power of a mining container |
| Aligned, West Jordan UT | 170 cooling and 82 generator positions estimated from imagery | Cooling unit model, phase and load |
| Markley, Lowell MA | 14 modeled cooling towers, 12 chiller groups and 21 estimated generator positions | Generator positions and background sound |
| Compass, Leesburg VA | 40 estimated generator positions and one modeled condenser group per assumed bay | The fan inventory and the reported tone |

Mining blocks use an assumed sound power of 107 dB(A), with ±5 dB as a sensitivity assumption. The facility-only model reports screening levels at modeled receivers. Assessing a rule requires the correct receiver location, metric and measurement conditions.

The five model pages link to dated aerial references in Esri World Imagery Wayback and offer the modeled equipment as GeoJSON. The placement review used orthophotos with native pixel sizes from 7.6 to 30.5 cm. Where available, the Sentinel-2 background provides campus context at 10 m per pixel. The imagery originally used to build these models has no recorded capture date. Export the input geometry with `python3 tools/audit_site_imagery.py overlay <site.json>` and get the archived capture metadata with `python3 tools/audit_site_imagery.py metadata <site.json> --release <id>`. The [equipment imagery skill](../.claude/skills/noise-equipment-imagery/SKILL.md) describes comparison against the source frame and review of placement uncertainty.

Two sites were left out. In Murphy, NC, neither published location shows a mine on aerial imagery. In Parker, CO, the imagery predates the building.

These five are outside the fixed 20-model set behind the published studies, so those study counts do not change.

Two older models, Granbury TX and Southaven MS, were rebuilt the same day. Dated aerial photos showed their equipment in the wrong place: the Granbury units sat on the power plant next door, and the Southaven turbines were about 500 m from the permitted address. The published studies keep using the earlier results, saved in [research/study-data](../research/study-data). The Granbury model shows July 2024; images from 2025 show different units in the northern rows. At Southaven, about 22 temporary turbines seen in November 2025 are not in the model.

On January 1, 2027 the walls at every modeled site were checked against newer photos, and nine models were rerun. [Sound barriers](sound-barriers.md) explains how. Granbury gained two walls, Aurora's wall moved, the Vantage and Chandler yards were redrawn, and two assumed walls at Southaven were removed. Bent walls are now one continuous line. Before, they were short pieces that let sound through the gaps.

## Photos and parts

- **Photos.** Each real site has dated USDA aerial photos from before, during and after construction, where they exist. Pixels are 0.3 to 1 m. `site-imagery.json` records the dates, what each photo shows and how well the model matches. The newest photo is often a year or more old.
- **Parts list.** [site-components.csv](../research/datasets/site-components.csv) has one row for every equipment group, building, wall and design part at all 25 modeled sites, plus things seen or reported but not modeled. Its ids match the labels on the photos. Most types were set from records or by eye, and every row starts as open for review.
- **Limit of this evidence.** A photo from above can show where equipment stands. It cannot settle the exact type, sound level or running hours.

## Limits to ask for

`tools/noise_areas.py` compares each local rule with a limit suited to the place.

| Kind of place | Usual night sound (estimate) | Night limit | Day limit |
|---|---|---|---|
| Rural or small town | up to 35 dB(A) | 40 | 45 |
| Suburb or town | 40 to 45 | 45 | 50 |
| Dense city | 50 or more | 50 | 55 |

The usual sound comes from population density, using Table 4-17 of the [Federal Transit Administration noise manual](https://www.transit.dot.gov/sites/fta.dot.gov/files/docs/research-innovation/118131/transit-noise-and-vibration-impact-assessment-manual-fta-report-no-0123_0.pdf). It does not include highways or industry nearby, so measure first. A steady 55 dB(A) all day and night is about 61 dB as a day-night average, above the 55 that [EPA identified in 1974](https://www.nrc.gov/docs/ML1017/ML101790269.pdf) as protective outdoors at homes. A steady 45 is about 51. The limits are our judgment, not a legal or medical standard.

## Limits

- News coverage decides what is found. Quiet areas may have complaints that were never published, and agency complaint logs were not searched.
- Not every proposal with a noise objection is recorded. The state notes name leads that were left out or could not be opened.
- Homes come from OpenStreetMap and include probable homes, which may be garages or sheds.
- Campuses with complaints are a small, self-selected group. Their modeled levels do not show that the screen predicts complaints.

## Where it shows

| Page | For |
|---|---|
| `viz/noise.html` | Someone worried about one site: noise map, fixes, local reports and limits |
| `viz/noise-overview.html` | General concern: findings, modeling, ordinances and setbacks |
| `viz/noise-policy.html` | Changing the rules: ten actions, each with complaints, model results and an existing rule |
| `viz/complaints.html` | Every report, by state |

The first three pages read `data/site_pages.js`, built by `tools/noise_pages.py`. Policy wording is authored in [noise-policy.json](../research/datasets/noise-policy.json); its numbers are filled in from the data. The actions and their order are our judgment, not legal advice.

## Updating

The steps are in [the noise-complaints skill](../.claude/skills/noise-complaints/SKILL.md).
