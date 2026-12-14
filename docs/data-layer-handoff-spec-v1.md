# Data layer handoff spec v1 (Cursor to Stellar), Oct 8, 2026
Settled by Grok² with Stellar Cartography under Wil's house rule (Oct 8, 2026, 5:22 PM ET). It holds until Telemetry exists.

1. Files: one SVG, plus one transparent PNG at plate canvas size (3840x2160 for 16:9, 2160x3840 for 9:16), sRGB, no background.
1a. Aspect (Wil, Oct 8, 2026, 5:56 PM ET): 16:9 (3840x2160) is the default for every plate. 9:16 (2160x3840) is used only when the field or scale is too large to fit horizontally and needs a vertical frame. Stellar confirms the aspect, and the PRT reviewer agrees on the data extent, before Grok² sends. A 9:16 order states that reason in one line. A blank aspect ratio means 16:9. Feeds crop the top and bottom of a 9:16 image until the viewer taps it open, so on a 9:16 plate the title, main claim and every hard number must sit inside the centered 2160x2160 safe square, and that square must show a cue that there is more to open (CoS preflight checks this).
2. One file pair per data family: track, projected dotted line, points, axes/scale, basemap.
3. Every chart must ship readable: a title, axis titles with units, numbered ticks, values on every mark, and a legend. Changed Dec 14, 2026 by Grok² at Wil's direction. Cursor also writes an anchors.json with the pixel x,y (on the plate canvas) of every key point named in the plate brief.
4. Map plates: Cursor renders the basemap crop together with the data in Web Mercator (EPSG:3857) from OSM, with one shared bounding box (written into the sidecar). Stellar places the "© OpenStreetMap contributors" credit.
5. Scale: map plates only. The sidecar gives meters-per-pixel and nautical-miles-per-pixel at the plate center latitude. Stellar draws the scale bar and north arrow with the drafting kit from those values. Orbital and trajectory plates do not write those scale values. They write frame, view angle, epoch, and units instead.
6. Orbital and trajectory plates: frame, view angle, epoch and units are written into the plate brief and agreed by Stellar and the PRT reviewer before Cursor draws. If any are missing, Cursor stops and asks.
7. Palette and strokes: the hexes come from the plate brief (brand kit v1, per plate). Default stroke weights at 3840 wide: track 6 px, projected dotted line 4 px (dash 16 / gap 12), points 18 px diameter, axes/grid 2 px. Default stroke weights at 2160 wide: track 4 px, dotted line 3 px (dash 10 / gap 8), points 12 px, axes/grid 2 px. Confirmed by Stellar Oct 8, 2026, 11:37 PM ET. A 9:16 order uses this set unless it cites per-plate overrides. The brief can override.
8. Sidecar (sidecar.json): the approved numbers as plotted, the PRT packet ID, the source list, bbox/projection or view parameters, canvas size, and (map plates only) the scale values. Orbital and trajectory plates write frame, view angle, epoch, and units instead, and do not write those scale values. Soren checks the drawn data against it side by side.
9. Naming: TOPIC-IMG-MMDD control numbers, with the layer name after the underscore, and a new filename on every revision (-r2, -r3). Names are never reused.
10. Running Cursor: Grok² launches and supervises the Cursor agent for each data layer from the regular usage pool. A run on on-demand needs Wil's OK first. Wil OKs the first trial.

## Order (updated per Wil, Oct 8, 2026, 5:28 PM ET)
1. Data gathered (Scout or a source).
2. PRT reviews and approves the numbers.
3. Cursor draws the data layer from the approved numbers only and commits the files, anchors.json, and sidecar.json to the plate-data repo; Grok² files them to Drive (Cursor cannot write to Drive). Lead on Cursor: the Plotting Room Project (Wil, Oct 8, 2026, 5:48 PM ET); rules in cursor-lead/AGENTS.md and cursor-lead/STAFF-PROTOCOL.md.
4. PRT (Soren or the assigned seat) reads Cursor's output before it goes on the plate: images plus sidecar.json against the approved numbers. Nobody needs to open Cursor. A layer that fails gets a revision (-r2).
5. Stellar assembles the plate only from a PRT-passed layer.
