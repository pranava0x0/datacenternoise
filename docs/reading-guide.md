# Reading a noise report

Choose **Read a dBA value** beside the local examples on [Find your community](../viz/noise.html) or the [national viewer](../viz/national.html). In a study, use the underlined dBA button beside the modeled level. The reader keeps the original scenario and uses only fictional examples. The first question under **Ask** depends on how the reader opened. Copying the questions includes no location, model value or search query.

## Why 46.0 dBA is ambiguous

Each trace consists of ten consecutive three-minute LAeq values. The fictional records have no connection to a campus. In equal intervals the half-hour level is `10 log10(mean(10^(L/10)))`.

| Inputs in dBA | Half-hour LAeq in dBA | Last interval's share of energy |
|---|---:|---:|
| Ten intervals at 46 | 46.0000 | 10% |
| Nine at 36 and one at 55.6 | 46.0087 | 91.0% |

Both round to 46.0. Each input is itself an average. A short event within a three-minute interval could change the maximum while leaving that interval's average unchanged. LAFmax needs an A-weighted meter maximum with Fast time weighting. Never substitute the largest block average. See [NSW EPA, Noise Guide for Local Government, Table 25 and §6.6.3](https://www.epa.nsw.gov.au/sites/default/files/22p4215-noise-guide-for-local-government.pdf#page=184).

The location diagram contrasts a facility-only prediction at a boundary with a fictional all-source meter result at a home. An independent example at a single point combines two uncorrelated 43 dBA contributions over the same interval. Summing their energies gives `43 + 10 log10(2) = 46.0103` dBA. Nothing establishes either contribution from the total alone. For an actual comparison ask for a model at the microphone location, contemporaneous operating records, comparable weather, source-on and residual measurements, calibration and uncertainty. Avoid publishing home coordinates.

## Keep the protocols separate

* [Massachusetts DAQC Policy 90-001, 1 February 1990](https://www.mass.gov/doc/massdep-noise-policy/download#page=1) describes both the property line and nearest inhabited residence. The octave test compares a band with both neighbors. For the separate illustrative levels 40, 44 and 42 dB, the margins are 4 and 2 dB. This single triplet cannot exclude other tones. The policy separately addresses broadband increases above ambient. Its background definition uses the level exceeded 90% of the time during operating hours and allows another approach with the Department’s consent. PDF SHA-256 `2c43ca44c58a3d4bce9deb8ebab8a9d9ebf73a50a8752aa7c02382342cfbec0c`.
* [Danish EPA, Recommended noise limits](https://eng.mst.dk/industry/noise/recommended-noise-limits), “Noise from industry”, row 5 and accompanying paragraphs. The reader uses low-rise housing on a non-holiday Monday. Clock periods, reference durations and corrected outdoor rating levels are distinct. The separate nighttime maximum is 35 + 15 = 50 dB. The conditional 5 dB adjustment affects the rating. It does not establish a physical change in sound.
* The same Danish page's “Low frequency noise, infrasound and vibrations” section gives a different method for living spaces. It uses an indoor 10-minute A-weighted result over 10–160 Hz. The evening starts at 18:00. Do not substitute the ferry, turbine or G-weighted infrasound criteria on that page.

These examples explain how to read evidence. Confirm the locally applicable text, permit, time period, receiver, exceptions and method with the responsible authority. The viewer makes no compliance finding.

## Replay

Run `python3 -B -S -m unittest discover -s tests -p test_reading_guide.py`. The test renders the reader in Node without site data and independently checks the arithmetic in Python.

For a browser check, open both entry pages at 320 × 640, 390 × 844 and 1366 × 800. Use Enter to open the reader. Visit Time, Place, all three Criteria topics and Ask. Check that the chart has a text equivalent, the content fits at default text size, and Escape returns focus to the opener. Verify the six copied questions from a report, campus and model. With an alternative selected, opening and closing the reader should preserve the selection, URL and scroll position.
