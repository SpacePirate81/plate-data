# B23-ACOU-1214_ELARA_static-fire-acoustics

**This review is being conducted using the Peer Review Team 5-Step Workflow 2.0 + Verification Protocol v1.1. Technical Editor: Dr. Soren Vale (Bot seat).**

Seat: Elara, Step 2 domain (science: propagation, acoustics, overpressure). Hardware and geometry inputs: Sprucc. SYN: Soren. Date: Dec 14, 2026 (ET). Status: PROVISIONAL (vehicle inputs are inference-grade; see ledger). Job (Wil, Dec 14, 6:10 AM ET): estimate the pressure-wave strength at the camera for the B23 full-duration static fire in SpaceX's post https://x.com/SpaceX/status/2131794819584491979 (second video, 21.4 s, 3840x2160).

## 1. Bottom line

- **At the camera (about 100 m, range 80-160 m from the OLM centerline) the honest answer is "beyond far-field model range."** The camera sits inside the extended source region of a 33-engine plume (about 10-21 equivalent nozzle diameters). The Gee/BYU far-field equation and the Kinney-Graham blast curve do not apply there. **No model value and no TNT equivalent is given at the camera.**
- What can be said is a bounded near-field range, anchored to measured Artemis I Mobile Launcher data (not modeled): about **148 to 168 dB OASPLmax at 80-160 m (about 152 to 167 dB at the central 100 m)**, rms pressure roughly 0.5 to 5 kPa. This is Inference-grade scaling of a measurement made on another vehicle; ranges and caveats are in section 6.
- Far-field results are given at 500 m (the model's edge), 1 km and 5 km for both thrust cases (section 7). The central case at 1 km is about 141-142 dB and about 1.3-1.4 kPa peak (about 2.1-2.5 tonnes of ground-level TNT, "a charge giving the same peak overpressure at this distance, not energy released").
- The "high" scenario exceeds measured Starship launch levels at every range and is flagged as probably unphysical.

## 2. Self-assessment

- Done by me: test-time evidence, KBRO weather and sounding records, literature anchors (read Full where marked), model rerun with Sprucc's inputs, near-field anchor search.
- Not done: no acoustic measurement of any Starship static fire was found; no audio-based check (track not synced, per Sprucc); no pad geometry (deflector exits) known; Raptor 3 and burn time are inference.
- Confidence: far-field central case at 1-5 km: moderate (model reproduces measured launch levels within 0.5 dB at 1/5/10 km, but a static fire with a deflector and deluge is a different source). Near field: low. Weather effect: not quantifiable better than a few dB.
- Where I could be wrong: installation/deluge loss (0 to -6 dB is my bound), directivity toward the trench exits, crest factor, and whether KBRO (about 30 km west of the pad) represents the coast.

## 3. CONFLICT — OPEN items

**CONFLICT — OPEN 1: thrust per engine.** SpaceX's Aug 2024 X post (post id 1819772716339339664, per Sprucc, primary) gives Raptor 3 at 280 tf (2.746 MN) sea level. spacex.com's Starship page lists 250 tf per engine and 8,240 tf total, while 33 x 280 tf = 9,240 tf. Both were run as separate cases (A: 280 tf, B: 250 tf). No winner is picked. Effect: about 0.5 dB (A is louder). (Note 33 x 250 = 8,250 vs 8,240 listed: differs within rounding.)

**Not a conflict, but open and non-primary:** test date/time (Dec 11, about 21:25 UTC, vs the post on Dec 12) rests on live media only; engine count (33) is non-primary; whether B23 is Raptor 3 is inference.

## 4. Status Ledger

| Item | Value | Status | Basis |
|---|---|---|---|
| SpaceX post time | 2026-12-12 16:54:26 UTC (11:54 AM ET); 2 videos, 2nd = 21.4 s | Verified | X API record read Full (raw/tweet.json); post gives no test date |
| Static-fire time | about 21:25-21:26 UTC on Dec 11 (4:25 PM ET) | Sourced, unverified (missing: primary) | @NASASpaceflight post 21:26:48 UTC (X API, raw/x_search_nsf.json); trackers starshipdesk/thespaceroad trace to the same NSF post: ONE lineage; City of Starbase closure notice names no test |
| Burn duration | about 15 s (13-17) | Sourced, unverified | Sprucc's frame measurement; assumes clip is real-time |
| Engines lit | 33 | Sourced, unverified | NSF, shattered.io, starshipdesk (non-primary); not countable on video |
| Test-day air | 23.9-24.4 C, RH 52-54 %, SLP 1017-1018 hPa, wind 140 deg 16-18 kt (gust 24-26), clear, 20:53 and 21:53 UTC | Verified | KBRO ASOS via Iowa Environmental Mesonet, read Full (raw/kbro_asos_20261211.csv). Station is about 30 km west of the pad: representativeness is Inference |
| Upper air | SE 11 kt surface; 150 deg 26-31 kt at 0.8-1.0 km; subsidence inversion about 1.5-1.7 km | Verified | KBRO 00Z Dec 12 sounding (about 2.5 h after test), read Full (raw/raob_kbro_20261212_00z.json); time offset noted |
| Gee/Mathews peak-level equation and Starship launch levels 145.7 / 131.5 / 125.2 dB at 1 / 5 / 10 km (F = 74 MN, U = 3.2 km/s, eta = 0.35 %, DI 5 dB, +6 dB ground, peak at 20 deg elevation) | model reproduces 145.6 / 131.7 / 125.6 | Verified | Gee et al., Acoustics 2025 paper p126 (grade B, BYU team, read Full), https://www.acoustics.asn.au/conference_proceedings/AAS2025/papers/p126.pdf |
| Weather moves Starship levels 3-4 dB at 10 km (Flight 5 vs 6) | 3-4 dB | Verified (excerpt read) | Gee et al. 2025, JASA-EL 5(2) 023602, https://pubs.aip.org/asa/jel/article/5/2/023602/3337259 |
| Flight 5 flyback boom 0.34 kPa was the highest-amplitude event at all 8 stations (9.7-35.5 km) | 0.34 kPa | Verified (excerpt read) | Gee et al. 2024, JASA-EL 4(11) 113601, https://pubs.aip.org/asa/jel/article/4/11/113601/3320807 |
| SLS Artemis I near-field: 12 ML-tower sensors at 2 and 4 De_eff, OASPLmax about 162 to >170 dB, source about 10 De downstream; De_eff = 7.06 m; liftoff thrust 39.1 MN | as stated | Verified | Kellison & Casiano 2025, JASA-EL 5(10) 103601 (grade B, read Full, open access), https://pubs.aip.org/asa/jel/article/5/10/103601/3367965/Plume-generated-near-field-acoustics-during ; NTRS 20250005743 |
| 4-De datum about 163 dB and 2-De datum about 171 dB | derived | Inference | From the text: 166 dB model "about 3 dB greater than the data" at 4 De; 169 dB at 2 De "about 2 dB less" than data. Figure values not read |
| SLS OAPWL 202.4 dB, eta about 0.33 %; Saturn V about 204 dB | as stated | Sourced, unverified (abstract only) | Kellison & Gee 2023 JASA-EL 3(11), https://pubmed.ncbi.nlm.nih.gov/37987643 ; Gee 2022 JASA 152(2), https://pubs.aip.org/asa/jasa/article/152/2/1068/2838405 |
| SP-8072 acoustic efficiency 0.2-1 % | range used as low/high | Sourced, unverified | Range as given in the job brief; SP-8072 text read only in OCR excerpts (an OCR line reads W = 0.005 n F U), not the full method. https://ntrs.nasa.gov/api/citations/19710023719/downloads/19710023719.pdf |
| Kinney-Graham overpressure formula | Ps/Pa = 808[1+(Z/4.5)^2] / sqrt[(1+(Z/0.048)^2)(1+(Z/0.32)^2)(1+(Z/1.35)^2)] | Sourced, unverified | Seen in secondary papers (arXiv 2408.04078; PMC6466150); original 1985 text not read. Kingery-Bulmash/UFC 3-340-02 not read this run; its validity range was not checked |
| Starship static-fire acoustic measurement | none | Not found | Every anchor is a launch, not a static fire |
| Near-pad measured data, Shuttle (STS-1 IOP), Saturn V, Falcon 9/Heavy | numeric values | Not found | Sources exist (NTRS 19840002060, 19820018495) but numeric near-pad levels were not retrievable; Shuttle IOP is solid-motor, not applicable to methalox |
| Crest factor (peak minus 1-s OASPL), Starship static fire | 10 / 15 / 20 dB | Not found; Inference | Starship-specific value not found |
| Deluge damping; deflector exit positions; Raptor 3 exit diameter | | Not found / GAP | Sprucc: not published |
| Camera distance 100 m (80-160), bearing 204 deg (195-215) | | Inference | Sprucc's pinhole solve; OLM position from OSM* non-primary |

## 5. Test-day propagation

- Wind from 140 deg means sound is carried toward 320 deg (northwest, inland). The camera bearing from the OLM is about 204 deg, which is 116 deg away from downwind: slightly upwind/crosswind. The along-path wind component is about -0.44 x 8 m/s, so I skewed the refraction bound negative for this bearing (low -2.2, central -1.1, high +1 dB, phased in between 1 and 5 km; zero at 500 m and 1 km). All Inference. The surface inversion/capping layer at 1.5-1.7 km and the 26-31 kt low-level jet can duct low frequencies at long range, which is why the high bound is positive.
- Contour skew bounds by azimuth of receiver (bearing from pad: low / high dB): 0°: 0 / +2.3; 30°: 0 / +1; 60°: -0.9 / +0; 90°: -3.2 / +0; 120°: -4.7 / +0; 150°: -4.9 / +0; 180°: -3.8 / +0; 210°: -1.7 / +0; 240°: 0 / +0.5; 270°: 0 / +1.9; 300°: 0 / +2.8; 330°: 0 / +3. Plan SPL contours with these as bounds, not as a measured pattern.
- Atmospheric absorption (ISO 9613-1 at 24.1 C, 52.7 %, 101.66 kPa) over a roughly 9 Hz peak spectrum is under 0.1 dB to 9 km: negligible for OASPL.

## 6. Near-field finding at the camera (anchored, not modeled)

Anchor: SLS Artemis I Mobile Launcher tower sensors, OASPLmax about 163 dB at 4 De_eff (28 m) and about 171 dB at 2 De_eff (14 m), De_eff = 7.06 m (Kellison & Casiano 2025). B23 equivalent single-nozzle diameter = 1.30 m x sqrt(33) = 7.47 m (Inference), so 80 / 100 / 160 m = 10.7 / 13.4 / 21.4 De: beyond the measured 2-4 De, so the anchor is extrapolated outward.

- Lower bound: spherical decay from the 4-De datum, no power scaling. Upper bound: cylindrical decay from the 2-De datum plus power scaling. Power scaling = B23 sound power (eta 0.35 %, Sprucc's F and U: 207.4 dB case A, 206.9 dB case B) minus SLS measured 202.4 dB, minus 20 log(De ratio): +4.5 dB (A) / +4.0 dB (B).
- Cross-check: Kellison & Casiano's own far-field extrapolation to 4 De gives 166 dB (about 3 dB above data), so the method is good to a few dB on SLS.

| Camera range | in De | OASPLmax bounded range, case A (dB) | case B (dB) | rms pressure, case A (Pa) |
|---|---|---|---|---|
| 80 m | 10.7 | 154.4 to 168.2 | 154.4 to 167.7 | 1050 to 5141 |
| 100 m | 13.4 | 152.5 to 167.2 | 152.5 to 166.7 | 843 to 4582 |
| 160 m | 21.4 | 148.4 to 165.2 | 148.4 to 164.7 | 526 to 3639 |

Label: "anchored to measured near-pad data from SLS Artemis I (Mobile Launcher tower), not modeled." Caveats: (1) SLS is solid + hydrogen with a different plume, a 105 m tower and the ML deck close by; the tower-back sensors read about 10 dB below tower-front at 10 De, so structure and shielding matter. (2) The Pad 2 camera is 20-35 m below the booster base and its position relative to the two trench exits is a GAP. (3) The water deluge (three systems) and its damping are unknown. (4) Nothing here gives a peak overpressure: a near-field crest factor was Not found, and at rms levels of several kPa the waveform is shock-laden. **No peak overpressure and no TNT equivalent is given at the camera.** The measured SLS data cannot be used for a blast-equivalent claim.

## 7. Far-field table (valid at 500 m = model edge, 1 km, 5 km)

Method: OAPWL = 10 log(eta x 0.5 F U / 1 pW); Lp = OAPWL - 10 log(4 pi r^2) + DI + ground + installation + ISO 9613-1 absorption + refraction bound; peak = rms + crest factor; equivalent charge from Kinney-Graham on the peak, ground burst = free-air / 1.8. Inputs (Sprucc): 33 engines, F per engine 2.746 MN (A) or 2.452 MN (B), throttle 0.9-1.0, U = 3207 / 3432 / 3432 m/s. Scenario knobs (Inference): eta 0.2 / 0.35 / 1 %; DI 0 / 2.5 / 5 dB (the camera is about broadside to the trench axis, per Sprucc; DI lowered from 5 dB for that reason); ground +3 / +6 / +6; installation (deflector, deluge) -6 / -3 / 0; crest 10 / 15 / 20 dB. "Equivalent charge" means a charge giving the same peak overpressure at this distance, NOT energy released: a blast is one short positive pulse; this is a continuous roar of tens of seconds.

**Case A: 280 tf per engine (SpaceX X post, Aug 2024)**

| Range | Scenario | OASPL (dB) | Peak overpressure (Pa / psf) | Ground-level TNT, same peak overpressure (kg) | Flags |
|---|---|---|---|---|---|
| 500 m | low | 136.2 | 408 / 8.52 | 7.9 | MODEL EDGE |
| 500 m | central | 147.9 | 2,785 / 58.17 | 2,400 | MODEL EDGE |
| 500 m | high | 157.9 | 15,772 / 329.4 | 180,000 | MODEL EDGE; EXCEEDS measured-launch envelope (152.8 dB): unphysical? |
| 1 km | low | 130.2 | 204 / 4.26 | 7.9 |  |
| 1 km | central | 141.8 | 1,391 / 29.06 | 2,500 |  |
| 1 km | high | 151.9 | 7,879 / 164.55 | 320,000 | EXCEEDS measured-launch envelope (146.8 dB): unphysical? |
| 5 km | low | 113.9 | 31.5 / 0.66 | 3.6 |  |
| 5 km | central | 126.7 | 244 / 5.09 | 1,700 |  |
| 5 km | high | 138.9 | 1,759 / 36.73 | 620,000 | EXCEEDS measured-launch envelope (132.8 dB): unphysical? |

**Case B: 250 tf per engine (spacex.com)**

| Range | Scenario | OASPL (dB) | Peak overpressure (Pa / psf) | Ground-level TNT, same peak overpressure (kg) | Flags |
|---|---|---|---|---|---|
| 500 m | low | 135.7 | 386 / 8.05 | 6.7 | MODEL EDGE |
| 500 m | central | 147.4 | 2,632 / 54.97 | 2,000 | MODEL EDGE |
| 500 m | high | 157.4 | 14,903 / 311.26 | 160,000 | MODEL EDGE; EXCEEDS measured-launch envelope (152.4 dB): unphysical? |
| 1 km | low | 129.7 | 193 / 4.02 | 6.7 |  |
| 1 km | central | 141.4 | 1,315 / 27.46 | 2,100 |  |
| 1 km | high | 151.4 | 7,445 / 155.49 | 270,000 | EXCEEDS measured-launch envelope (146.3 dB): unphysical? |
| 5 km | low | 113.5 | 29.8 / 0.62 | 3.1 |  |
| 5 km | central | 126.2 | 230 / 4.81 | 1,400 |  |
| 5 km | high | 138.4 | 1,662 / 34.71 | 520,000 | EXCEEDS measured-launch envelope (132.4 dB): unphysical? |

Reading it: the central row is the best estimate; low and high are stacked extremes and are not probabilities. A change of 5 dB in level changes the charge by about a factor of 6 (charge scales roughly as (peak pressure x distance)^3). At 500 m the central scaled distance is Z of about 31-33 m/kg^(1/3); the Kinney-Graham curve is an empirical fit whose validity at these long scaled distances was not checked, and a compact-source model is questionable at 67 De. The launch-envelope check at 500 m extends the Gee equation below its measured range (1 km), so treat that flag as indicative. Measured Starship launch levels for reference: 145.7 dB (1 km), 131.5 dB (5 km); the Gee equation envelope for each case is in the sidecar.

## 8. Fixes for the SYN

1. State the camera result as "beyond far-field model range"; do not publish any TNT or peak-overpressure figure for the camera position.
2. If a near-field number is used, cite it only as "bounded 148 to 168 dB (about 152 to 167 dB at 100 m), anchored to SLS Artemis I Mobile Launcher measurements, not modeled", with the 100 m camera distance marked Inference.
3. Show both thrust cases (280 tf and 250 tf) side by side; no winner.
4. Label every equivalent-charge value "a charge giving the same peak overpressure at this distance, not energy released", and never state it as the booster's energy.
5. Do not publish the "high" scenario as a result; it is above measured launch levels.
6. State that no Starship static-fire acoustic measurement was found; all anchors are launches.
7. Keep the test time as "about 4:25 PM ET Dec 11 (NASASpaceflight live post)", Sourced unverified. SpaceX's own post gives no date.
8. Keep the crest factor, installation loss and directivity as labeled assumptions.

## 9. Files

- Model: /workspace/b23-static-fire-acoustics/b23_acoustics_model_v2.py (v1: b23_acoustics_model.py)
- Sidecar: /workspace/b23-static-fire-acoustics/B23-ACOU-1214_sidecar_v2.json (far-field sweep 500 m-15 km, near-field range, azimuth bounds)
- Raw records: /workspace/b23-static-fire-acoustics/raw/
- Sprucc inputs: /workspace/b23-static-fire/sprucc_inputs.json
