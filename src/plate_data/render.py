"""Draw one SVG and one transparent PNG per named data family."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from plate_data.checks import assert_filenames_available, check_anchors, check_svg_no_text
from plate_data.errors import PlateError
from plate_data.geometry import PROCEDURES, build_geoms, true_anomaly_pixel
from plate_data.names import (
    ANCHORS_NAME,
    SIDECAR_NAME,
    layer_basename,
    layer_relpaths,
    out_dir_rel,
)
from plate_data.nums import px_pair
from plate_data.osm import fetch_overpass
from plate_data.output import geoms_to_png, geoms_to_svg, style_geoms
from plate_data.project import WindowView, fit_mercator
from plate_data.validate import Order, load_order

FAKE_DISCLAIMER = "FAKE EXAMPLE. Made-up numbers. Not a work order and not a plate."


def render(order_path: Path, root: Path) -> list[Path]:
    order = load_order(order_path)
    root = Path(root)
    rels = layer_relpaths(order.control, order.families, order.revision)
    folder_rel = out_dir_rel(order.control)
    json_rels = [f"{folder_rel}/{SIDECAR_NAME}", f"{folder_rel}/{ANCHORS_NAME}"]
    assert_filenames_available(root, rels)
    for rel in json_rels:
        if (root / rel).exists():
            raise PlateError(f"STOP: filename already used: {Path(rel).name}")

    project, window, view = _context(order)
    osm_payload = None
    if any(method == "osm_vector" for method in order.methods.values()):
        osm_payload = fetch_overpass(order.map_bbox)

    styled_by_family = {}
    for family in order.families:
        geoms = build_geoms(
            order.plate_kind,
            order.methods[family],
            order.inputs[family],
            project,
            window=window,
            view_angle=order.view_angle,
            key_points=order.key_points,
            family=family,
            osm_payload=osm_payload,
        )
        styled_by_family[family] = style_geoms(
            family,
            geoms,
            order.strokes.get(family),
            order.hexes[family],
        )

    anchors = _anchors(order, project, window)
    svg_blobs: dict[str, str] = {}
    png_blobs: dict[str, bytes] = {}
    for family in order.families:
        svg_blobs[family] = geoms_to_svg(styled_by_family[family], order.width, order.height)
        png_blobs[family] = geoms_to_png(styled_by_family[family], order.width, order.height)

    svg_for_check = [
        (layer_basename(order.control, family, order.revision, "svg"), svg_blobs[family])
        for family in order.families
    ]
    text_result = check_svg_no_text(svg_for_check)
    if not text_result.ok:
        raise PlateError(f"STOP: {text_result.detail}")
    anchor_result = check_anchors(anchors, [text for _name, text in svg_for_check])
    if not anchor_result.ok:
        raise PlateError(f"STOP: {anchor_result.detail}")

    sidecar = _sidecar(order, view)
    anchor_doc = _anchor_doc(order, anchors)
    out_dir = root / folder_rel
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    try:
        for family in order.families:
            svg_name = layer_basename(order.control, family, order.revision, "svg")
            png_name = layer_basename(order.control, family, order.revision, "png")
            written.append(_write_exclusive(out_dir / svg_name, svg_blobs[family].encode("utf-8")))
            written.append(_write_exclusive(out_dir / png_name, png_blobs[family]))
        written.append(
            _write_exclusive(
                out_dir / SIDECAR_NAME,
                (json.dumps(sidecar, indent=2, allow_nan=False) + "\n").encode("utf-8"),
            )
        )
        written.append(
            _write_exclusive(
                out_dir / ANCHORS_NAME,
                (json.dumps(anchor_doc, indent=2, allow_nan=False) + "\n").encode("utf-8"),
            )
        )
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return written


def _context(order: Order):
    if order.plate_kind == "map":
        bbox = tuple(float(value) for value in order.map_bbox)
        view = fit_mercator(bbox, float(order.center_latitude), order.width, order.height)
        return view.to_px, None, view
    assert order.window is not None and order.view_angle is not None
    window = WindowView(
        x_min=float(order.window["x_min"]),
        x_max=float(order.window["x_max"]),
        y_min=float(order.window["y_min"]),
        y_max=float(order.window["y_max"]),
        canvas_width=order.width,
        canvas_height=order.height,
    )
    return None, window, None


def _anchors(order: Order, project, window: WindowView | None) -> list[dict]:
    anchors = []
    for key_point in order.key_points:
        if order.plate_kind == "map":
            pixel = project(float(key_point["lon"]), float(key_point["lat"]))
        elif "x" in key_point and "y" in key_point:
            pixel = window.to_px(float(key_point["x"]), float(key_point["y"]))
        else:
            family = key_point.get("family")
            if family is None:
                family = next(
                    name
                    for name, method in order.methods.items()
                    if method == "keplerian_ellipse"
                )
            pixel = true_anomaly_pixel(
                order.inputs[family],
                order.view_angle,
                window,
                float(key_point["true_anomaly_deg"]),
            )
        x, y = px_pair(*pixel)
        anchors.append({"name": key_point["name"], "x": x, "y": y})
    return anchors


def _sidecar(order: Order, view) -> dict:
    output_names = [
        layer_basename(order.control, family, order.revision, ext)
        for family in order.families
        for ext in ("svg", "png")
    ]
    output_names.extend([ANCHORS_NAME, SIDECAR_NAME])
    geometry = {}
    for family in order.families:
        method = order.methods[family]
        record = {
            "method": method,
            "inputs": copy.deepcopy(order.inputs[family]),
            "procedure": PROCEDURES[method],
        }
        if method == "spherical_great_circle":
            record["constants"] = {
                "sphere_radius_m": 6378137,
                "model": "sphere using the WGS84 semi-major axis",
            }
        geometry[family] = record
    strokes_px = {}
    for family, stroke in order.strokes.items():
        strokes_px[family] = {**stroke, "source": order.stroke_source[family]}
    sidecar = {
        "control": order.control,
        "revision": order.revision,
        "prt_packet_id": order.packet_id,
        "sources": copy.deepcopy(order.sources),
        "approved_values": copy.deepcopy(order.approved_values),
        "plate_kind": order.plate_kind,
        "canvas": {"width": order.width, "height": order.height},
        "families": list(order.families),
        "geometry": geometry,
        "strokes_px": strokes_px,
        "output_names": output_names,
    }
    if order.test_data:
        sidecar["test_data"] = True
        sidecar["disclaimer"] = order.disclaimer or FAKE_DISCLAIMER
    if order.plate_kind == "map":
        sidecar["projection"] = "EPSG:3857"
        sidecar["bbox"] = copy.deepcopy(order.map_bbox)
        sidecar["center_latitude"] = order.center_latitude
        sidecar["meters_per_pixel"] = view.meters_per_pixel
        sidecar["nautical_miles_per_pixel"] = view.nautical_miles_per_pixel
        sidecar["view_parameters"] = {
            "projection": "EPSG:3857",
            "fit": "uniform",
            "bbox": copy.deepcopy(order.map_bbox),
            "center_latitude": order.center_latitude,
            "origin_px": [view.origin_px[0], view.origin_px[1]],
            "mapped_size_px": [view.mapped_size_px[0], view.mapped_size_px[1]],
            "mercator_meters_per_pixel": view.mercator_meters_per_pixel,
            "formula": (
                "meters_per_pixel = mercator_meters_per_pixel * cos(center_latitude); "
                "nautical_miles_per_pixel = meters_per_pixel / 1852"
            ),
        }
    else:
        sidecar["frame"] = order.frame
        sidecar["view_angle"] = copy.deepcopy(order.view_angle)
        sidecar["epoch"] = order.epoch
        sidecar["units"] = order.units
        sidecar["view_parameters"] = {
            "frame": order.frame,
            "view_angle": copy.deepcopy(order.view_angle),
            "epoch": order.epoch,
            "units": order.units,
            "window": copy.deepcopy(order.window),
        }
    return sidecar


def _anchor_doc(order: Order, anchors: list[dict]) -> dict:
    document = {
        "control": order.control,
        "revision": order.revision,
        "canvas": {"width": order.width, "height": order.height},
        "anchors": anchors,
        "note": None if anchors else "The plate brief names no key points.",
    }
    if order.test_data:
        document["test_data"] = True
    return document


def _write_exclusive(path: Path, data: bytes) -> Path:
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError as exc:
        raise PlateError(f"STOP: filename already used: {path.name}") from exc
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    return path
