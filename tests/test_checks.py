"""Each self-check, including a case that fails."""

import copy
import json
from pathlib import Path

import pytest
from PIL import Image

from plate_data.checks import (
    check_anchors,
    check_canvas_aspect,
    check_png_canvas_transparent,
    check_sidecar_exact,
    check_svg_no_text,
    judge_filename_new,
    parse_svg_shapes,
)
from plate_data.output import srgb_icc
from plate_data.validate import validate
from tests.helpers import map_order, orbit_order

LINE = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
  <polyline points="0,0 100,0" fill="none" stroke="#ff0000" stroke-width="6"/>
</svg>
"""


def _sidecar_for(order_dict: dict) -> tuple[object, dict]:
    order = validate(order_dict)
    sidecar = {
        "approved_values": copy.deepcopy(order.approved_values),
        "prt_packet_id": order.packet_id,
        "sources": copy.deepcopy(order.sources),
        "geometry": {
            family: {
                "method": order.methods[family],
                "inputs": copy.deepcopy(order.inputs[family]),
            }
            for family in order.families
        },
    }
    if order.plate_kind == "map":
        sidecar["projection"] = "EPSG:3857"
        sidecar["meters_per_pixel"] = 10.0
        sidecar["nautical_miles_per_pixel"] = 10.0 / 1852
    else:
        sidecar["frame"] = order.frame
        sidecar["epoch"] = order.epoch
        sidecar["units"] = order.units
    return order, sidecar


def test_sidecar_exact_pass_and_fail():
    order, sidecar = _sidecar_for(map_order())
    assert check_sidecar_exact(order, sidecar).ok
    changed = copy.deepcopy(sidecar)
    changed["approved_values"]["marker"] = 2
    failed = check_sidecar_exact(order, changed)
    assert not failed.ok
    assert "approved_values" in failed.detail


def test_sidecar_rejects_int_rewritten_as_float():
    order, sidecar = _sidecar_for(map_order())
    changed = copy.deepcopy(sidecar)
    changed["approved_values"]["marker"] = 1.0
    failed = check_sidecar_exact(order, changed)
    assert not failed.ok


def test_sidecar_rejects_changed_geometry_input():
    order, sidecar = _sidecar_for(map_order())
    changed = copy.deepcopy(sidecar)
    changed["geometry"]["track"]["inputs"]["fixes"][0]["lon"] = 0.25
    failed = check_sidecar_exact(order, changed)
    assert not failed.ok
    assert "inputs" in failed.detail


def test_orbital_sidecar_must_not_carry_map_scale():
    order, sidecar = _sidecar_for(orbit_order())
    assert check_sidecar_exact(order, sidecar).ok
    changed = copy.deepcopy(sidecar)
    changed["meters_per_pixel"] = 1.0
    failed = check_sidecar_exact(order, changed)
    assert not failed.ok
    assert "meters_per_pixel" in failed.detail


def test_svg_no_text_pass_and_fail():
    assert check_svg_no_text([("layer.svg", LINE)]).ok
    commented = LINE.replace("<polyline", "<!-- font is not an element --><polyline")
    assert check_svg_no_text([("layer.svg", commented)]).ok
    with_text = LINE.replace("</svg>", "<text>label</text></svg>")
    assert not check_svg_no_text([("layer.svg", with_text)]).ok
    with_font = LINE.replace("<polyline", '<polyline font-family="sans"')
    assert not check_svg_no_text([("layer.svg", with_font)]).ok
    with_style = LINE.replace("<polyline", '<polyline style="font-size:12px"')
    assert not check_svg_no_text([("layer.svg", with_style)]).ok
    assert not check_svg_no_text([("layer.svg", "<svg><not-xml")]).ok


def test_png_canvas_transparent_pass_and_fail(tmp_path: Path):
    good = tmp_path / "good.png"
    image = Image.new("RGBA", (8, 6), (0, 0, 0, 0))
    image.putpixel((1, 1), (10, 20, 30, 255))
    image.save(good, format="PNG", icc_profile=srgb_icc())
    assert check_png_canvas_transparent([("good.png", good)], (8, 6)).ok

    wrong = tmp_path / "wrong.png"
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(wrong, format="PNG", icc_profile=srgb_icc())
    failed = check_png_canvas_transparent([("wrong.png", wrong)], (8, 6))
    assert not failed.ok
    assert "4x4" in failed.detail

    opaque = tmp_path / "opaque.png"
    Image.new("RGBA", (8, 6), (255, 255, 255, 255)).save(opaque, format="PNG", icc_profile=srgb_icc())
    failed = check_png_canvas_transparent([("opaque.png", opaque)], (8, 6))
    assert not failed.ok
    assert "not transparent" in failed.detail

    rgb = tmp_path / "rgb.png"
    Image.new("RGB", (8, 6), (255, 255, 255)).save(rgb, format="PNG", icc_profile=srgb_icc())
    failed = check_png_canvas_transparent([("rgb.png", rgb)], (8, 6))
    assert not failed.ok
    assert "alpha" in failed.detail

    bare = tmp_path / "bare.png"
    Image.new("RGBA", (8, 6), (0, 0, 0, 0)).save(bare, format="PNG")
    failed = check_png_canvas_transparent([("bare.png", bare)], (8, 6))
    assert not failed.ok
    assert "sRGB" in failed.detail


def test_canvas_matches_aspect_pass_and_fail():
    svg = [("a.svg", (3840, 2160), "0 0 3840 2160")]
    png = [("a.png", (3840, 2160))]
    assert check_canvas_aspect("16:9", svg, png).ok
    assert check_canvas_aspect("", svg, png).ok
    portrait_svg = [("a.svg", (2160, 3840), "0 0 2160 3840")]
    portrait_png = [("a.png", (2160, 3840))]
    assert check_canvas_aspect("9:16", portrait_svg, portrait_png).ok
    failed = check_canvas_aspect("16:9", [("a.svg", (2160, 3840), "0 0 2160 3840")], portrait_png)
    assert not failed.ok
    assert "16:9" in failed.detail
    bad_box = check_canvas_aspect("16:9", [("a.svg", (3840, 2160), "0 0 100 100")], png)
    assert not bad_box.ok


def test_anchors_within_1_px_pass_and_fail():
    on_line = check_anchors([{"name": "P", "x": 50, "y": 1}], [LINE])
    assert on_line.ok
    just_inside = check_anchors([{"name": "P", "x": 50, "y": 1.0}], [LINE])
    assert just_inside.ok
    off_line = check_anchors([{"name": "P", "x": 50, "y": 2.5}], [LINE])
    assert not off_line.ok
    assert "P" in off_line.detail
    assert "2.5" in off_line.detail or "2.5000" in off_line.detail
    assert check_anchors([], [LINE]).ok

    circle = """<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40">
      <circle cx="10" cy="10" r="5" fill="#111111" stroke="none"/>
    </svg>"""
    assert check_anchors([{"name": "C", "x": 10, "y": 10}], [circle]).ok
    assert check_anchors([{"name": "C", "x": 10, "y": 16}], [circle]).ok
    assert not check_anchors([{"name": "C", "x": 10, "y": 16.2}], [circle]).ok

    square = """<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20">
      <polygon points="0,0 10,0 10,10 0,10" fill="#222222" stroke="none"/>
    </svg>"""
    assert check_anchors([{"name": "IN", "x": 5, "y": 5}], [square]).ok
    assert not check_anchors([{"name": "OUT", "x": 14, "y": 5}], [square]).ok


def test_anchor_parser_reads_renderer_shapes():
    shapes = parse_svg_shapes(LINE)
    assert shapes[0]["kind"] == "polyline"
    assert shapes[0]["filled"] is False


def test_filename_new_pass_and_fail():
    expected = ["plates/EXAMPLE-IMG-0000/out/EXAMPLE-IMG-0000_track.svg"]
    assert judge_filename_new(expected, expected, []).ok
    assert judge_filename_new(expected, expected, expected).ok
    duplicate = expected + ["plates/OTHER-IMG-0001/out/EXAMPLE-IMG-0000_track.svg"]
    assert not judge_filename_new(expected, duplicate, []).ok
    reused = ["plates/OLD-IMG-0002/out/EXAMPLE-IMG-0000_track.svg"]
    assert not judge_filename_new(expected, expected, reused).ok
    assert not judge_filename_new(expected, expected, expected + expected).ok
    assert not judge_filename_new(expected, [], []).ok


def test_distance_boundary_is_inclusive():
    # y = 1 is exactly 1 px off the line y = 0. Within 1 px passes.
    assert check_anchors([{"name": "EDGE", "x": 10, "y": 1}], [LINE]).ok
    failed = check_anchors([{"name": "EDGE", "x": 10, "y": 1.01}], [LINE])
    assert not failed.ok
