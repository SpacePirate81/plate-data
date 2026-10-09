"""The renderer stops instead of guessing a missing input."""

import copy

import pytest

from plate_data.errors import PlateError
from plate_data.names import layer_basename
from plate_data.validate import validate
from tests.helpers import cloned, map_order, orbit_order


def test_blank_aspect_means_16_9():
    order = map_order()
    del order["aspect"]
    loaded = validate(order)
    assert loaded.aspect == "16:9"
    assert (loaded.width, loaded.height) == (3840, 2160)


def test_missing_canvas():
    order = map_order()
    del order["canvas"]
    with pytest.raises(PlateError, match="canvas is missing"):
        validate(order)


def test_canvas_must_match_aspect():
    order = map_order()
    order["canvas"] = {"width": 1920, "height": 1080}
    with pytest.raises(PlateError, match="aspect 16:9 requires 3840x2160"):
        validate(order)


def test_9_16_without_reason():
    order = map_order()
    order["aspect"] = "9:16"
    order["canvas"] = {"width": 2160, "height": 3840}
    with pytest.raises(PlateError, match="no one-line reason"):
        validate(order)


def test_9_16_reason_must_be_one_line():
    order = map_order()
    order["aspect"] = "9:16"
    order["aspect_reason"] = "too wide\nand more"
    order["canvas"] = {"width": 2160, "height": 3840}
    order["strokes"] = {"track": {"width": 7}}
    with pytest.raises(PlateError, match="one line"):
        validate(order)


def test_missing_hex_does_not_pick_a_color():
    order = map_order()
    order["hexes"] = {}
    with pytest.raises(PlateError, match="no hex"):
        validate(order)


def test_short_hex_is_rejected():
    order = map_order()
    order["hexes"] = {"track": "#fff"}
    with pytest.raises(PlateError, match="does not pick a color"):
        validate(order)


def test_missing_geometry_method():
    order = map_order()
    order["geometry"] = {"track": {"inputs": {"fixes": []}}}
    with pytest.raises(PlateError, match="no geometry method"):
        validate(order)


def test_map_missing_bbox():
    order = map_order()
    del order["map"]["bbox"]
    with pytest.raises(PlateError, match="shared bbox"):
        validate(order)


def test_map_missing_center_latitude():
    order = map_order()
    del order["map"]["center_latitude"]
    with pytest.raises(PlateError, match="center latitude"):
        validate(order)


def test_center_latitude_outside_bbox():
    order = map_order()
    order["map"]["center_latitude"] = 40
    with pytest.raises(PlateError, match="outside the shared bbox"):
        validate(order)


def test_approved_bbox_disagreement():
    order = map_order()
    order["approved_values"] = {"bbox": [0, 0, 2, 2]}
    with pytest.raises(PlateError, match="disagree"):
        validate(order)


def test_other_projection_stops():
    order = map_order()
    order["map"]["projection"] = "EPSG:4326"
    with pytest.raises(PlateError, match="EPSG:3857"):
        validate(order)


def test_orbital_missing_pieces():
    for field, pattern in (
        ("frame", "missing frame"),
        ("epoch", "missing epoch"),
        ("units", "missing units"),
        ("view_angle", "view angle"),
        ("window", "window"),
    ):
        order = orbit_order()
        del order[field]
        with pytest.raises(PlateError, match=pattern):
            validate(order)


def test_view_angle_phrase_is_not_assumed():
    order = orbit_order()
    order["view_angle"] = "north ecliptic pole"
    with pytest.raises(PlateError, match="will not assume a view"):
        validate(order)


def test_9_16_standing_stroke_set_without_override():
    order = map_order()
    order["aspect"] = "9:16"
    order["aspect_reason"] = "The fake field does not fit horizontally."
    order["canvas"] = {"width": 2160, "height": 3840}
    order["families"] = ["track", "projected", "points", "axes"]
    order["hexes"] = {
        "track": "#112233",
        "projected": "#445566",
        "points": "#778899",
        "axes": "#AABBCC",
    }
    order["geometry"] = {
        "track": {
            "method": "mercator_straight_segments",
            "inputs": {
                "fixes": [
                    {"lon": 0.2, "lat": 0.2},
                    {"lon": 0.8, "lat": 0.8},
                ]
            },
        },
        "projected": {
            "method": "mercator_straight_segments",
            "inputs": {
                "fixes": [
                    {"lon": 0.2, "lat": 0.3},
                    {"lon": 0.7, "lat": 0.9},
                ]
            },
        },
        "points": {
            "method": "mercator_points",
            "inputs": {"points": [{"lon": 0.4, "lat": 0.4}]},
        },
        "axes": {
            "method": "axis_grid",
            "inputs": {
                "lon_interval_deg": 1,
                "lat_interval_deg": 1,
                "lon_min": 0,
                "lon_max": 1,
                "lat_min": 0,
                "lat_max": 1,
            },
        },
    }
    loaded = validate(order)
    assert loaded.strokes["track"] == {"width": 4}
    assert loaded.strokes["projected"] == {"width": 3, "dash": 10, "gap": 8}
    assert loaded.strokes["points"] == {"diameter": 12}
    assert loaded.strokes["axes"] == {"width": 2}
    assert set(loaded.stroke_source.values()) == {"default"}


def test_9_16_does_not_apply_pending_standing_set():
    order = map_order()
    order["aspect"] = "9:16"
    order["aspect_reason"] = "The fake field does not fit horizontally."
    order["canvas"] = {"width": 2160, "height": 3840}
    order["strokes"] = {"track": {"width": 7}}
    loaded = validate(order)
    assert loaded.strokes["track"]["width"] == 7
    assert loaded.stroke_source["track"] == "override"


def test_3840_defaults_and_optional_override():
    loaded = validate(map_order())
    assert loaded.strokes["track"] == {"width": 6}
    assert loaded.stroke_source["track"] == "default"
    order = map_order()
    order["strokes"] = {"track": {"width": 9}}
    loaded = validate(order)
    assert loaded.strokes["track"]["width"] == 9
    assert loaded.stroke_source["track"] == "override"


def test_missing_packet_sources_approved_and_control():
    for key, pattern in (
        ("prt_packet_id", "PRT packet ID"),
        ("sources", "source list"),
        ("approved_values", "approved values"),
        ("control", "control number"),
    ):
        order = map_order()
        del order[key]
        with pytest.raises(PlateError, match=pattern):
            validate(order)


def test_revision_suffix_starts_at_r2():
    order = map_order()
    order["revision"] = 1
    with pytest.raises(PlateError, match="-r2"):
        validate(order)
    assert layer_basename("SAMPLE-IMG-0001", "track", None, "svg") == "SAMPLE-IMG-0001_track.svg"
    assert layer_basename("SAMPLE-IMG-0001", "track", 2, "png") == "SAMPLE-IMG-0001_track-r2.png"


def test_eccentricity_of_one_is_not_an_ellipse():
    order = orbit_order()
    order["geometry"]["track"]["inputs"]["e"] = 1
    with pytest.raises(PlateError, match="eccentricity"):
        validate(order)


def test_aliases_normalize():
    order = map_order()
    order["families"] = ["projected dotted line"]
    order["hexes"] = {"projected dotted line": "#445566"}
    order["geometry"] = {
        "projected dotted line": {
            "method": "mercator_straight_segments",
            "inputs": {
                "fixes": [
                    {"lon": 0.1, "lat": 0.1},
                    {"lon": 0.2, "lat": 0.2},
                ]
            },
        }
    }
    loaded = validate(order)
    assert loaded.families == ["projected"]
    assert loaded.hexes["projected"] == "#445566"


def test_validate_does_not_mutate_approved_values():
    order = map_order()
    original = copy.deepcopy(order["approved_values"])
    validate(order)
    assert order["approved_values"] == original
    assert cloned(order)["approved_values"] == original
