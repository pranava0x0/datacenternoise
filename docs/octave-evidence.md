# Can two broadband levels settle an octave question?

[Move the 250 Hz band while holding A and C fixed](../viz/noise.html?twin=aws-new-carlisle-in&mode=grid&variant=base#octave-study). A band can cross a published reference even while both totals stay exactly the same. Request receiver spectra if the band itself matters. A small C−A gap cannot close that question.

## Question fixed before counting

Can a modeled point below 50 dBA admit two nonnegative octave spectra consistent with its saved A and C levels, one below and one above **61 dB at 125 Hz**? Require the ambiguity to persist for every pair of totals within ±0.05 dB of the stored tenths. Repeat with at least 1 dB clearance on both sides. Check whether the 15 dB C−A prompt appears. These margins test arithmetic sensitivity only.

Take every unsuffixed `grid|base` case (default ISO method, original layout) and all 16 fixed receivers per case. Pair A and C at the same point. Use all four model axes at 50, 150, 300 and 600 m beyond fence midpoints. Exclude other operating cases, mitigation, combined variants, rating adjustments and home proxies. The latter store A alone. At main `a48d8444fbf5f2688fb931420faabcba09794746`, 18 of 20 payloads have this case. `dataone-vineland` and `xai-southaven-colonial-hills` lack it. All 288 pairs were complete and 159 were below 50 dBA, even allowing for rounding.

**Initial result.** Zero of 159 could span 61 dB at 125 Hz. C alone already rules this out in the model. The 125 Hz contribution to C has a −0.2 dB correction, so even the entire C energy allocated to that octave puts it below the reference here.

**Follow-up after that negative result.** Repeat at the next octave, 250 Hz, using the adjacent row in the same table. Also remove C as a control at both frequencies. The A-only column requires the ambiguity to hold for every rounding value too.

| Outdoor night example | Could span using A alone | Could span using A and C | Still span with 1 dB clearance using both | Always below using both |
|---|---:|---:|---:|---:|
| 125 Hz, 61 dB | 54 | 0 | 0 | 159 |
| 250 Hz, 53 dB | 65 | 27 | 18 | 132 |

At 250 Hz all 27 ambiguous points had a gap below 15 dB. So did the other three points in each corresponding four-side comparison, including the rounding allowance. The viewer prompt asks a different question. This result supplies no detection rate for low-frequency noise or tones. Points share equipment and propagation assumptions. The counts cannot estimate prevalence at homes or operating sites.

## What would make validation meaningful?

The [Township of Wantage, NJ, Ordinance 02-2021](https://www.wantagetwp.com/municipal/2021/ordinances/ord_21-02.pdf#page=6) gives the example values in Tables I and III, pp. 6–7, residential outdoor column, 10 pm to 7 am. Sections VI–VII specify measurement context and refer to N.J.A.C. 7:29-2. [March 11, 2021 minutes, pp. 2–3](https://wantagetwp.com/municipal/2021/minutes/mc_031121.pdf#page=2) record the adoption vote. This historical example establishes neither the current governing text nor jurisdiction over any modeled point. The grid scenario has no verified nighttime operating interval.

For a field comparison, agree on the following before collecting evidence.

1. **Match the quantity and location.** Equipment sound power (reference 1 pW) is an emission input. Receiver sound pressure levels (reference 20 µPa in air) reflect propagation. Confirm the receiving property category, position at or within its boundary, microphone height, orientation and reflecting surfaces. Reproduce that geometry in the model. The model uses 1.5 m receiver height. Fixed fence offsets cannot substitute for surveyed locations.
2. **Match the operation.** Document the source, active equipment, load, duty cycle and time window. Synchronize observations and operating logs. Compare the same state, weather and propagation direction. If the source varies, keep the time history. A static prediction supplies no equivalent averaging interval or meter response.
3. **Retain measurements suitable for the method.** See the [NJDEP courtesy copy, §§ 7:29-2.4 through 2.8](https://dep.nj.gov/wp-content/uploads/rules/rules/njac7_29.pdf#page=14), particularly 2.7(f)1 and 2.7(f)2. Record the meter and filters, pre/post calibration, battery checks, wind, windscreen and extraneous events. The procedure uses A/slow for continuous sound and flat, linear or Z for octave levels. Record minima and maxima. Seek a representative test lasting at least 10 minutes unless the source duration or duty cycle is shorter. For octave measurements require steady level and character. Discontinue if variation exceeds ±2 dB in bands containing principal source frequencies.
4. **Isolate the source.** Keep the measured total and neighborhood residual separately in matching bands. Use the same location with the source stopped where feasible, otherwise document the protocol's alternative-location conditions. Apply the applicable residual correction and rejection rules before comparing facility-only levels. Report an unresolved comparison where attribution fails.
5. **Match spectral resolution.** Table III includes 31.5 Hz, outside the solver’s eight octaves. Request predicted unweighted pressure by band at the field receiver, with source spectra, propagation assumptions and model uncertainty. Compare matched bands against source-specific measurements on independent operating intervals. Predefine an acceptance tolerance from measurement and model uncertainty. Rounding and the experiment’s 1 dB margin supply no such tolerance.
6. **Investigate tone separately.** A peak within a band and broad noise can carry the same octave energy. Record audibility, masking, duration and nearby competing sources. Retain one-third-octave evidence and time-resolved narrowband FFT spectra with resolution and window settings for suspected lines. Check whether a line follows equipment state. [Environment Agency guidance on BS 4142, commentary on 9.2 and § 9.3](https://www.gov.uk/government/publications/method-implementation-document-mid-for-bs-4142/method-implementation-document-mid-for-bs-4142) distinguishes listening, one-third-octave and FFT approaches and warns about moving or intermittent tones. This is engineering context from England, separate from the township protocol. The viewer's optional +5 dB rating cannot establish a tone.

No such matched field record was used. This study tests information loss in saved broadband totals. It does not calibrate acoustic propagation or evaluate compliance.

## Independent replay

In [tools/noise.py](../tools/noise.py) see lines 41–49, 582–588 and 618–678. Let E(L) = 10^(L/10). For each model octave i, let xᵢ be nonnegative relative mean-square pressure, aᵢ = E(AWᵢ) and cᵢ = E(CWᵢ). The two constraints are Σaᵢxᵢ = E(A) and Σcᵢxᵢ = E(C). We deliberately relax the equipment templates and propagation model. Compatible spectra are mathematical examples, with no claim they could be produced by a particular machine.

With A alone the largest target energy is E(A)/aₖ. With two constraints, a vertex has at most two occupied bands. The [replay test](../tests/test_octave_study.py) reads solver constants without executing the solver and enumerates the 28 band pairs at all four corners of the rounding rectangle. At every corner it finds a feasible spectrum with zero target energy. For ambiguity it also requires a feasible spectrum above the reference at every corner. Convex combinations in **energy** space extend both constructions throughout the rectangle.

Independently, set r and R to the smallest and largest cᵢ/aᵢ across all eight bands. The remaining energy after removing the target must have a C-to-A energy ratio between r and R. Thus xₖ cannot exceed either expression below.

```text
(E(C) − r E(A)) / (cₖ − r aₖ)
(R E(A) − E(C)) / (R aₖ − cₖ)
```

For exclusion, use high C and low A in the first expression, high A and low C in the second. The smaller upper bound rules out the reference everywhere in each remaining rectangle. This avoids assuming the largest feasible band must occur at a corner.

The viewer uses only the saved New Carlisle west 150 m pair (47.6 dBA, 54.7 dBC). Set the 250 Hz level between 52 and 54 dB, subtract its contributions from both energy sums, and solve the two remaining equations for 125 Hz and 1 kHz. Other bands have zero energy. Python recomputes A and C from the JavaScript plot positions at all 21 slider settings before label rounding.

```sh
python3 -B -S -m unittest discover -s tests -p test_octave_study.py
```

## Source receipt

Selected sections checked 2026-12-27 UTC. SHA-256 values identify the bytes read. No external documents are bundled.

- Wantage text including both visually checked tables, 09:32 UTC, `13508cccffcb7e8b962361e955890a9371c6df87d6cd097c29064950c8c7bfdc`.
- Township minutes, 09:35 UTC, `87fc1ccc8599996e614ee84638bbfca49f4675063ec51af41bb133b8811ad384`.
- NJDEP procedure reviewed through the official PDF’s indexed text. Direct download returned an HTML challenge. No PDF byte hash verified.
- Environment Agency HTML, 09:35 UTC, `24069fe9c166385c2a4a1b386afeb3b346cac7f31e28c984598cbe2fa672f7e1`.
- Solver source, `081ecbc90bb66ba608158b31957e1e4d106593253f0a88ff00bba2981aa5a1f5`. Inputs are the pinned `data/noise-<id>.js` result objects selected by `tools/noise_data.py`.
