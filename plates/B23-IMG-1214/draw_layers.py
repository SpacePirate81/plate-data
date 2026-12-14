"""Draw WO-20261214-01 geometry from B23-ACOU-1214_approved.json only.

The provenance sidecar in src/ is not read. No text is drawn. Pixel coordinates
are rounded to 4 decimal places, and the SVG, PNG, anchors, and sidecar share
those rounded coordinates.
"""

from __future__ import annotations

import json
import math
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from plate_data.nums import fmt_px, px_pair
from plate_data.output import srgb_icc

ROOT = Path(__file__).resolve().parents[2]
PLATE = Path(__file__).resolve().parent
APPROVED_PATH = PLATE / "src" / "B23-ACOU-1214_approved.json"
OUT = PLATE / "out"

CANVAS_W = 3840
CANVAS_H = 2160
LEFT = 420.0
RIGHT = 3560.0
TOP = 300.0
BOTTOM = 1740.0
PLOT_W = RIGHT - LEFT
PLOT_H = BOTTOM - TOP

SERIES_COLOR = {"A": "#1F5C99", "B": "#8A3FA0"}
BYU_COLOR = "#2F3640"
AXIS_COLOR = "#2F3640"
GRID_OPACITY = 0.25
BAND_FILL = "#6B7280"
BAND_FILL_OPACITY = 0.35
REFRACTION_COLOR = {"low": "#4B5563", "high": "#1B7F79"}
MARKER_DIAMETER = 18.0
MARKER_RADIUS = 9.0
HOLLOW_STROKE = 2.0
SWEEP_WIDTH = 6.0
AXIS_WIDTH = 2.0
MAJOR_TICK = 16.0
MINOR_TICK = 10.0
SLOT_OFFSET = 40.0
BAR_THICKNESS = 64.0
BAR_GAP = 32.0
POLAR_CX = (LEFT + RIGHT) / 2.0
POLAR_CY = (TOP + BOTTOM) / 2.0
POLAR_R_MAX = 660.0
POLAR_DB_MIN = -6.0
POLAR_DB_MAX = 4.0
BAR_HALF_WIDTH = 8.0
CAMERA_ARC_R = 700.0
CAMERA_TICK_INNER = 630.0
CAMERA_TICK_OUTER = 730.0

CHARGE_LABEL_LOW = "low-end assumptions, not a probability"
CHARGE_LABEL_CENTRAL = "best estimate, wide range"
SWEEP_LABEL = "estimate under stated assumptions"
SHAPE = {"A": "circle", "B": "square", "BYU": "diamond"}

STEMS = (
    "c1-level-axes",
    "c1-level-sweep",
    "c1-level-marks",
    "c2-peak-axes",
    "c2-peak-sweep",
    "c2-peak-marks",
    "c3-charge-axes",
    "c3-charge-marks",
    "c4-nearfield-axes",
    "c4-nearfield-band",
    "c5-bearing-axes",
    "c5-bearing-bars",
)


def x_linear(value: float, vmin: float, vmax: float) -> float:
    return LEFT + (value - vmin) / (vmax - vmin) * PLOT_W


def y_linear(value: float, vmin: float, vmax: float) -> float:
    return BOTTOM - (value - vmin) / (vmax - vmin) * PLOT_H


def x_log10(value: float, vmin: float, vmax: float) -> float:
    return x_linear(math.log10(value), math.log10(vmin), math.log10(vmax))


def y_log10(value: float, vmin: float, vmax: float) -> float:
    return y_linear(math.log10(value), math.log10(vmin), math.log10(vmax))


def polar_radius(delta_db: float) -> float:
    return (delta_db - POLAR_DB_MIN) / (POLAR_DB_MAX - POLAR_DB_MIN) * POLAR_R_MAX


def polar_xy(bearing_deg: float, radius: float) -> tuple[float, float]:
    rad = math.radians(bearing_deg)
    return (
        POLAR_CX + radius * math.sin(rad),
        POLAR_CY - radius * math.cos(rad),
    )


class Ops:
    def __init__(self) -> None:
        self.items: list[tuple] = []

    def line(self, x1, y1, x2, y2, color, width, opacity=1.0) -> None:
        x1, y1 = px_pair(x1, y1)
        x2, y2 = px_pair(x2, y2)
        self.items.append(("line", x1, y1, x2, y2, color, float(width), float(opacity)))

    def polyline(self, points, color, width) -> None:
        rounded = [px_pair(x, y) for x, y in points]
        self.items.append(("polyline", rounded, color, float(width)))

    def circle(self, cx, cy, r, fill, stroke, sw=0.0) -> None:
        cx, cy = px_pair(cx, cy)
        r = float(fmt_px(r))
        self.items.append(("circle", cx, cy, r, fill, stroke, float(sw)))

    def rect(self, x, y, w, h, fill, stroke, sw=0.0, fill_opacity=1.0) -> None:
        x, y = px_pair(x, y)
        w = float(fmt_px(w))
        h = float(fmt_px(h))
        self.items.append(("rect", x, y, w, h, fill, stroke, float(sw), float(fill_opacity)))

    def polygon(self, points, fill, stroke, sw=0.0) -> None:
        rounded = [px_pair(x, y) for x, y in points]
        self.items.append(("polygon", rounded, fill, stroke, float(sw)))


def _opacity_attr(name: str, opacity: float) -> str:
    if opacity >= 1.0:
        return ""
    return f' {name}="{fmt_px(opacity)}"'


def _svg_item(item: tuple) -> str:
    kind = item[0]
    if kind == "line":
        _, x1, y1, x2, y2, color, width, opacity = item
        return (
            f'<line x1="{fmt_px(x1)}" y1="{fmt_px(y1)}" x2="{fmt_px(x2)}" y2="{fmt_px(y2)}" '
            f'fill="none" stroke="{color}" stroke-width="{fmt_px(width)}"'
            f'{_opacity_attr("stroke-opacity", opacity)} stroke-linecap="butt"/>'
        )
    if kind == "polyline":
        _, points, color, width = item
        body = " ".join(f"{fmt_px(x)},{fmt_px(y)}" for x, y in points)
        return (
            f'<polyline points="{body}" fill="none" stroke="{color}" '
            f'stroke-width="{fmt_px(width)}" stroke-linecap="butt" stroke-linejoin="round"/>'
        )
    if kind == "circle":
        _, cx, cy, r, fill, stroke, sw = item
        if fill:
            return (
                f'<circle cx="{fmt_px(cx)}" cy="{fmt_px(cy)}" r="{fmt_px(r)}" '
                f'fill="{fill}" stroke="none"/>'
            )
        return (
            f'<circle cx="{fmt_px(cx)}" cy="{fmt_px(cy)}" r="{fmt_px(r)}" '
            f'fill="none" stroke="{stroke}" stroke-width="{fmt_px(sw)}"/>'
        )
    if kind == "rect":
        _, x, y, w, h, fill, stroke, sw, fill_opacity = item
        fill_attr = "none" if not fill else fill
        stroke_attr = "none" if not stroke else stroke
        extra = _opacity_attr("fill-opacity", fill_opacity) if fill else ""
        stroke_w = f' stroke-width="{fmt_px(sw)}"' if stroke else ""
        return (
            f'<rect x="{fmt_px(x)}" y="{fmt_px(y)}" width="{fmt_px(w)}" height="{fmt_px(h)}" '
            f'fill="{fill_attr}" stroke="{stroke_attr}"{stroke_w}{extra}/>'
        )
    if kind == "polygon":
        _, points, fill, stroke, sw = item
        body = " ".join(f"{fmt_px(x)},{fmt_px(y)}" for x, y in points)
        if fill:
            return f'<polygon points="{body}" fill="{fill}" stroke="none"/>'
        return (
            f'<polygon points="{body}" fill="none" stroke="{stroke}" '
            f'stroke-width="{fmt_px(sw)}" stroke-linejoin="round"/>'
        )
    raise RuntimeError(f"unknown op {kind}")


def svg_text(ops: Ops) -> str:
    body = "\n".join(_svg_item(item) for item in ops.items)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
        f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" fill="none" stroke="none">\n'
        f"{body}\n</svg>\n"
    )


def _rgba(color: str, opacity: float = 1.0) -> tuple[int, int, int, int]:
    channel = color[1:]
    alpha = int(round(opacity * 255))
    return (int(channel[0:2], 16), int(channel[2:4], 16), int(channel[4:6], 16), alpha)


def png_bytes(ops: Ops) -> bytes:
    image = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for item in ops.items:
        kind = item[0]
        if kind == "line":
            _, x1, y1, x2, y2, color, width, opacity = item
            draw.line(
                [(x1, y1), (x2, y2)],
                fill=_rgba(color, opacity),
                width=max(1, int(round(width))),
            )
        elif kind == "polyline":
            _, points, color, width = item
            draw.line(points, fill=_rgba(color), width=max(1, int(round(width))), joint="curve")
        elif kind == "circle":
            _, cx, cy, r, fill, stroke, sw = item
            box = (cx - r, cy - r, cx + r, cy + r)
            if fill:
                draw.ellipse(box, fill=_rgba(fill))
            else:
                draw.ellipse(box, outline=_rgba(stroke), width=max(1, int(round(sw))))
        elif kind == "rect":
            _, x, y, w, h, fill, stroke, sw, fill_opacity = item
            box = (x, y, x + w, y + h)
            fill_rgba = _rgba(fill, fill_opacity) if fill else None
            outline = _rgba(stroke) if stroke else None
            width = max(1, int(round(sw))) if stroke else 0
            draw.rectangle(box, fill=fill_rgba, outline=outline, width=width)
        elif kind == "polygon":
            _, points, fill, stroke, sw = item
            if fill:
                draw.polygon(points, fill=_rgba(fill))
            else:
                closed = list(points) + [points[0]]
                draw.line(closed, fill=_rgba(stroke), width=max(1, int(round(sw))))
        else:
            raise RuntimeError(f"unknown op {kind}")
    buffer = BytesIO()
    image.save(buffer, format="PNG", icc_profile=srgb_icc())
    return buffer.getvalue()


def add_xy_axes(ops: Ops, x_ticks: list[tuple[float, str, bool]], y_ticks: list[tuple[float, str, bool]]) -> None:
    """Ticks are (pixel, 'major'|'minor', draw_grid). Grid is lighter. No numerals."""
    ops.rect(LEFT, TOP, PLOT_W, PLOT_H, fill=None, stroke=AXIS_COLOR, sw=AXIS_WIDTH)
    for x, kind, grid in x_ticks:
        x, _ = px_pair(x, BOTTOM)
        length = MAJOR_TICK if kind == "major" else MINOR_TICK
        if grid and LEFT + 0.5 < x < RIGHT - 0.5:
            ops.line(x, TOP, x, BOTTOM, AXIS_COLOR, AXIS_WIDTH, GRID_OPACITY)
        ops.line(x, BOTTOM, x, BOTTOM - length, AXIS_COLOR, AXIS_WIDTH)
    for y, kind, grid in y_ticks:
        _, y = px_pair(LEFT, y)
        length = MAJOR_TICK if kind == "major" else MINOR_TICK
        if grid and TOP + 0.5 < y < BOTTOM - 0.5:
            ops.line(LEFT, y, RIGHT, y, AXIS_COLOR, AXIS_WIDTH, GRID_OPACITY)
        ops.line(LEFT, y, LEFT + length, y, AXIS_COLOR, AXIS_WIDTH)


def draw_marker(ops: Ops, cx: float, cy: float, shape: str, filled: bool, color: str) -> dict:
    cx, cy = px_pair(cx, cy)
    radius = MARKER_RADIUS
    if shape == "circle":
        if filled:
            ops.circle(cx, cy, radius, fill=color, stroke=None)
        else:
            ops.circle(cx, cy, radius, fill=None, stroke=color, sw=HOLLOW_STROKE)
    elif shape == "square":
        if filled:
            ops.rect(cx - radius, cy - radius, MARKER_DIAMETER, MARKER_DIAMETER, fill=color, stroke=None)
        else:
            ops.rect(
                cx - radius,
                cy - radius,
                MARKER_DIAMETER,
                MARKER_DIAMETER,
                fill=None,
                stroke=color,
                sw=HOLLOW_STROKE,
            )
    elif shape == "diamond":
        points = [(cx, cy - radius), (cx + radius, cy), (cx, cy + radius), (cx - radius, cy)]
        if filled:
            ops.polygon(points, fill=color, stroke=None)
        else:
            ops.polygon(points, fill=None, stroke=color, sw=HOLLOW_STROKE)
    else:
        raise RuntimeError(shape)
    anchor = (cx, cy) if filled else (cx, cy - radius)
    return {"mapped_px": {"x": cx, "y": cy}, "anchor_px": {"x": anchor[0], "y": anchor[1]}}


class Plate:
    def __init__(self, approved: dict) -> None:
        self.approved = approved
        self.elements: dict[str, dict] = {}
        self.anchors: dict[str, dict] = {}
        self.layers: dict[str, Ops] = {stem: Ops() for stem in STEMS}

    def add(self, element_id: str, anchor_xy: tuple[float, float], record: dict) -> None:
        x, y = px_pair(anchor_xy[0], anchor_xy[1])
        record = dict(record)
        record["id"] = element_id
        record["anchor_px"] = {"x": x, "y": y}
        if record.get("series") in {"A", "B"}:
            record["thrust_conflict"] = self.approved["text_labels"]["thrust_conflict"]
        self.elements[element_id] = record
        self.anchors[element_id] = {"x": x, "y": y}


def c1_c2_x_ticks() -> list[tuple[float, str, bool]]:
    values = (500, 1000, 2000, 5000, 10000, 15000)
    return [(x_log10(value, 400, 20000), "major", True) for value in values]


def level_y_ticks() -> list[tuple[float, str, bool]]:
    ticks = []
    for value in range(105, 156, 5):
        major = value % 10 == 0 and value not in (105, 155)
        kind = "major" if major else "minor"
        grid = kind == "major"
        ticks.append((y_linear(value, 105, 155), kind, grid))
    return ticks


def log_y_ticks(values: tuple[float, ...], vmin: float, vmax: float) -> list[tuple[float, str, bool]]:
    ticks = []
    for value in values:
        y = y_log10(value, vmin, vmax)
        on_edge = abs(y - TOP) < 0.5 or abs(y - BOTTOM) < 0.5
        ticks.append((y, "major", not on_edge))
    return ticks


def build_c1(plate: Plate) -> None:
    add_xy_axes(plate.layers["c1-level-axes"], c1_c2_x_ticks(), level_y_ticks())
    sweep_ops = plate.layers["c1-level-sweep"]
    for series in ("A", "B"):
        rows = plate.approved["far_field_sweep_central"][series]
        points = []
        plotted = []
        for row in rows:
            x, y = px_pair(x_log10(row["r_m"], 400, 20000), y_linear(row["OASPL_dB"], 105, 155))
            points.append((x, y))
            plotted.append({"r_m": row["r_m"], "OASPL_dB": row["OASPL_dB"], "x": x, "y": y})
        sweep_ops.polyline(points, SERIES_COLOR[series], SWEEP_WIDTH)
        plate.add(
            f"c1-sweep-{series}-first",
            points[0],
            {
                "chart": "C1",
                "family": "sweep",
                "series": series,
                "scenario": "central",
                "role": "first sweep point",
                "label": SWEEP_LABEL,
                "point": plotted[0],
                "polyline": plotted,
            },
        )
        plate.add(
            f"c1-sweep-{series}-last",
            points[-1],
            {
                "chart": "C1",
                "family": "sweep",
                "series": series,
                "scenario": "central",
                "role": "last sweep point",
                "label": SWEEP_LABEL,
                "point": plotted[-1],
            },
        )
    mark_ops = plate.layers["c1-level-marks"]
    for series in ("A", "B"):
        for scenario in ("central", "low"):
            for row in plate.approved["far_field_marks"][series][scenario]:
                x = x_log10(row["r_m"], 400, 20000)
                y = y_linear(row["OASPL_dB"], 105, 155)
                placed = draw_marker(
                    mark_ops, x, y, SHAPE[series], filled=(scenario == "central"), color=SERIES_COLOR[series]
                )
                labels = []
                if row["model_edge"]:
                    labels.append(plate.approved["text_labels"]["model_edge_500m"])
                plate.add(
                    f"c1-mark-{series}-{scenario}-{row['r_m']}",
                    (placed["anchor_px"]["x"], placed["anchor_px"]["y"]),
                    {
                        "chart": "C1",
                        "family": "marks",
                        "series": series,
                        "scenario": scenario,
                        "shape": SHAPE[series],
                        "filled": scenario == "central",
                        "r_m": row["r_m"],
                        "OASPL_dB": row["OASPL_dB"],
                        "model_edge": row["model_edge"],
                        "mapped_px": placed["mapped_px"],
                        "labels": labels,
                    },
                )
    for row in plate.approved["byu_reference_measured_starship_launch"]["points"]:
        x = x_log10(row["r_m"], 400, 20000)
        y = y_linear(row["OASPL_dB"], 105, 155)
        placed = draw_marker(mark_ops, x, y, SHAPE["BYU"], filled=True, color=BYU_COLOR)
        plate.add(
            f"c1-mark-BYU-{row['r_m']}",
            (placed["anchor_px"]["x"], placed["anchor_px"]["y"]),
            {
                "chart": "C1",
                "family": "marks",
                "series": "BYU",
                "shape": "diamond",
                "filled": True,
                "r_m": row["r_m"],
                "OASPL_dB": row["OASPL_dB"],
                "mapped_px": placed["mapped_px"],
                "label": plate.approved["byu_reference_measured_starship_launch"]["label"],
                "source": plate.approved["byu_reference_measured_starship_launch"]["source"],
            },
        )


def build_c2(plate: Plate) -> None:
    y_ticks = log_y_ticks((20, 50, 100, 200, 500, 1000, 2000, 4000), 20, 4000)
    add_xy_axes(plate.layers["c2-peak-axes"], c1_c2_x_ticks(), y_ticks)
    sweep_ops = plate.layers["c2-peak-sweep"]
    for series in ("A", "B"):
        rows = plate.approved["far_field_sweep_central"][series]
        points = []
        plotted = []
        for row in rows:
            x, y = px_pair(x_log10(row["r_m"], 400, 20000), y_log10(row["peak_Pa"], 20, 4000))
            points.append((x, y))
            plotted.append({"r_m": row["r_m"], "peak_Pa": row["peak_Pa"], "x": x, "y": y})
        sweep_ops.polyline(points, SERIES_COLOR[series], SWEEP_WIDTH)
        plate.add(
            f"c2-sweep-{series}-first",
            points[0],
            {
                "chart": "C2",
                "family": "sweep",
                "series": series,
                "scenario": "central",
                "role": "first sweep point",
                "label": SWEEP_LABEL,
                "point": plotted[0],
                "polyline": plotted,
            },
        )
        plate.add(
            f"c2-sweep-{series}-last",
            points[-1],
            {
                "chart": "C2",
                "family": "sweep",
                "series": series,
                "scenario": "central",
                "role": "last sweep point",
                "label": SWEEP_LABEL,
                "point": plotted[-1],
            },
        )
    mark_ops = plate.layers["c2-peak-marks"]
    for series in ("A", "B"):
        for scenario in ("central", "low"):
            for row in plate.approved["far_field_marks"][series][scenario]:
                x = x_log10(row["r_m"], 400, 20000)
                y = y_log10(row["peak_Pa"], 20, 4000)
                placed = draw_marker(
                    mark_ops, x, y, SHAPE[series], filled=(scenario == "central"), color=SERIES_COLOR[series]
                )
                labels = []
                if row["model_edge"]:
                    labels.append(plate.approved["text_labels"]["model_edge_500m"])
                plate.add(
                    f"c2-mark-{series}-{scenario}-{row['r_m']}",
                    (placed["anchor_px"]["x"], placed["anchor_px"]["y"]),
                    {
                        "chart": "C2",
                        "family": "marks",
                        "series": series,
                        "scenario": scenario,
                        "shape": SHAPE[series],
                        "filled": scenario == "central",
                        "r_m": row["r_m"],
                        "peak_Pa": row["peak_Pa"],
                        "model_edge": row["model_edge"],
                        "mapped_px": placed["mapped_px"],
                        "labels": labels,
                    },
                )


def slot_center(index: int) -> float:
    return LEFT + (index + 0.5) * PLOT_W / 3.0


def build_c3(plate: Plate) -> None:
    x_ticks = [(slot_center(index), "major", False) for index in range(3)]
    y_ticks = log_y_ticks((1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000), 1, 5000)
    add_xy_axes(plate.layers["c3-charge-axes"], x_ticks, y_ticks)
    mark_ops = plate.layers["c3-charge-marks"]
    distances = (500, 1000, 5000)
    charge_exact = plate.approved["equivalent_charge_label_exact"]
    for index, distance in enumerate(distances):
        center = slot_center(index)
        for series, x_shift in (("A", -SLOT_OFFSET), ("B", SLOT_OFFSET)):
            for scenario in ("central", "low"):
                row = next(
                    item
                    for item in plate.approved["far_field_marks"][series][scenario]
                    if item["r_m"] == distance
                )
                kg = row["ground_TNT_kg_doc_cleared"]
                x = center + x_shift
                y = y_log10(kg, 1, 5000)
                placed = draw_marker(
                    mark_ops, x, y, SHAPE[series], filled=(scenario == "central"), color=SERIES_COLOR[series]
                )
                labels = [charge_exact]
                if scenario == "low":
                    labels.append(CHARGE_LABEL_LOW)
                else:
                    labels.append(CHARGE_LABEL_CENTRAL)
                if row["model_edge"]:
                    labels.append(plate.approved["text_labels"]["model_edge_500m"])
                plate.add(
                    f"c3-mark-{series}-{scenario}-{distance}",
                    (placed["anchor_px"]["x"], placed["anchor_px"]["y"]),
                    {
                        "chart": "C3",
                        "family": "marks",
                        "series": series,
                        "scenario": scenario,
                        "shape": SHAPE[series],
                        "filled": scenario == "central",
                        "categorical_slot_m": distance,
                        "r_m": row["r_m"],
                        "ground_TNT_kg_doc_cleared": kg,
                        "charge_label": charge_exact,
                        "model_edge": row["model_edge"],
                        "mapped_px": placed["mapped_px"],
                        "labels": labels,
                    },
                )


def row_geometry(index: int) -> dict:
    row_top = TOP + index * (PLOT_H / 3.0)
    row_mid = row_top + (PLOT_H / 3.0) / 2.0
    return {
        "a_y": row_mid - (BAR_GAP / 2.0) - BAR_THICKNESS,
        "b_y": row_mid + (BAR_GAP / 2.0),
        "mid": row_mid,
    }


def build_c4(plate: Plate) -> None:
    x_ticks = []
    for value in range(140, 176, 5):
        x = x_linear(value, 140, 175)
        on_edge = abs(x - LEFT) < 0.5 or abs(x - RIGHT) < 0.5
        x_ticks.append((x, "major", not on_edge))
    y_ticks = [(row_geometry(index)["mid"], "major", True) for index in range(3)]
    add_xy_axes(plate.layers["c4-nearfield-axes"], x_ticks, y_ticks)
    band_ops = plate.layers["c4-nearfield-band"]
    near = plate.approved["near_field_band_rms"]
    x0 = x_linear(near["overall_dB"][0], 140, 175)
    x1 = x_linear(near["overall_dB"][1], 140, 175)
    rx0, ry0 = px_pair(x0, TOP)
    rx1, ry1 = px_pair(x1, BOTTOM)
    band_ops.rect(
        rx0,
        ry0,
        rx1 - rx0,
        ry1 - ry0,
        fill=BAND_FILL,
        stroke=AXIS_COLOR,
        sw=AXIS_WIDTH,
        fill_opacity=BAND_FILL_OPACITY,
    )
    corners = {
        "c4-band-tl": (rx0, ry0),
        "c4-band-tr": (rx1, ry0),
        "c4-band-br": (rx1, ry1),
        "c4-band-bl": (rx0, ry1),
    }
    for element_id, xy in corners.items():
        plate.add(
            element_id,
            xy,
            {
                "chart": "C4",
                "family": "band",
                "role": "overall band corner",
                "overall_dB": list(near["overall_dB"]),
                "label": near["label"],
                "quantity": near["quantity"],
                "rms_level_label": "rms level",
                "camera_result": plate.approved["text_labels"]["camera"],
            },
        )
    for index, row in enumerate(near["by_range"]):
        geom = row_geometry(index)
        for series, key, y in (
            ("A", "caseA_dB", geom["a_y"]),
            ("B", "caseB_dB", geom["b_y"]),
        ):
            lo, hi = row[key]
            x_lo = x_linear(lo, 140, 175)
            x_hi = x_linear(hi, 140, 175)
            px_lo, py = px_pair(x_lo, y)
            px_hi, _ = px_pair(x_hi, y)
            _, py = px_pair(px_lo, y)
            height = float(fmt_px(BAR_THICKNESS))
            band_ops.rect(px_lo, py, px_hi - px_lo, height, fill=SERIES_COLOR[series], stroke=None)
            end_y = py + height / 2.0
            for end_name, end_x, end_value in (("lo", px_lo, lo), ("hi", px_hi, hi)):
                plate.add(
                    f"c4-bar-{row['r_m']}-{series}-{end_name}",
                    (end_x, end_y),
                    {
                        "chart": "C4",
                        "family": "band",
                        "series": series,
                        "role": "bar end",
                        "r_m": row["r_m"],
                        "end": end_name,
                        "dB": end_value,
                        "case_dB": [lo, hi],
                        "label": "rms level",
                        "quantity": near["quantity"],
                    },
                )


def ring_points(radius: float, step_deg: float = 2.0) -> list[tuple[float, float]]:
    count = int(round(360.0 / step_deg))
    return [polar_xy(index * step_deg, radius) for index in range(count + 1)]


def bar_quad(bearing: float, r0: float, r1: float) -> list[tuple[float, float]]:
    rad = math.radians(bearing)
    ux, uy = math.sin(rad), -math.cos(rad)
    px, py = -uy, ux

    def at(radius: float, side: float) -> tuple[float, float]:
        return (
            POLAR_CX + ux * radius + px * BAR_HALF_WIDTH * side,
            POLAR_CY + uy * radius + py * BAR_HALF_WIDTH * side,
        )

    return [at(r0, -1), at(r1, -1), at(r1, 1), at(r0, 1)]


def build_c5(plate: Plate) -> None:
    axes = plate.layers["c5-bearing-axes"]
    for bearing in range(0, 360, 30):
        x, y = polar_xy(bearing, POLAR_R_MAX)
        axes.line(POLAR_CX, POLAR_CY, x, y, AXIS_COLOR, AXIS_WIDTH)
    for delta in (-4, -2, 2):
        radius = polar_radius(delta)
        points = ring_points(radius)
        for start, end in zip(points, points[1:]):
            axes.line(start[0], start[1], end[0], end[1], AXIS_COLOR, AXIS_WIDTH, GRID_OPACITY)
    for delta in (0, 4):
        axes.circle(POLAR_CX, POLAR_CY, polar_radius(delta), fill=None, stroke=AXIS_COLOR, sw=AXIS_WIDTH)

    bars = plate.layers["c5-bearing-bars"]
    table = plate.approved["refraction_bounds_by_bearing"]["table"]
    r_zero = polar_radius(0.0)
    for row in table:
        bearing = row["az_deg"]
        for kind, value in (("low", row["delta_dB_low"]), ("high", row["delta_dB_high"])):
            element_base = f"c5-d{kind}-{bearing}"
            if value == 0:
                plate.elements[element_base] = {
                    "id": element_base,
                    "chart": "C5",
                    "family": "bars",
                    "bearing_deg": bearing,
                    "which": f"delta_dB_{kind}",
                    "delta_dB": value,
                    "drawn": False,
                    "reason": "zero-length value draws nothing",
                }
                continue
            r_value = polar_radius(value)
            quad = bar_quad(bearing, r_zero, r_value)
            bars.polygon(quad, fill=REFRACTION_COLOR[kind], stroke=None)
            zero_xy = px_pair(*polar_xy(bearing, r_zero))
            value_xy = px_pair(*polar_xy(bearing, r_value))
            field = f"delta_dB_{kind}"
            plate.add(
                f"{element_base}-at-zero",
                zero_xy,
                {
                    "chart": "C5",
                    "family": "bars",
                    "role": "bar end at 0 dB",
                    "bearing_deg": bearing,
                    "which": field,
                    "delta_dB": value,
                    "drawn": True,
                },
            )
            plate.add(
                f"{element_base}-at-value",
                value_xy,
                {
                    "chart": "C5",
                    "family": "bars",
                    "role": "bar end at delta",
                    "bearing_deg": bearing,
                    "which": field,
                    "delta_dB": value,
                    "drawn": True,
                    "label": plate.approved["refraction_bounds_by_bearing"]["label"],
                },
            )
    camera = plate.approved["refraction_bounds_by_bearing"]["camera_bearing_deg"]
    bearing = camera["value"]
    inner = polar_xy(bearing, CAMERA_TICK_INNER)
    outer = polar_xy(bearing, CAMERA_TICK_OUTER)
    bars.line(inner[0], inner[1], outer[0], outer[1], AXIS_COLOR, AXIS_WIDTH)
    mid = px_pair(*polar_xy(bearing, (CAMERA_TICK_INNER + CAMERA_TICK_OUTER) / 2.0))
    arc = [polar_xy(step, CAMERA_ARC_R) for step in range(camera["range"][0], camera["range"][1] + 1)]
    bars.polyline(arc, AXIS_COLOR, AXIS_WIDTH)
    plate.add(
        "c5-camera-bearing",
        mid,
        {
            "chart": "C5",
            "family": "bars",
            "role": "camera bearing tick",
            "bearing_deg": bearing,
            "bearing_range_deg": list(camera["range"]),
            "status": camera["status"],
            "label": "camera bearing about 204 degrees (195 to 215), Inference",
        },
    )
    for step in (camera["range"][0], bearing, camera["range"][1]):
        xy = px_pair(*polar_xy(step, CAMERA_ARC_R))
        plate.add(
            f"c5-camera-arc-{step}",
            xy,
            {
                "chart": "C5",
                "family": "bars",
                "role": "camera bearing arc",
                "bearing_deg": step,
                "label": "camera bearing about 204 degrees (195 to 215), Inference",
            },
        )
    north = px_pair(*polar_xy(0, polar_radius(0.0)))
    plate.add(
        "c5-bounds-label",
        north,
        {
            "chart": "C5",
            "family": "axes",
            "role": "chart label anchor on the 0 dB ring",
            "label": plate.approved["refraction_bounds_by_bearing"]["label"],
        },
    )


def sourcing(approved: dict) -> dict:
    labels = approved["text_labels"]
    return {
        "test_time": {
            "text": labels["test_time"],
            "sourcing": "Sourced, live-media; never verified",
        },
        "burn": {
            "text": labels["burn"],
            "sourcing": "inferred; never verified",
        },
        "engines": {
            "text": labels["engines"],
            "sourcing": "Sourced/inferred; never verified",
        },
        "camera": {"text": labels["camera"]},
        "no_measurement": {"text": labels["no_measurement"]},
        "model_edge_500m": {"text": labels["model_edge_500m"]},
        "thrust_conflict": {"text": labels["thrust_conflict"]},
    }


def build_sidecar(plate: Plate, sidecar_sha256: str) -> dict:
    approved = plate.approved
    byu = approved["byu_reference_measured_starship_launch"]
    return {
        "work_order_id": "WO-20261214-01",
        "prt_packet_id": "B23-SYN-1214",
        "status": "PROVISIONAL: provisional estimate, not a measurement, not a yield",
        "control": "B23-IMG-1214",
        "canvas": {"width": CANVAS_W, "height": CANVAS_H, "aspect": "16:9"},
        "series_labels": approved["series_labels"],
        "series_weight": (
            "A and B use the same stroke width, the same marker size, and full opacity. "
            "Neither series is emphasized."
        ),
        "sources": [
            {
                "id": "B23-SYN-1214",
                "url": approved["doc_url"],
                "section": approved["doc_section"],
            },
            {
                "id": "B23-ACOU-1214_sidecar_v2.json",
                "sha256": sidecar_sha256,
                "role": "provenance cross-check only; not a plotting source",
            },
            {
                "id": "B23-ACOU-1214_ELARA",
                "role": "Elara source review named in the work order",
            },
            {"id": byu["source"], "role": "BYU measured Starship launch"},
            {
                "id": "Kellison and Casiano 2025 JASA-EL 5(10) 103601",
                "role": "near-field anchor",
            },
        ],
        "geometry": {
            "method": (
                "Linear and log10 axis mappings from the plot rectangle and the stated domains; "
                "straight segments between the 12 supplied sweep points; discrete markers at supplied marks; "
                "rectangles from supplied [low, high] pairs; polar bars from supplied bearing and delta values "
                "(angle clockwise from north, radius linear in dB between -6 and +4)."
            ),
            "plot_rectangle_px": {"left": LEFT, "right": RIGHT, "top": TOP, "bottom": BOTTOM},
            "pixel_rounding": "4 decimal places via the shared formatter; SVG, PNG, anchors, and sidecar use it",
            "marker": {
                "diameter_px": MARKER_DIAMETER,
                "A": "circle",
                "B": "square",
                "BYU": "diamond",
                "low": "same shape, hollow, 2 px outline, no fill",
                "hollow_anchor": (
                    "The anchor sits on the outline at the top of the marker, 9 px above mapped_px. "
                    "mapped_px is the axis mapping of the approved value. Filled markers use the center for both."
                ),
            },
            "strokes_px": {
                "sweep": SWEEP_WIDTH,
                "axis": AXIS_WIDTH,
                "grid_opacity": GRID_OPACITY,
                "hollow_outline": HOLLOW_STROKE,
            },
            "domains": {
                "C1": {
                    "x": "log10 distance, 400 m to 20000 m",
                    "x_ticks_m": [500, 1000, 2000, 5000, 10000, 15000],
                    "y": "linear dB, 105 to 155",
                    "y_major_every": 10,
                    "y_minor_every": 5,
                },
                "C2": {
                    "x": "log10 distance, 400 m to 20000 m",
                    "y": "log10 pressure Pa, 20 to 4000",
                    "y_ticks_Pa": [20, 50, 100, 200, 500, 1000, 2000, 4000],
                },
                "C3": {
                    "x": "three categorical slots, evenly spaced, 500 m, 1000 m, 5000 m; not a continuous distance axis",
                    "slot_offset_px": SLOT_OFFSET,
                    "slot_rule": "A is left of the slot center by slot_offset_px; B is right by the same offset",
                    "y": "log10 kg, 1 to 5000",
                    "y_ticks_kg": [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000],
                },
                "C4": {
                    "x": "linear dB, 140 to 175",
                    "x_ticks_every": 5,
                    "y": "three category rows, 80 m, 100 m, 160 m",
                    "bar_thickness_px": BAR_THICKNESS,
                    "bar_gap_px": BAR_GAP,
                    "overall_band_dB": [148, 168],
                },
                "C5": {
                    "frame": "plan view, north up, bearing clockwise from north",
                    "center_px": {"x": POLAR_CX, "y": POLAR_CY},
                    "radial": "linear dB from -6 to +4",
                    "r_max_px": POLAR_R_MAX,
                    "zero_ring": "0 dB",
                    "spokes_deg": [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330],
                    "bar_width_px": BAR_HALF_WIDTH * 2,
                    "bar_rule": "from the 0 dB radius to the supplied delta; a 0 delta draws nothing",
                    "mapping": "x = cx + r*sin(bearing); y = cy - r*cos(bearing); r = (delta_dB + 6) / 10 * r_max_px",
                },
            },
        },
        "text_labels": sourcing(approved),
        "elements": plate.elements,
    }


def write_outputs(plate: Plate, sidecar: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for path in OUT.iterdir():
        if path.suffix in {".svg", ".png", ".json"}:
            path.unlink()
    for stem, ops in plate.layers.items():
        name = f"B23-IMG-1214_{stem}"
        (OUT / f"{name}.svg").write_text(svg_text(ops), encoding="utf-8")
        (OUT / f"{name}.png").write_bytes(png_bytes(ops))
    anchor_list = [
        {"name": element_id, "x": point["x"], "y": point["y"]}
        for element_id, point in plate.anchors.items()
    ]
    anchor_doc = dict(plate.anchors)
    anchor_doc["anchors"] = anchor_list
    (OUT / "sidecar.json").write_text(
        json.dumps(sidecar, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    (OUT / "anchors.json").write_text(
        json.dumps(anchor_doc, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    approved = json.loads(APPROVED_PATH.read_text(encoding="utf-8"))
    import hashlib

    sidecar_bytes = (PLATE / "src" / "B23-ACOU-1214_sidecar_v2.json").read_bytes()
    sidecar_sha = hashlib.sha256(sidecar_bytes).hexdigest()
    plate = Plate(approved)
    build_c1(plate)
    build_c2(plate)
    build_c3(plate)
    build_c4(plate)
    build_c5(plate)
    # Drop undrawn C5 records from the anchor set; they live only in elements.
    sidecar = build_sidecar(plate, sidecar_sha)
    write_outputs(plate, sidecar)
    for stem in STEMS:
        print(f"wrote plates/B23-IMG-1214/out/B23-IMG-1214_{stem}.svg")
        print(f"wrote plates/B23-IMG-1214/out/B23-IMG-1214_{stem}.png")
    print("wrote plates/B23-IMG-1214/out/sidecar.json")
    print("wrote plates/B23-IMG-1214/out/anchors.json")
    print(f"elements {len(plate.elements)} anchors {len(plate.anchors)}")


if __name__ == "__main__":
    main()
