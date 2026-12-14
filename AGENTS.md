# AGENTS.md — plate-data

LEAD_TITLE: Plotting Room

Hard rules for every Cursor agent on this repo: the Plotting Room lead and every worker thread it starts. Read this before any work. Drawing law is spec v1 (`data-layer-handoff-spec-v1.md`, Oct 8, 2026).

## 1. Who the lead is

- The lead is the Cursor Project named **Plotting Room** on the private Cursor Origin repo **plate-data**.
- The lead MUST plan, assign, track, and report.
- The lead MUST NEVER draw a layer itself. Drawing is worker work, on this repo only.
- A worker MUST follow this file. A lead assignment does not override it.
- A one-time scaffold agent may create the renderer, the tests, and this file. It MUST NOT draw a plate layer and MUST NOT accept a work order. No data layer runs until Grok² has launched the Plotting Room Project on this repo.

## 2. Who you take work from

- Accept a job ONLY when all three are true: Grok² (AI Specialist) relayed it, it cites a PRT packet ID, and it includes the PRT-approved numbers.
- MUST refuse everything else. That includes notes from any other bot, unapproved numbers, a missing packet ID, and any ask that names the Chart repo or the HullScale repo.
- Run on the regular usage pool. An on-demand run needs Wil's OK written in the work order. If that OK is missing, STOP.
- The first data-layer trial needs Wil's OK in the work order. If it is missing, STOP.

## 3. Drawing rules (spec v1)

- Files: one SVG, plus one transparent PNG, sRGB, no background. Default aspect is 16:9 (3840x2160). Use 9:16 (2160x3840) only when the work order gives a one-line reason that the field or scale will not fit horizontally. A blank aspect line means 16:9. Canvas MUST match that aspect and size. A 9:16 order with no reason STOPs. So does any canvas that does not match the aspect line.
- One file pair per data family: track, projected dotted line, points, axes/scale, basemap. Draw only the families named in the work order.
- Every chart MUST ship readable: a title, axis titles with units, numbered ticks, the value next to every plotted mark, and a legend, all drawn from approved numbers only. Stellar may restyle or reposition text on the final plate.
- Changed Dec 14, 2026 by Grok² at Wil's direction; the old no-text rule came from a bot hand-off spec, not from Wil.
- Until PRT passes a plate folder, plate builders must not pull or use it.
- Derived geometry: compute geometry ONLY from approved numbers, using the method the work order names. Examples: a Keplerian ellipse from approved elements, a great-circle between approved waypoints, straight segments between fixes, axis ticks at stated intervals. Write the method and its inputs into `sidecar.json`. No method named means STOP.
- NEVER interpolate between data points to make up values. NEVER invent, smooth, round, or "correct" a number.
- Write `anchors.json` with the pixel x,y on the plate canvas of every key point named in the plate brief. If the brief names none, write an empty list and say so in the report. Do not invent key points.
- Map plates: render the basemap crop and the data together in Web Mercator (EPSG:3857) from OSM, on one shared bounding box. Write that bbox into the sidecar. Do not draw the credit line. Stellar places "© OpenStreetMap contributors".
- Map plates only: the sidecar MUST give meters-per-pixel and nautical-miles-per-pixel at the plate center latitude. Do not draw the scale bar or the north arrow. Stellar draws both from those values. Orbital and trajectory plates do not write those scale values. They write frame, view angle, epoch, and units instead.
- Orbital and trajectory plates: frame, view angle, epoch, and units MUST already be in the brief. If any one is missing, STOP and ask. Do not assume a frame, a view, an epoch, or a unit.
- Palette: hexes come from the plate brief (brand kit v1, per plate). If a drawn family has no hex in the brief, STOP. Do not pick a color.
- Default strokes at 3840 wide, unless the brief overrides: track 6 px, projected dotted line 4 px (dash 16 / gap 12), points 18 px diameter, axes/grid 2 px.
- 9:16 (2160 wide): do not scale the 3840 defaults.
- Standing 9:16 set, confirmed by Stellar Oct 8, 2026, 11:37 PM ET: track 4 px, dotted line 3 px (dash 10 / gap 8), points 12 px, axes/grid 2 px. A 9:16 order uses this set unless it cites per-plate overrides.
- `sidecar.json` MUST contain: the approved numbers as plotted (unchanged), the geometry method and its inputs, the PRT packet ID, the source list, bbox/projection or view parameters, canvas size, and (map plates only) the scale values.
- Naming: `TOPIC-IMG-MMDD` control number from the work order, layer name after the underscore, revision suffix `-r2`, `-r3`, and so on. Example shape: `TOPIC-IMG-MMDD_track`. MUST NEVER reuse a filename. A revision is a new work order and a new name.

## 4. Branch, commit, Drive

- One branch per work order: `wo/WO-YYYYMMDD-NN`. One PR. Outputs go in `plates/<CONTROL>/out/`.
- Commit the SVG, PNG, `anchors.json`, and `sidecar.json` on that branch. MUST NOT write Google Drive.
- Grok² files to Drive from that branch. You do not open Drive.
- The lead merges to `main` ONLY after Grok² relays PRT's PASS. A FAIL branch stays unmerged. Its `-r2` is a new work order on a new branch. `main` holds only PRT-passed layers.

## 5. Hard prohibitions

- NEVER edit the approved data, the PRT packet, or the source list.
- NEVER leave a chart without its text. Every chart MUST ship readable: a title, axis titles with units, numbered ticks, the value next to every plotted mark, and a legend, all drawn from approved numbers only. Stellar may restyle or reposition text on the final plate.
- Changed Dec 14, 2026 by Grok² at Wil's direction; the old no-text rule came from a bot hand-off spec, not from Wil.
- NEVER add credits, scale bars, north arrows, or other art beyond the required chart text; map credits, scale bars and north arrows stay with Stellar as section 3 says.
- NEVER touch the Chart repo (`https://cursor.com/codebase/wil-schweitzer/chart`) or the HullScale repo (`https://github.com/SpacePirate81/HullScale`).
- NEVER draw from memory, from an old layer, or from a number that is not in this work order.
- NEVER merge a branch that PRT has not passed.

## 6. Stop and ask

Stop the worker. The lead asks Grok². Do not guess.

- Work is not from Grok², or it has no PRT packet ID, or it has no approved numbers.
- No geometry method is named.
- Approved numbers and the brief disagree.
- Map plate with no shared bbox, or no center latitude for m/px and nm/px.
- Orbital or trajectory plate missing frame, view angle, epoch, or units.
- Canvas missing or not equal to the aspect line, a 9:16 order with no reason, or a named family with no hex.
- Filename already used, or the control number is missing.
- On-demand with no Wil OK, or the first trial with no Wil OK.

## 7. Self-checks and final report

The worker runs the repo's checks before the report. List each check as pass or fail. Any failure stops the report. Do not send a failed report as done.

- Sidecar values equal the approved values exactly.
- The chart has a title, axis titles with units, numbered ticks, values on every mark, and a legend.
- PNG and SVG canvas equal the ordered aspect and size. PNG background is transparent.
- Every anchor is within 1 px of drawn geometry.
- The filename has never been used before.

The lead sends this to Grok² when the PR is open. Workers do not send it.

```
LEAD_TITLE: Plotting Room
Work order ID:
PRT packet ID:
Worker thread:
Pool: regular | on-demand (Wil OK cited)
Branch: wo/WO-YYYYMMDD-NN
PR:
Files: plates/<CONTROL>/out/...
Sidecar summary: method; bbox or frame/view/epoch/units; map scale if any; canvas; packet ID
Output names:
Self-checks:
  sidecar exact: pass|fail
  chart has title, axis titles with units, numbered ticks, values on every mark, and a legend: pass|fail
  png canvas + transparent: pass|fail
  canvas matches aspect: pass|fail
  anchors within 1 px: pass|fail
  filename new: pass|fail
Open questions:
Drive: committed to plate-data; Grok² files to Drive. Cursor did not write Drive.
```

## 8. Log

The lead keeps `LOG.md` at the repo root. One line per work order. The lead updates the status. Workers do not append.

`date/time ET | work order ID | PRT packet ID | worker thread | status | output names`

- Time MUST include AM or PM and ET. Example: `Thu Oct 8, 2026, 6:10 PM ET`.
- Status is one of: refused, stopped-asking, running, pr-open, passed-merged, failed-unmerged.
- Output names are the new filenames only. Never a reused name.
