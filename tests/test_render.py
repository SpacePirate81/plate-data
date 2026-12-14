"""End-to-end render of the fake example and the stop paths that write files."""

import json
from pathlib import Path

import pytest

from plate_data.checks import run_checks
from plate_data.errors import PlateError
from plate_data.project import fit_mercator
from plate_data.proof import composite_checkerboard
from plate_data.render import render
from plate_data.validate import validate
from tests.helpers import map_order, orbit_order, write_order

FIXTURE = Path(__file__).resolve().parents[1] / "plates" / "EXAMPLE-IMG-0000" / "fixture.json"


def test_fake_example_end_to_end(tmp_path: Path):
    written = render(FIXTURE, tmp_path)
    names = sorted(path.name for path in written)
    assert names == [
        "EXAMPLE-IMG-0000_axes.png",
        "EXAMPLE-IMG-0000_axes.svg",
        "EXAMPLE-IMG-0000_basemap.png",
        "EXAMPLE-IMG-0000_basemap.svg",
        "EXAMPLE-IMG-0000_points.png",
        "EXAMPLE-IMG-0000_points.svg",
        "EXAMPLE-IMG-0000_projected.png",
        "EXAMPLE-IMG-0000_projected.svg",
        "EXAMPLE-IMG-0000_track.png",
        "EXAMPLE-IMG-0000_track.svg",
        "anchors.json",
        "sidecar.json",
    ]
    out = tmp_path / "plates" / "EXAMPLE-IMG-0000" / "out"
    track = (out / "EXAMPLE-IMG-0000_track.svg").read_text(encoding="utf-8")
    projected = (out / "EXAMPLE-IMG-0000_projected.svg").read_text(encoding="utf-8")
    points = (out / "EXAMPLE-IMG-0000_points.svg").read_text(encoding="utf-8")
    axes = (out / "EXAMPLE-IMG-0000_axes.svg").read_text(encoding="utf-8")
    assert 'stroke="#D64545"' in track
    assert 'stroke-width="6"' in track
    assert "stroke-dasharray" not in track
    assert 'stroke-dasharray="16 12"' in projected
    assert 'stroke-width="4"' in projected
    assert 'r="9"' in points
    assert 'fill="#1F1A17"' in points
    assert 'stroke-width="2"' in axes
    assert "<text" not in track.lower()
    for path in out.glob("*.svg"):
        text = path.read_text(encoding="utf-8").lower()
        assert "<text" not in text
        assert "font" not in text

    order = json.loads(FIXTURE.read_text(encoding="utf-8"))
    sidecar = json.loads((out / "sidecar.json").read_text(encoding="utf-8"))
    assert sidecar["approved_values"] == order["approved_values"]
    assert sidecar["prt_packet_id"] == "PRT-FAKE-0000"
    assert sidecar["test_data"] is True
    assert sidecar["projection"] == "EPSG:3857"
    assert "meters_per_pixel" in sidecar
    assert "nautical_miles_per_pixel" in sidecar
    view = fit_mercator((10, 20, 14, 23), 21.5, 3840, 2160)
    assert sidecar["meters_per_pixel"] == pytest.approx(view.meters_per_pixel, rel=1e-12)
    assert sidecar["nautical_miles_per_pixel"] == pytest.approx(
        view.meters_per_pixel / 1852, rel=1e-12
    )
    assert sidecar["center_latitude"] == 21.5
    anchors = json.loads((out / "anchors.json").read_text(encoding="utf-8"))
    assert [item["name"] for item in anchors["anchors"]] == ["A", "B", "C", "D"]
    assert anchors["note"] is None
    assert anchors["test_data"] is True

    results = run_checks(FIXTURE, tmp_path)
    failed = [result for result in results if not result.ok]
    assert failed == [], "\n".join(result.line() for result in results)

    with pytest.raises(PlateError, match="filename already used"):
        render(FIXTURE, tmp_path)

    proof = composite_checkerboard(out, tmp_path / "proof.png")
    from PIL import Image

    image = Image.open(proof)
    # Letterboxed map: the plate's top-left pixel is checkerboard, not ink.
    plate_corner = image.getpixel((0, 160))
    assert plate_corner[3] == 255
    assert plate_corner[:3] in {(207, 207, 207), (244, 244, 244)}


def test_portrait_override_is_not_the_3840_default(tmp_path: Path):
    order = map_order()
    order["control"] = "PORTRAIT-IMG-0000"
    order["aspect"] = "9:16"
    order["aspect_reason"] = "The fake field does not fit horizontally."
    order["canvas"] = {"width": 2160, "height": 3840}
    order["strokes"] = {"track": {"width": 7}}
    order["key_points"] = []
    path = write_order(tmp_path, order)
    render(path, tmp_path)
    svg = (
        tmp_path / "plates" / "PORTRAIT-IMG-0000" / "out" / "PORTRAIT-IMG-0000_track.svg"
    ).read_text(encoding="utf-8")
    assert 'stroke-width="7"' in svg
    assert 'stroke-width="6"' not in svg
    assert 'stroke-width="4"' not in svg
    anchors = json.loads(
        (tmp_path / "plates" / "PORTRAIT-IMG-0000" / "out" / "anchors.json").read_text(
            encoding="utf-8"
        )
    )
    assert anchors["anchors"] == []
    assert anchors["note"] == "The plate brief names no key points."
    assert all(result.ok for result in run_checks(path, tmp_path))


def test_orbital_sidecar_has_frame_and_no_map_scale(tmp_path: Path):
    order = orbit_order()
    path = write_order(tmp_path, order)
    render(path, tmp_path)
    sidecar = json.loads(
        (tmp_path / "plates" / "ORBIT-IMG-0001" / "out" / "sidecar.json").read_text(
            encoding="utf-8"
        )
    )
    assert sidecar["frame"] == "ECI"
    assert sidecar["epoch"] == "2000-01-01T00:00:00Z"
    assert sidecar["units"] == "km"
    assert sidecar["view_angle"] == {"azimuth_deg": 0, "elevation_deg": 90}
    assert "meters_per_pixel" not in sidecar
    assert "nautical_miles_per_pixel" not in sidecar
    assert "bbox" not in sidecar
    assert all(result.ok for result in run_checks(path, tmp_path))


def test_osm_failure_does_not_invent_a_basemap(tmp_path: Path, monkeypatch):
    def boom(_bbox):
        raise PlateError(
            "STOP: OSM basemap request failed: offline. The renderer will not invent a basemap."
        )

    monkeypatch.setattr("plate_data.render.fetch_overpass", boom)
    order = map_order()
    order["families"] = ["basemap"]
    order["hexes"] = {"basemap": "#888888"}
    order["strokes"] = {"basemap": {"width": 2}}
    order["geometry"] = {"basemap": {"method": "osm_vector", "inputs": {}}}
    path = write_order(tmp_path, order)
    with pytest.raises(PlateError, match="will not invent a basemap"):
        render(path, tmp_path)
    assert list(tmp_path.rglob("*.png")) == []
    validate(order)


def test_check_cli_lists_each_result(tmp_path: Path, capsys):
    from plate_data.cli import main

    written_order = write_order(tmp_path, map_order())
    assert main(["render", str(written_order), "--root", str(tmp_path)]) == 0
    assert main(["check", str(written_order), "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    for line in (
        "sidecar exact: pass",
        "svg no text: pass",
        "png canvas + transparent: pass",
        "canvas matches aspect: pass",
        "anchors within 1 px: pass",
        "filename new: pass",
    ):
        assert line in output
    sidecar_path = tmp_path / "plates" / "SAMPLE-IMG-0001" / "out" / "sidecar.json"
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    sidecar["approved_values"]["marker"] = 99
    sidecar_path.write_text(json.dumps(sidecar), encoding="utf-8")
    assert main(["check", str(written_order), "--root", str(tmp_path)]) == 1
    failed = capsys.readouterr().out
    assert "sidecar exact: fail" in failed
