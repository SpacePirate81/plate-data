# B23-REV-1214_SPRUCC Step 3 inputs camera distance and booster mechanics

Sprucc, PRT 2.0 Step 3 (aerospace hardware and infrastructure). Filed Dec 14, 2026 (ET), at Wil's request of 8:57 AM ET relayed by Soren. This is Sprucc's first part of the B23 job: the Step 3 inputs (camera distance and booster mechanics) that fed Elara's acoustics work and Soren's SYN. It is an inputs record, not a new review.

Purpose: put Sprucc's camera-distance solve and booster inputs on the record in the Sprucc folder, with sources, labels and one correction note.

Status: provisional. Almost every geometry and hardware value here is an inference from the video or a published figure, not a measurement of the test. Non-primary sources are marked \*. Topic code B23 is provisional: per B23-SYN-1214 it is not on Chief of Staff's CODES-PRO list.

Box source: /workspace/b23-static-fire/sprucc_inputs.json plus the frames in that folder.

## Source

- SpaceX post: [SpaceX on X, Dec 12, 2026](https://x.com/SpaceX/status/2131794819584491979), "Full-duration static fire with Super Heavy Booster 23 in advance of Flight 16," posted Dec 12, 2026. The clip used is the second video in the post: 21.4 s, 3840 x 2160 (4K), 23.976 fps.
- Test date and place: about Dec 11, 2026, 4:25 PM ET (21:25 UTC), Starbase Pad 2. Sources: NSF\* and starshipdesk\*. SpaceX's post gives no test date, and no primary source for the date was found.

## Frames filed with this record

- [B23-IMG-1214_SPRUCC stack frame t0.2 before ignition.png](https://drive.google.com/file/d/13YYuPULrPFLyehkxFkXVkHWf_UfOsT6Y/view): full stack on the OLM before ignition, tower left of the booster. This is the frame the camera-distance solve works from.
- [B23-IMG-1214-2_SPRUCC ignition frame t1.17.png](https://drive.google.com/file/d/1EtxtjhZnI23Tp03DBVZcrbk4TK1LpIg_/view): ignition, steam starting to come out of the trench on both sides.
- [B23-IMG-1214-3_SPRUCC peak plume frame t3.30.png](https://drive.google.com/file/d/1mTAaY5hGhG0JYm3E6dj4--9_jZ6bhZrj/view): peak plume, steam and flame spreading left and right from the base.

Other frames kept on the box only: frame_t1.50.png, frame_t10.0.png, frame_shutdown_t16.2.png, contact.jpg.

## Camera-distance solve (all Inference)

- Distance from the booster: about 100 m, range 80 to 160 m.
- Bearing from the OLM: about 204 degrees (195 to 215 degrees). The camera sits roughly south-southwest of the pad.
- Camera position (central): about 25.99590 N, 97.15845 W.
- Lens: about 75 to 95 degrees horizontal field of view, tilted up 24 to 31 degrees.
- Height: the booster base sits about 20 to 35 m above the camera.
- Method: pinhole solve on the 9 m booster diameter and the 72 to 72.3 m booster height, cross-checked against the tower. Measured on the frame: booster width about 170 px at image row y = 1450 and about 143 px at y = 630; tower top at y about 211.
- OLM coordinates: 25.99673, -97.15809 (OpenStreetMap\*). Orbitcodex\* puts the OLM at 25.996603, -97.158251, about 20 m away. No SpaceX or FAA coordinate was found.
- Bearing basis: Tower B lies about 36 m north of the OLM (OSM\*) and appears left of and behind the booster; the sun (azimuth 226 degrees, elevation 24 degrees) lights the booster from the camera's rear-left.
- Deflector exit positions: GAP. Pad 2 has a split deflector with two trench exits (NSF\*), and the exit positions are not published. Steam leaving left and right in the frame suggests the trench axis runs roughly broadside to the camera (Inference).
- Audio: the audio is not synced to the picture, so sound delay cannot be used to check the distance.

## Booster mechanics

- Engines: 33 sea-level Raptors fired. Sources: NSF\*, shattered\*, starshipdesk\*; Wil confirmed on Dec 14 that all 33 fired. SpaceX's post says only "full-duration." The engine bay is hidden by the OLM and steam, so the count cannot be read off the video.
- Engine version: Raptor 3 is an Inference from V3; the three grid fins on the booster support the V3 identification.
- Thrust: 280 tf (2.746 MN) per engine at sea level, Isp 350 s, from SpaceX's X post 1819772716339339664 (Aug 2024, primary).
- **CONFLICT — OPEN** (thrust): spacex.com lists 8,240 tf total for Super Heavy and 250 tf per engine, against 33 x 280 = 9,240 tf (90.6 MN) from the X post. Both sides are stated; no winner is picked.
- Throttle: GAP. No SpaceX statement on static-fire throttle. 0.9 to 1.0 is used as an Inference.
- Burn: about 15 s of visible flame (13 to 17 s), from about 1.15 s to about 16.15 s in the clip, with no cuts detected. Assumes the clip is real-time and untrimmed (Inference).
- Effective exhaust velocity: c = 3,432 m/s (350 s x 9.80665). Low case 3,207 m/s, which uses 327 s (Inference, in case 350 s is not the true sea-level Isp). This is a derived effective velocity, not a measured nozzle-exit gas velocity.
- Mass flow: about 800 kg/s per engine and about 26,400 kg/s total (central: 280 tf, 350 s).
- Jet power: about 156 GW (central). Acoustic power: 0.31 / 0.78 / 1.56 GW, from jet power times an assumed acoustic efficiency (Elara's scenario values, Inference).
- Chamber pressure: 350 bar (Musk, May 2023, a test value) versus 253 bar in FAA Appendix G for an early Raptor. These are two engine generations and different kinds of figure, not a conflict. The operating chamber pressure for the B23 test is a GAP.
- Nozzle exit diameter: 1.30 +/- 0.05 m. The 1.301 m figure is FAA Appendix G for an earlier Raptor; spacex.com lists 1.3 m. A Raptor 3 exit diameter is a GAP; the +/- 0.05 m band is an Inference.
- Pad 2 deluge (NSF\*): three water systems pressurized with gas from LN2. The ridge-cap manifold ruptured Dec 5 and was repaired by Dec 10. How the deluge ran during this test, and how much it damped the noise, is not published.
- Weather at test time, KBRO (NOAA): about 24 degrees C, 52 to 53 percent humidity, about 1017 hPa, clear, wind from 140 degrees at 16 to 18 kt, gusting to 26. KBRO is about 30 km west of the pad, so treating it as pad weather is an Inference.

## Correction note: the "high" mass flow in sprucc_inputs.json

Soren's SYN (finding m7) notes that the "high" total mass flow in my inputs file, 28,257 kg/s, is the 280 tf thrust divided by the low exit velocity, 3,207 m/s, while the "high" exit velocity in the same file is 3,432 m/s. That is right. 28,257 kg/s is a bounding pairing (full 280 tf thrust with the lower Isp), not a consistent case. It feeds no charted number: the acoustic model uses thrust and exit velocity, not mass flow, and the SYN's chart list bars mass flow as a plate value.

Consistent values computed from thrust / c (mass flow = thrust / c, total x 33):

- 280 tf, c 3,432 m/s (350 s): 800 kg/s per engine, 26,401 kg/s total (the file's central 26,400 kg/s). Jet power about 155.5 GW.
- 250 tf, c 3,432 m/s (350 s): 714 kg/s per engine, 23,575 kg/s total (the file's low 23,571 kg/s).
- 280 tf, c 3,207 m/s (327 s): 856 kg/s per engine, 28,258 kg/s total. This is the file's "high" 28,257 kg/s. It is consistent only as a 280 tf / 327 s pairing.
- 250 tf, c 3,207 m/s (327 s): 765 kg/s per engine, 25,233 kg/s total.

## Camera-spot figure given to Wil on Dec 14

On Dec 14 Wil asked what the camera itself was feeling, at about 100 m. Sprucc's answer: about 160 dB, roughly 2 kPa (0.3 psi) of pressure at the camera.

- This is Sprucc's estimate, not PRT-checked.
- It is taken from the middle of Elara's 152 to 167 dB near-field range at 100 m, which is anchored to SLS Artemis I tower data and carries low confidence. Elara's band is an rms 1-second level, not a peak.
- Check: 160 dB re 20 micropascals is about 2,000 Pa rms, about 0.29 psi.
- No TNT or yield figure is included here.

## Links

- SYN: [B23-SYN-1214_b23 static fire pressure wave](https://docs.google.com/document/d/1GrxqrY5Sl-DlA7oYXK5KvkpWv5CcM7omoMdE-G4mEM0/edit)
- Elara's Step 2 REVIEW: [B23-ACOU-1214_ELARA_static-fire-acoustics](https://docs.google.com/document/d/1wdFb-oXsJ-7Fi__0QgZ73qdbmBKqJXS3CAYTB5ekOa0/edit)
