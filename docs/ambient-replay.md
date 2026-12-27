# What a daily average can hide

The [fixed comparison](../viz/noise.html#ambient) asks how a steady hypothetical contribution of **50 dB(A) at the receiver** would change a measured ambient day. The selected twin, propagation method, mitigation and tonal adjustment have no effect on this example.

## Question and inclusion rules

Before comparing levels, require a primary field record with the same source and receiver geometry, known operating state, measurement window, background treatment, weighting and metric as the facility prediction. A modeled contour, a phone report or an unmatched ambient reading cannot supply a calibration residual.

No pair qualified in this bounded review. The component evidence register contains four reported field cases, one external model and three sites without readings. The [county-hosted Great Oak presentation, slides 2 and 8–10](https://www.pwcva.gov/assets/2025-03/DCOAG%20Great%20Oak%20Status%20Proposed%20Ordinance%20Levels%20PowerPoint%2020250319.pdf) discusses traffic and shows moving averages. It supplies no matched source state and residual background for our receiver. [Martin Table 6](https://efiling.energy.ca.gov/GetDocument.aspx?DocumentContentId=81714&tn=247326#page=22) reports existing on-site DNL for a proposed project. Neither provides a measured operating contribution for our model.

For the fallback test, take every complete 24-hour monitor day in Walsh-Bowers Appendix C. Use only hourly A-weighted equivalent levels, in local clock order. Reject missing hours rather than impute them. Before replay, set agreement at **within 1 dB** of each printed day, night and DNL summary. If the hour inputs and output are independently rounded to whole dB, each can contribute up to 0.5 dB. Some filed summaries were visible during source selection. This is an internal reproduction check, without a blind holdout or a fitted parameter.

## Source and scope

Bollard Acoustical Consultants, *Environmental Noise & Vibration Assessment, Walsh-Bowers Data Center*, BAC 2022-089. Filed August 31, 2022 in California Energy Commission docket 22-SPPE-01, TN 245768. The [measurement method and Table 3, PDF pp. 11–12](https://efiling.energy.ca.gov/GetDocument.aspx?DocumentContentId=79971&tn=245768#page=11) describe a June 29–30, 2022 survey with Larson-Davis LxT integrating meters, Type 1 per the report, calibrated before use with a CAL200. LT-1 represents the project parcel. LT-2 is a southern proxy for residential surroundings. Traffic, industry and possibly trains contribute. The proposed project supplies no paired operating record. Microphone height, contemporaneous weather and post-survey drift were not verified for these records.

The [weighting and DNL definition, pp. 3–4](https://efiling.energy.ca.gov/GetDocument.aspx?DocumentContentId=79971&tn=245768#page=4) establish the A-weighted basis.

The full document was checked in memory on 2026-12-27 at 06:48 UTC. The PDF had 8,007,950 bytes and SHA-256 `49cc13d6bedae885cea1c9bd9a343689ed490b8acc0770674e3847cdb3d5656b`. Text extraction and visual inspection of [Appendix C, pp. 28–31](https://efiling.energy.ca.gov/GetDocument.aspx?DocumentContentId=79971&tn=245768#page=28) supported the local calculation. Checking the figures establishes factual support. Permission to redistribute the hourly tables has not been established. The public example contains only derived comparisons rounded to tenths. No raw records are required by the software or tests.

## Fixed comparison

For each of two monitors on June 29 and 30, assume the same independent, constant A-weighted receiver contribution over 24 hours. Sum energies using the [FHWA sound addition method](https://www.fhwa.dot.gov/ENVIRonment/noise/noise_barriers/design_construction/design/design03.cfm). A level L contributes relative energy 10^(L/10). Convert the sum back using 10 log10. Compare the combined energy with the measured ambient alone. The largest increase in hourly LAeq occurs in the quietest hour. It is distinct from Lmax.

Daytime runs from 07:00 to 22:00 local time. For day-night average sound level (DNL), multiply nighttime energy by ten for the remaining nine hours of the calendar day before averaging across 24 hours. For a steady contribution S, its DNL is S + 10 log10(105/24). Add it in energy terms to the ambient DNL. No C-weighting, peak metric, percentile, spectrum or tone enters either comparison.

| Survey day in June 2022 | Hypothetical DNL rise | Largest hypothetical hourly LAeq rise |
|---|---:|---:|
| LT-1 · Jun 29 | +0.5 dB | +1.2 dB |
| LT-1 · Jun 30 | +0.7 dB | +1.2 dB |
| LT-2 · Jun 29 | +0.4 dB | +4.1 dB |
| LT-2 · Jun 30 | +0.5 dB | +7.0 dB |

At LT-2 on June 30, allowing every ambient input to vary by ±0.5 dB for rounding gives **0.4–0.6 dB** for the DNL rise and **6.5–7.4 dB** for the largest hourly rise. These bounds round outward to tenths. The added sound stays fixed. Both rises decrease as ambient energy increases, so shifting all ambient inputs together to each endpoint covers any combination of their rounding errors. This calculation excludes instrumentation, weather and sampling uncertainty.

## Checks and limits

The local replay checked 96 hours. All 12 filed day, night and DNL summaries agreed within the predefined tolerance. The largest absolute difference was **0.4163 dB**. As a negative control, arithmetic averaging of decibels missed the tolerance in five of eight day or night comparisons. These checks establish consistency of the averaging method only. No operating facility measurement was paired with a prediction. Two days cannot establish seasonal variability, propagation accuracy, actual effects, audibility or compliance.

Run `python3 -B -S -m unittest discover -s tests -p test_ambient_replay.py` for the public regression. It checks the graphic against the rounded summaries and exercises the method on synthetic inputs. A separate source replay requires independent access to the filing. Use the Leq column in Appendices C-1 through C-4, compare the ambient summaries with Table 3, then add the fixed contribution as described above. Do not substitute arithmetic averages of levels or add to values already rounded to the daily summary.
