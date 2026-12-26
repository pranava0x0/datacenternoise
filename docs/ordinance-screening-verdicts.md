# Proposal screening verdicts

Python and JavaScript compare the same synthetic receiver cases in `data/ordinance_verdict_cases.json`. Both check day and night A-weighted limits, an optional C-weighted cap, tonal adjustment, and an optional installed-equipment setback. The equipment geometry includes standby generators even when they are off. A generator exemption removes only diesel sound from the numeric comparison; the remaining equipment is still checked. Selected daytime testing rules suppress night-specific checks. Select `full_limits` to apply all numeric caps during testing.

Empty receiver arrays or missing required levels/distances return an indeterminate verdict (`null` / `None`, `evaluation_status: insufficient_data`), unless a known violation already establishes failure. Finite numeric rule values are required. The UI describes results as modeled numeric limits, and presets are explicitly illustrative or hypothetical. Existing preset IDs remain usable in shared URLs.

The evaluator does not verify legal adoption, time of operation, advance notices, baseline studies, post-construction audits, acoustic accuracy, or other permit conditions. A passing numeric result is not a legal compliance determination. Draft clauses are illustrative drafting material.

Repeat the checks:

```sh
python3 -m unittest discover -s tests -p test_proposal_screener.py
python3 -m unittest discover -s tests
```

December 18, 2026: 13 proposal tests and all 58 repository tests passed. The proposal tests include 20 shared verdict fixtures and five complete synthetic proposal comparisons between the two engines. Browser review verified illustrative labels, a daytime-only violation, the `full_limits` draft clause, and zero captured console errors. These are software checks using hypothetical limits, not an independent legal or measured acoustic validation.

Merge review found that Python accepted `measurement_point='fence'` while continuing to place receivers at the home distance. It now evaluates the parcel boundary, matching the browser. Results retain the supplied `home_dist_m` and separately identify `measurement_point` and `receiver_dist_m`. The full-proposal parity cases now include a fence measurement, and a regression case checks a 500 m home that meets the numeric limits while the actual fence receiver exceeds them.

GitHub Actions runs the repository tests and JavaScript syntax check on pull requests and main pushes. The tests require Python's standard library and Node, and run with `python3 -S` so an undeclared local Python package cannot hide a missing test dependency. The workflow does not run external research services, acoustic measurements or the production load-flow solver.
