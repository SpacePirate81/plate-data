# plate-data

Geometry-only data layers for plates. The drawing law is [AGENTS.md](AGENTS.md) and [docs/data-layer-handoff-spec-v1.md](docs/data-layer-handoff-spec-v1.md). This public repository is the full tree. Nothing is held back.

A worker draws only from a work-order JSON file, then runs the self-checks. Accepting a job (Grok², a PRT packet ID, and the approved numbers) is the worker's duty under `AGENTS.md`. This scaffold does not accept a work order. `plates/EXAMPLE-IMG-0000/` is fake test data with made-up numbers.

## Renderer

From the repo root, with Pillow installed:

```bash
pip install pillow
PYTHONPATH=src python -m plate_data render path/to/work-order.json
```

Files land in `plates/<CONTROL>/out/`:

- `<CONTROL>_track.svg` and `.png`
- `<CONTROL>_projected.svg` and `.png` (the projected dotted line)
- `<CONTROL>_points.svg` and `.png`
- `<CONTROL>_axes.svg` and `.png`
- `<CONTROL>_basemap.svg` and `.png`
- `anchors.json`
- `sidecar.json`

Only the families named in the order are drawn. A revision is a new file: `<CONTROL>_track-r2`. The first issue has no `-r1`. If any of those filenames already exists, the renderer stops and does not overwrite it.

The canvas is 3840×2160 when the aspect is blank or `16:9`, and 2160×3840 when the aspect is `9:16` with a one-line reason. At 3840 wide the stroke defaults are track 6 px, dotted line 4 px (dash 16 / gap 12), points 18 px diameter, and axes 2 px. At 2160 wide the standing set is track 4 px, dotted line 3 px (dash 10 / gap 8), points 12 px, and axes 2 px. A 9:16 order uses that set unless it cites per-plate overrides. Any other width needs a stroke override for each stroked family, or the renderer stops. Hexes come from the order. There is no default color.

Map plates are Web Mercator (EPSG:3857) on one shared bbox. The sidecar records meters per pixel and nautical miles per pixel at the given center latitude. Orbital and trajectory plates need frame, view angle (`azimuth_deg` and `elevation_deg`), epoch, units, and a window. The renderer stops if any of those, or the canvas, a hex, or a geometry method, is missing.

## Checks

```bash
PYTHONPATH=src python -m plate_data check path/to/work-order.json
```

The command prints one line per check, `pass` or `fail`, and exits 1 if any fail:

```
  sidecar exact: pass
  svg no text: pass
  png canvas + transparent: pass
  canvas matches aspect: pass
  anchors within 1 px: pass
  filename new: pass
```

A stop (missing input, bad JSON, filename already used) exits 2 and prints `STOP:` on stderr.

## Tests

```bash
pip install pytest pillow
PYTHONPATH=src python3 -m pytest
```

## Example

`plates/EXAMPLE-IMG-0000/fixture.json` is the fake example. Its output is already in `out/`, so rendering it again in this repo stops. The tests render that fixture into a temporary directory.

`LOG.md` is the lead's log. The first line is the column format from `AGENTS.md` section 8. Workers do not append. No work order is logged.
