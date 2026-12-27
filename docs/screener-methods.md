# How much does the propagation setting change the modeled benefit of a wall?

[Open the 50 MW example at the east point](../viz/screener.html?u=m&mw=50&area=16650&bldgs=2&bh=13&fm=35&cool=chiller&mode=grid&lay=standard&method=hard&mit=wall&wh=6&home_m=150#wall-study). Try West for a negative result. The side buttons change only the comparison point. The selected method still drives the map, receiver checks and mitigation rows.

## Question and controls

The review supplied the east wall-on counterexample. Before expanding to other cooling systems and sides, the question was whether the **wall reduction** would vary by at least 1 dB across the three methods at a fixed point. This cutoff tests numerical sensitivity. It has no interpretation as audibility, prediction accuracy or a regulatory tolerance.

Use the standard synthetic layout with grid power, 50 MW IT, 16,650 m² total building area, two 13 m halls, 35 m fence margin and automatically sized equipment. At 1.5 m height, sample 150 m outward from each fence midpoint. For each cooling choice, build the same proposal twice and toggle only the 6 m yard wall. Hold sources, fence, operating state and all other mitigation flags fixed. Use all running sources without ambient, tonal penalties or exemptions. Grid operation leaves standby generation off.

For each method subtract wall-on from wall-off A-weighted **receiver sound pressure levels**. Equipment sound power enters upstream. The spread is the largest reduction minus the smallest at the same point. Subtracting results from two different methods would confound a wall change with a propagation change.

| East, air-cooled chillers | Without (dBA) | With (dBA) | Reduction (dB) |
|---|---:|---:|---:|
| Simplified ground | 56.6 | 49.4 | 7.2 |
| General, G = 0 | 62.0 | 46.3 | 15.7 |
| General, G = 0.5 and +2 dB | 61.2 | 48.3 | 12.9 |

Hard ground starts 5.4 dB above the default and ends 3.1 dB below it. The difference between their reductions is **8.5 dB**. That reversal rules out treating hard ground as a universal upper estimate in this screener.

| Spread of reductions (dB) | West | East | North | South |
|---|---:|---:|---:|---:|
| Chillers | 0.0 | 8.5 | 7.3 | 7.3 |
| Dry coolers | 0.0 | 8.4 | 7.2 | 7.2 |
| Cooling towers | 0.0 | 7.8 | 6.1 | 6.1 |
| Hybrid | 0.0 | 8.5 | 7.7 | 7.7 |

Twelve of 16 combinations clear 1 dB. Every west reduction is zero at the returned precision. Each level rounds to 0.1 dB, so allow up to 0.1 dB for one difference and 0.2 dB for a spread. No classification changes under that allowance. These 16 cases share geometry and include symmetric directions. They provide no frequency estimate for real projects. This is a conditional model experiment with no field calibration, measured wall performance or compliance determination.

## Why the distinction matters

In [the screener implementation](../viz/iso9613.js), `pathTerms` uses simplified attenuation plus a separate reflection term for `iso`. The general settings use band-specific ground terms without that separate reflection term. On screened paths the larger of ground and screen losses enters each band. Adding a wall can change which loss controls. The comparison between default and hard therefore changes more than a ground factor. The uniform +2 dB in `lbnl` cancels within its wall pair.

* [Clonshaugh data centre filing, AWN DK/20/11913NR01, Appendix C, Ground Effect](https://epawebapp.epa.ie/licences/lic_eDMS/090151b2808ec433.pdf#page=176) uses G = 0.5 off site and 1.6 m or 4 m receivers. This is a project-specific modeling assumption. The screener uses a single factor across each general-method path and one receiver height.
* [Berkeley Lab wind modeling webinar, slide 21](https://eta-publications.lbl.gov/sites/default/files/lbnl_webinar_sound_modeling_-_20180302_final_with_sup_slides.pdf#page=21) identifies a wind turbine maximum one-hour metric with G = 0.5 and +2 dB. [Haac et al. (2022), p. 12, footnote 13](https://eta-publications.lbl.gov/sites/default/files/in_the_shadow_of_wind_energy_journal_article_open_acess.pdf#page=12) describe a 4 m receiver and a 2 dB uncertainty allowance. These sources do not establish a data center uncertainty interval. The static proposal calculation contains no hourly series or maximum-hour selection.
* [Environment Agency modeling guidance, Site acoustic barriers and Terrain data](https://www.gov.uk/guidance/noise-impact-assessments-involving-calculations-or-modelling) identifies barrier construction, heights and elevations to document. For a design review, verify those inputs, the source spectra and operating state, and receiver positions before comparing with field measurements.

Source text checked on 2026-12-27. External documents are linked by section or page. No external PDF bytes were archived or hashed.

## Reading the controls

The live wall comparison retains the other selected mitigations. It screens the cooling yard and any operating generator group unless the generator courtyard already encloses that group. The mitigation table instead replaces the selected set, preserving wall and berm heights. Each row uses the same selected method. The five-option combination excludes the courtyard. Cooling power overrides supersede both equipment grades for that source. Hybrid overrides apply to the chiller component.

The headline samples at 25 m intervals and the table at 50 m. Both report the first sampled distance from which all remaining points on all four axes meet the target through 1,500 m. For A weighting the assumed tonal adjustment lowers the raw target. The C target is independent. A distance may change after applying a row because of the finer sample grid. Neither summary establishes conditions between points, beyond the horizon or at an individual receiver.

The map and profiles include every running source. The receiver screen uses the selected rule, which can exclude diesel or apply only the day sound test. Residential rules share the same point proxies. Mapped or custom points cannot establish a legal property line or facade. The equipment separation check uses a different reference from the fence profiles.

Existing method keys remain `iso`, `hard` and `lbnl`. Unknown methods fall back to `iso`. The optional `wall_side` defaults to `E`. Use an explicit metric `area` for reproducibility since automatic area sizing can round differently by unit. The viewer keeps the original metric area and setback across unit changes until you edit the field. A new entry replaces the original even when you retype the same displayed digits. The metric control shows the full setback value. The template setback remains exact when the controls display feet. A manual entry of 499 ft is slightly greater than the template’s 152 m. An explicit shared `sb` overrides the template, and `sb=` clears the setback.

An empty, nonnumeric or nonpositive area uses 180,000 ft² (180,000 ÷ 10.7639 m²) in either unit. Sharing saves that full metric value. An empty, nonnumeric or nonpositive setback clears the separation check. The minimum 5,000 ft² entry converts to about 464.52 m². Links retain the entered area while the solver still uses its existing 500 m² floor. These tests use synthetic points without map lookups or private receivers.

## Replay

From the repository root run `python3 -B -S -m unittest discover -s tests -p 'test_screener_methods.py'`. The page helper and separate Python implementation compute 96 levels each. Other tests compare the worker and synchronous fallback, all seven mitigation rows, URL hydration, checked source subsets and map labels. Agreement verifies software behavior only.

Run `node tests/screener_browser.js` with installed Chrome (or set `CHROME_BIN` to its executable). It serves only the local screener and dependencies over loopback and captures shared links in memory. It exercises the 1,366 px desktop worker and 320 px mobile fallback, including Enter on a mitigation button, focus after the result refresh, and a 5,000 ft² round trip.

In the [blank-area case](../viz/screener.html?mw=50&day=75&night=50&dbc=&sb=&rx=302,-32), clear Building area, switch to metres, then copy and reopen the link. The modeled levels remain 58.7 dBA and 63.0 dBC. The A level remains above the 50 dBA night target. The base rounded the area to 16,700 m² on switching. This replay keeps the original 16,722.56338316038 m².

The [synthetic boundary case](../viz/screener.html?u=m&mw=50&day=75&night=70&dbc=&rx=302,-32) matches the base page at 16,650 m². Both return 58.7 dBA and 63.0 dBC at 152 m modeled equipment separation. The illustrative 152 m setback passes at equality. Supplying `sb=152.0001` or `sb=152.000000001` fails that check with the same levels. Editing the latter to 153 and then 152 restores equality and saves exactly 152 in the link. This exercises the numerical comparison only.

Base revision `ee898e444ecca066cce79bfecfa43bcc1ada9609` supplied these unchanged inputs.

| Implementation | SHA-256 |
|---|---|
| `viz/iso9613.js` | `0809a26cea5539f25601e8fb4589ec7f77ba7cf676bd7d7a2aa88ec581439efa` |
| `viz/iso9613-worker.js` | `31b268c8a73290cdcf74347c60eaf9711045761fbfb6dcb14d23399841d3dcc7` |
| `tools/screen_proposal.py` | `78feaad461ebbe0fb7425b6a5868765aefda4f6b5e0ec08149c2e9c706075685` |
