# B23 static fire: pressure-wave calculations

This folder holds the code and inputs behind the B23 static-fire pressure-wave charts (B23-IMG-1214, C1 to C5).

- `model/`: the acoustics model (`b23_acoustics_model_v2.py` is the version used), Elara's written method, and the approved output numbers.
- `inputs/`: Sprucc's hardware inputs (engine count, thrust cases, exit velocity).
- `qc/`: the scripts that check the numbers.
- `sources/`: the KBRO weather sounding and the search records used.
- `charts/`: the scripts that draw the labeled charts from the approved numbers.

The far-field model is valid only at 500 m and beyond. There's no model number or TNT figure inside 500 m. Thrust is shown as two cases, 280 tf and 250 tf, with no winner picked. These are estimates, not measurements.

Not included: full copies of the published papers we cited, which are under copyright. They are Kellison & Casiano (2025) on near-field launch acoustics and Gee et al. (AAS 2025, p. 126).

The scripts use the file paths from the original work computer, so change the paths at the top of each script before running them.
