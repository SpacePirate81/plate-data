"""Pixel rounding shared by the SVG, the PNG, and anchors.json.

Approved data values are never passed through these helpers. Only canvas
pixel coordinates are rounded, and both the drawing and the anchor use the
same rounded value so they cannot drift apart.
"""


def round_px(value: float) -> float:
    rounded = round(float(value), 4)
    if rounded == 0:
        return 0.0
    return float(rounded)


def fmt_px(value: float) -> str:
    text = f"{round_px(value):.4f}".rstrip("0").rstrip(".")
    if text in {"", "-0"}:
        return "0"
    return text


def px_pair(x: float, y: float) -> tuple[float, float]:
    return float(fmt_px(x)), float(fmt_px(y))
