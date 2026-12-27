# Community lookup and scenario comparison

Start at [Find your community](../viz/noise.html) or the [national viewer](../viz/national.html). The search runs locally in the browser. It uses the same saved cases and campus records on both pages. It neither requests a resident's location nor looks up a home address. The bare study page skips the large example payload. Selecting a study loads its full model.

## What a match means

* A **site model** opens a saved operating case, its source or assumptions and the alternatives. The library includes 14 local models and six reference designs. The designs are examples.
* A **report** links to the account. Only a matching case and model ID joins a report to a model. A shared town name or operator alone cannot establish that link. See the [report evidence audit](report-evidence.md) for source limitations.
* A **screen** opens a public campus record by its first OpenStreetMap object key. The summary uses the fixed fitted and quiet full-cooling estimates for the tagged and probable home sample, before any rating adjustment. The adjustable map and CSV have their own settings. Testing a new layout passes the mapped campus context and building area where available to a separate hypothetical proposal. It does not carry over a receiver or verify the installation.

Some regional search terms come from the county fields in `data/noise_limits.json` and the site ordinance notes. The additional campus labels in [results-layout.js](../viz/results-layout.js) use [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) data under the [ODbL](https://opendatacommons.org/licenses/odbl/1-0/), [US Atlas 3.0.1](https://github.com/topojson/us-atlas) generalized county boundaries and the [2025 US Census Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) national counties and places files.

One generalized county polygon contained the mapped campus center for 954 of 955 campuses. One had no unique match and retains name and operator search. The gazetteer supplies county names where codes match. Older boundary names may remain. For 950 campuses, the search also includes up to three same-state places whose Census internal points are within approximately 20 km. A separate great-circle calculation gave the same ordered place lists. Nearby places can lie in other counties. These are lookup aids, with gaps around borders, coasts and unlisted neighborhoods. They cannot determine jurisdiction or exposure.

## Comparing options

Hold operating case and default propagation method fixed. Compare the same stored home proxies across variants. With no home sample, use the four dedicated 150 m fence receivers, independent of the 20 m profile grid. Incomplete sets are ineligible. The difference is the new highest A-weighted level minus the original highest, in stored tenths of a decibel. Count individual increases separately because the highest point can move. At [Dowagiac](../viz/noise.html?twin=dowagiac-mi&mode=grid&variant=far), moving equipment lowers the modeled maximum from 50.0 to 49.1 dBA while eight of 19 samples increase.

Each group shows its lowest maximum. Ties favor fewer increases, fewer measures, then saved order. Packages can include a new layout. Alternate ground methods have baseline results only. No background, rating penalty, costs or feasibility checks enter the ranking. Small differences may be within model uncertainty. Ask for equipment ratings, required land and cooling capacity, and a study at relevant locations before selecting a design. A zero setback means no sampled point exceeded the chosen benchmark. It cannot establish a safe distance or compliance.

## Replay

* Run `python3 -B -S tools/community_lookup.py` to verify the embedded index. This reads the three bounded public sources in memory, checks their SHA-256 pins and writes nothing. Use `--print` to inspect the exact declaration.
* Run `python3 -B -S -m unittest discover -s tests` for offline checks including the independent comparison of all 4,770 default-method results and separation of the 134 alternate baselines.
* In Chrome at 320 × 640, 390 × 844 and 1366 × 800, check both landing pages for visible search and zero page overflow. Search Cass County and use Arrow Down then Enter to open Dowagiac. Select Move equipment, copy the link and reopen it. Open the editor and map from their links. At a 75 dBA benchmark in the original grid case check the zero wording in the brief. Check Great Oak's chart link and quiet option. From the national page search Ashburn, open a campus and use the map's Show in table button. Verify focus on its highlighted row, then check Printers Row for a report link.
