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

| Site | Counted on imagery | Least certain input |
|---|---|---|
| Digihost, North Tonawanda NY | 14 container blocks, 26 ft wall | Sound power of a mining container |
| US Bitcoin, Niagara Falls NY | 26 containers | Sound power of a mining container |
| Aligned, West Jordan UT | 170 cooling units, 82 generators | Cooling unit model and load |
| Markley, Lowell MA | 14 cooling towers, 12 chiller groups | Generator positions, background sound |
| Compass, Leesburg VA | 40 generators; cooling grouped per bay | Fan count; the reported tone is not modeled |

No source level was set from a complaint or a reading. No published sound power was found for a mining container, so 107 dB(A) is an estimate that could be 5 dB off either way.

Two sites were left out. In Murphy, NC, neither published location shows a mine on aerial imagery. In Parker, CO, the imagery predates the building.

These five are outside the fixed 20-model set behind the published studies, so those study counts do not change.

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
