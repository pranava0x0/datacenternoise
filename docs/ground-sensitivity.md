# Does hard ground always give a higher level?

[Compare the same receiver under four assumptions](../viz/noise.html?twin=aws-new-carlisle-in&mode=grid&variant=base&ground_compare=lbnl&ground_at=E300#ground-study). At the New Carlisle model’s east 300 m point, the default gives 49.0 dBA, hard ground 49.6 and the saved mixed setting 51.4. Removing the mixed setting’s uniform 2 dB allowance gives 49.4. The allowance alone takes this result across 50 dBA. This example was selected after counting to show the distinction.

## Question fixed before counting

The old viewer described hard ground as a worst case. Can either of the other two saved settings exceed its modeled A-weighted level at the **same receiver by at least 1 dB**, even allowing for rounding? Also check whether the settings put levels on opposite sides of 50 dBA. Finally, remove the uniform allowance and compare ground factors under the same general formula.

Use grid power, the original layout, unchanged sources and no tonal rating adjustment. Require complete triples of `grid|base`, `grid|base@hard` and `grid|base@lbnl`. Pair fixed receivers by ID at 50, 150, 300 and 600 m beyond the four fence midpoints. Pair mapped building proxies by index within each payload. Eighteen of 20 models supply the grid comparison. `dataone-vineland` and `xai-southaven-colonial-hills` lack that case. Ten of the 18 include mapped proxies. Keep the two samples separate. Counts give each point one vote, so models with many proxies have more influence.

| Matched grid/base comparison | Fixed points (288) | Mapped home proxies (1,216) |
|---|---:|---:|
| Default at least 1 dB above hard | 127 | 492 |
| Hard at least 1 dB above default | 76 | 22 |
| Mixed with +2 dB at least 1 dB above hard | 194 | 1,214 |
| Either saved alternative at least 1 dB above hard | 198 | 1,214 |
| Mixed without offset at least 1 dB above hard | 0 | 0 |
| Three saved results span both sides of 50 dBA | 39 | 49 |
| Mixed setting crosses 50 dBA when adding 2 dB | 23 | 38 |
| Only the mixed setting with its offset is above 50, all other values strictly below | 7 | 14 |

Rows overlap. Each stored level is rounded to 0.1 dB. For independent differences require at least 11 tenths, allowing ±0.05 dB on each input. For a split require a value strictly below 50 and another strictly above. Equality cannot establish a split. The study reference and 1 dB margin test numerical sensitivity only. There is no measured time window, occupancy check, population inference or compliance assessment.

## What the control isolates

- **Hard and mixed** both use the general octave-band ground formula. The model applies a single ground factor G across the path, 0 for hard and 0.5 for mixed. Higher G increases or leaves unchanged the modeled ground loss in each band. Taking the larger of that loss and barrier loss preserves that order. A barrier can make both choices give the same loss.
- **The saved mixed setting** also adds 2 dB to every source part in every band. Adding 2 dB multiplies every mean-square pressure term by 10^(2/10). Summing preserves that multiplier, so subtracting 2 dB from the saved total removes it at stored precision. This would fail for a change confined to one source. The derived value is a diagnostic. It never changes the map, stored output or mitigation table. As a negative control, no offset-removed mixed value exceeded hard ground even by one stored tenth in either grid sample.
- **The default** changes the calculation itself. It uses a simplified ground term and adds a separate reflection correction. The general method omits that separate correction. On a path where barrier loss dominates both ground terms, the default can therefore give a higher result. The totals cannot identify the controlling path or explain a particular point uniquely.

The spread across settings is neither a confidence interval nor a conservative bound. To choose an appropriate setting, document ground cover along the path, source and receiver heights, terrain, intervening buildings and barriers, and the operating state. Check predictions against independent, source-attributed observations under matched conditions. [Environment Agency modelling guidance, sections on buildings, barriers and terrain](https://www.gov.uk/guidance/noise-impact-assessments-involving-calculations-or-modelling) explains the importance of elevations and geometry.

## Why the viewer comparison changed

A follow-up audit found that selecting an alternate map method also changed the baseline in the mitigation table. The mitigation rows exist only for the default formula. This mixed two assumptions in a single reported change.

At 50 dBA across 83 individual grid mitigation rows, substituting the hard baseline changed 78 deltas and reversed seven signs. Substituting the saved mixed baseline changed 73 deltas with zero strict sign reversals. Compare the [Salem Township case with hard ground selected](../viz/noise.html?twin=aws-salem-township-pa&mode=grid&method=hard&lim=50#ground-study). Its map shows a 340 m sampled setback. The default baseline is 380 m and the default wall case is 360 m. The matched change is −20 m. Using 340 m as the baseline would report +20 m.

The table and layout findings now consistently use the default formula. The map and headline retain the selected setting. The new matrix compares the original layout within the selected operating case. Select any cell to inspect all three saved levels and the derived control. Copy link retains the cell and comparison with `ground_at` and `ground_compare`. Legacy method IDs remain valid.

## Evidence and replay

- [Clonshaugh data centre filing, AWN DK/20/11913NR01, Appendix C, Ground Effect](https://epawebapp.epa.ie/licences/lic_eDMS/090151b2808ec433.pdf#page=176) assumes G = 0.5 off site and uses 1.6 m and 4 m receivers. This supports a mixed-ground example. It cannot establish a uniform G for these sites.
- [Berkeley Lab wind survey presentation, slide 21](https://eta-publications.lbl.gov/sites/default/files/lbnl_webinar_sound_modeling_-_20180302_final_with_sup_slides.pdf#page=21) pairs G = 0.5 with +2 dB for a wind turbine sound metric. [Haac et al. (2022), footnote 13](https://eta-publications.lbl.gov/sites/default/files/in_the_shadow_of_wind_energy_journal_article_open_acess.pdf#page=12) describes a one-hour wind estimate using 4 m receivers and a 2 dB uncertainty allowance. The repository uses 1.5 m receivers and static operating cases. Its `lbnl` key borrows settings and supplies no hourly data or site-specific uncertainty estimate.
- Checked selected sections on 2026-12-27 UTC. The three PDFs were reviewed through indexed primary text. No original PDF byte hashes were verified. The Environment Agency HTML retrieved at 10:50 UTC had SHA-256 `8b359d3876182e327b775937eaff8dc8b4b58a8a91b902f03573349ab0ad7a4a`.

At main `a97f3336dbc2aae95c328eb8a3c355049c2db78c`, see [tools/noise.py](../tools/noise.py) lines 48, 488–539, 617–638 and 667–712 for receiver height, path terms, energy summation and saved method coverage. Solver SHA-256 is `081ecbc90bb66ba608158b31957e1e4d106593253f0a88ff00bba2981aa5a1f5`.

```sh
python3 -B -S -m unittest discover -s tests -p test_ground_sensitivity.py
```

The [offline regression](../tests/test_ground_sensitivity.py) reads the pinned `data/noise-<id>.js` payloads, reconstructs the counts and checks all 3,216 cell comparisons against the viewer across 67 model and operating-case combinations. It also exercises the page entry point, shuffled and missing receivers, share state and a synthetic unequal-source control. No propagation calculation or integration build is needed.
