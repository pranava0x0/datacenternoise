# Which plan holds up across a neighborhood?

[Compare packages in the GB300 example](../viz/noise.html?twin=gb300-nvl72-hall#tradeoffs). Suppose a resident wants a reduction even at the point helped least. A slower fan setting could be available on a cool night but unavailable at full cooling demand. A planting plan could take years to establish. Does the same package still lead?

## Controls fixed before ranking

At `14ae54fe12b24c530152baec59d096e5499e88fd`, take all six reference designs, excluding every site study. Use the original geometry, default ground method, grid operation and the saved single-generator test. For each case compare the same 16 fixed receiver IDs at 50, 150, 300 and 600 m beyond each fence midpoint. No mapped homes, hours of operation, outages, gas cases, moved layouts, alternate propagation methods, background levels or rating adjustments enter the scores.

Compare every single, pair and triple of quieter equipment, slower fans, screens, berm and trees. These 25 plans per example are stored combinations. Applying one measure to a package can change the benefit of another. Never add the separate reductions. Use the saved variant without slower fans or without trees, and without both, as discrete fallback cases. These represent complete removal of those features. They do not simulate partial loss or prove thermal feasibility.

1. At each point compute original minus plan A-weighted receiver level in integer tenths. The **grid** score takes the minimum over points with the full plan on grid power.
2. The **stress** score takes the minimum over points, both operating cases and every applicable fallback. The matrix shows each point's minimum, potentially from different cases. No single snapshot need produce the whole matrix. Recompute independently for C weighting as a diagnostic.
3. After exclusions and a measure count cap, retain the Pareto frontier. Maximize both drops and minimize count. Require at least one strict improvement for dominance. Sort by stress, grid, then fewer measures, preserving saved order on ties. The count reflects distinct commitments. It cannot estimate cost, labor or energy.
4. As a follow-up sensitivity check, replace the whole quiet grade with the standard grade in the selected plan and repeat the stress test. Separately, rule out replacement equipment and optimize the remaining choices. Switching a grade and reselecting a package answer different questions.

## Results with at most two measures

All numbers below are modeled drops in dB. Each row compares 15 packages. **Gear** means the assumed quieter equipment suite. **Fans** means the slower setting. The last two columns use different constraints.

| Reference | Best grid plan | Grid drop | Stress leader, gear + screens | Same screens, standard grade | Best stress without gear, screens + berm |
|---|---|---:|---:|---:|---:|
| AMD Helios RD121 | Gear + fans | 8.0 | 7.0 | 0.5 | 0.9 |
| GB300 NVL72 | Gear + fans | 8.0 | 7.3 | 0.5 | 1.0 |
| RD115 RapidScale | Gear + fans | 8.0 | 7.8 | 0.9 | 1.3 |
| Vertiv 027 | Gear + screens | 8.8 | 8.8 | 0.5 | 1.1 |
| Vertiv MegaMod HDX | Gear + fans | 9.3 | 7.6 | 0.9 | 1.3 |
| Vertiv OneCore 12.5 | Gear + fans or gear + screens | 7.1 | 7.1 | 0.5 | 0.9 |

For GB300, gear plus slower fans scores 8.0 on grid and 5.5 under stress. Gear plus screens gives 7.3 in both. Its limiting A-weighted comparison is 36.3 to 29.0 dBA at the north 600 m point on grid. The smallest C-weighted drop is 6.5 dB. The shared source grades and propagation assumptions limit generalization across designs. These are six related simulations, with no field validation of the ranking.

**Can the lead survive error?** Compare against every allowed package, including dominated ones. In GB300 the next stress score is 6.0 dB for gear plus berm. If each paired drop differs from its stored value by at most e, its minimum also moves by at most e. The gap can shrink by at most 2e. Reserve 0.1 dB per paired drop for rounding the two inputs. The remaining strict condition is additional absolute error below (1.3 − 0.2)/2 = 0.55 dB on every paired drop. This is a sufficient condition only. No data establish that directivity, weather or equipment errors fit it. The grade substitution shows how the result can fail.

## Evidence to request

* [Model code](../tools/noise.py), especially `layout`, `sources` and `RECEIVERS`, defines the screen geometry and sound powers. The suite assumes quieter cooling, transformer and diesel grades. The fan setting changes cooling sound power by an assumed 4 dB. Equipment power and receiver pressure are different quantities. Obtain directional octave data at design load and check openings, terrain, inversions and winds. [ISO's outdoor propagation scope](https://www.iso.org/standard/74047.html) explains favorable propagation. The saved simplified model does not demonstrate conformity to a particular edition.
* Follow the [US DOE design guide](https://www.energy.gov/sites/default/files/2024-07/best-practice-guide-data-center-design.pdf#page=18) on airflow, controls and inlet temperature. Request matched workload and temperature tests, total cooling kWh, reserve capacity and alarm response plans. Check service access, replacement parts, staffing, available land and maintenance responsibility. No kWh, staffing or cost model was available.
* [Environment Agency BS 4142 guidance](https://www.gov.uk/government/publications/method-implementation-document-mid-for-bs-4142/method-implementation-document-mid-for-bs-4142), sections 6–10, distinguishes ambient, residual and background measurements. At quiet rural locations obtain representative pre-project nights. Match weather, operating state, microphone setup and averaging window. LAeq,T averages energy over T. LA90,T is exceeded for 90% of T. It cannot replace residual LAeq,T in energy subtraction. Separating contributions is especially uncertain when ambient and residual differ by less than 3 dB.
* The historical [Fairfax County chart](https://www.fairfaxcounty.gov/planning-development/sites/planning-development/files/assets/documents/zoning%20ordinance/noise%20amendment/soundsummarychart11-17-15.pdf#page=5) distinguishes daytime and nighttime continuous levels. [NSW EPA 2017 Table C1](https://www.epa.nsw.gov.au/sites/default/files/17p0524-noise-policy-for-industry.pdf#page=62) addresses character corrections. A conditional tone correction changes a rating, never the physical sound. A and C totals cannot identify a tone. These separate jurisdictional examples do not set a limit for any model.

## Replay

Run `python3 -B -S -m unittest discover -s tests -p test_tradeoffs.py`. Python independently enumerates the point comparisons and all 32 exclusion sets at each of three caps. Node runs the viewer functions and tests shuffled receivers, missing metrics and ties. No solver or network access is required. For a manual check open the example, select gear plus slower fans and copy the comparison. Reopen it, exclude new equipment, then switch reference design. The filters carry over and the shortlist is recalculated.
