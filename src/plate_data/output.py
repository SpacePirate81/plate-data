"""SVG and transparent sRGB PNG from styled geometry. No text, no fonts."""

from __future__ import annotations

import math
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageCms, ImageDraw

from plate_data.errors import PlateError
from plate_data.geometry import PointGeom, PolygonGeom, PolylineGeom, SegmentGeom
from plate_data.nums import fmt_px, px_pair

_ICC: bytes | None = None


@dataclass
class Styled:
    geom: object
    hex_color: str
    family: str
    width: float | None = None
    dash: tuple[float, float] | None = None
    diameter: float | None = None


def style_geoms(family: str, geoms: list, stroke: dict | None, hex_color: str) -> list[Styled]:
    styled: list[Styled] = []
    for geom in geoms:
        if isinstance(geom, (PolylineGeom, SegmentGeom)):
            if stroke is None or "width" not in stroke:
                raise PlateError(f"STOP: family {family!r} has no stroke width.")
            dash = None
            if family == "projected":
                dash = (float(stroke["dash"]), float(stroke["gap"]))
            styled.append(
                Styled(
                    geom=geom,
                    hex_color=hex_color,
                    family=family,
                    width=float(stroke["width"]),
                    dash=dash,
                )
            )
        elif isinstance(geom, PointGeom):
            if family != "points" or stroke is None or "diameter" not in stroke:
                raise PlateError(f"STOP: family {family!r} has no point diameter.")
            styled.append(
                Styled(
                    geom=geom,
                    hex_color=hex_color,
                    family=family,
                    diameter=float(stroke["diameter"]),
                )
            )
        elif isinstance(geom, PolygonGeom):
            styled.append(Styled(geom=geom, hex_color=hex_color, family=family))
        else:
            raise PlateError("STOP: internal geometry had an unknown shape.")
    return styled


def geoms_to_svg(styled: list[Styled], width: int, height: int) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" fill="none" stroke="none">'
        ),
    ]
    for item in styled:
        lines.append(_svg_element(item))
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def _svg_element(item: Styled) -> str:
    color = item.hex_color
    if isinstance(item.geom, PolylineGeom):
        points = " ".join(f"{fmt_px(x)},{fmt_px(y)}" for x, y in item.geom.points)
        return (
            f'<polyline points="{points}" fill="none" stroke="{color}" '
            f'stroke-width="{fmt_px(item.width)}" {_cap(item)}{_dash(item)}/>'
        )
    if isinstance(item.geom, SegmentGeom):
        geom = item.geom
        return (
            f'<line x1="{fmt_px(geom.x1)}" y1="{fmt_px(geom.y1)}" '
            f'x2="{fmt_px(geom.x2)}" y2="{fmt_px(geom.y2)}" '
            f'fill="none" stroke="{color}" stroke-width="{fmt_px(item.width)}" {_cap(item)}/>'
        )
    if isinstance(item.geom, PointGeom):
        radius = item.diameter / 2.0
        return (
            f'<circle cx="{fmt_px(item.geom.x)}" cy="{fmt_px(item.geom.y)}" '
            f'r="{fmt_px(radius)}" fill="{color}" stroke="none"/>'
        )
    if isinstance(item.geom, PolygonGeom):
        points = " ".join(f"{fmt_px(x)},{fmt_px(y)}" for x, y in item.geom.points)
        return f'<polygon points="{points}" fill="{color}" stroke="none"/>'
    raise PlateError("STOP: internal geometry had an unknown shape.")


def _cap(item: Styled) -> str:
    cap = "round" if item.family == "track" else "butt"
    return f'stroke-linecap="{cap}" stroke-linejoin="{cap}"'


def _dash(item: Styled) -> str:
    if not item.dash:
        return ""
    return f' stroke-dasharray="{fmt_px(item.dash[0])} {fmt_px(item.dash[1])}"'


def srgb_icc() -> bytes:
    global _ICC
    if _ICC is None:
        profile = ImageCms.createProfile("sRGB")
        _ICC = ImageCms.ImageCmsProfile(profile).tobytes()
    return _ICC


def geoms_to_png(styled: list[Styled], width: int, height: int) -> bytes:
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for item in styled:
        color = _rgba(item.hex_color)
        if isinstance(item.geom, PolylineGeom):
            points = [px_pair(x, y) for x, y in item.geom.points]
            _stroke_polyline(draw, points, color, item.width, item.dash, item.family == "track")
        elif isinstance(item.geom, SegmentGeom):
            geom = item.geom
            _stroke_polyline(
                draw,
                [px_pair(geom.x1, geom.y1), px_pair(geom.x2, geom.y2)],
                color,
                item.width,
                None,
                False,
            )
        elif isinstance(item.geom, PointGeom):
            cx, cy = px_pair(item.geom.x, item.geom.y)
            radius = float(fmt_px(item.diameter / 2.0))
            draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)
        elif isinstance(item.geom, PolygonGeom):
            points = [px_pair(x, y) for x, y in item.geom.points]
            draw.polygon(points, fill=color)
    buffer = BytesIO()
    image.save(buffer, format="PNG", icc_profile=srgb_icc())
    return buffer.getvalue()


def _rgba(hex_color: str) -> tuple[int, int, int, int]:
    channel = hex_color[1:]
    return (
        int(channel[0:2], 16),
        int(channel[2:4], 16),
        int(channel[4:6], 16),
        255,
    )


def _stroke_polyline(draw, points, color, width, dash, rounded: bool) -> None:
    stroke = max(1, int(round(width)))
    joint = "curve" if rounded else None
    if dash:
        for piece in _dash_pieces(points, dash[0], dash[1]):
            if len(piece) >= 2:
                draw.line(piece, fill=color, width=stroke)
        return
    if len(points) >= 2:
        draw.line(points, fill=color, width=stroke, joint=joint)


def _dash_pieces(points, dash: float, gap: float) -> list[list[tuple[float, float]]]:
    if len(points) < 2 or dash <= 0 or gap <= 0:
        return []
    pieces: list[list[tuple[float, float]]] = []
    current = [points[0]]
    drawing = True
    remaining = dash
    for start, end in zip(points, points[1:]):
        sx, sy = start
        ex, ey = end
        length = math.hypot(ex - sx, ey - sy)
        if length == 0:
            continue
        ux, uy = (ex - sx) / length, (ey - sy) / length
        traveled = 0.0
        while traveled < length - 1e-9:
            step = min(remaining, length - traveled)
            nx = sx + ux * (traveled + step)
            ny = sy + uy * (traveled + step)
            current.append((nx, ny))
            traveled += step
            remaining -= step
            if remaining <= 1e-9:
                if drawing and len(current) >= 2:
                    pieces.append(current)
                current = [(nx, ny)]
                drawing = not drawing
                remaining = gap if not drawing else dash
    if drawing and len(current) >= 2:
        pieces.append(current)
    return pieces
