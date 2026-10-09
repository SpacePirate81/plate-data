"""Self-checks a worker runs before the report. Any failure is a failed check."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageCms

from plate_data.errors import PlateError
from plate_data.names import ANCHORS_NAME, SIDECAR_NAME, layer_relpaths, out_dir_rel
from plate_data.validate import Order, expected_canvas, load_order

CHECK_NAMES = (
    "sidecar exact",
    "svg no text",
    "png canvas + transparent",
    "canvas matches aspect",
    "anchors within 1 px",
    "filename new",
)

WITHIN_PX = 1.0
NUMBER_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
FORBIDDEN_TAGS = {
    "text",
    "tspan",
    "textpath",
    "font",
    "altglyph",
    "glyph",
    "missing-glyph",
    "foreignobject",
    "script",
    "style",
}
TAG_RE = re.compile(
    r"<\s*(text|tspan|textPath|font|altGlyph|foreignObject|script|style)\b",
    re.IGNORECASE,
)
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"}


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str = ""

    def line(self) -> str:
        status = "pass" if self.ok else "fail"
        text = f"  {self.name}: {status}"
        if not self.ok and self.detail:
            text += "\n  " + self.detail
        return text


def difference(left, right, path: str = "$") -> str | None:
    """Return the first path where two JSON values are not exactly equal."""
    if left is None or right is None:
        return None if left is None and right is None else path
    if isinstance(left, bool) or isinstance(right, bool):
        return None if type(left) is type(right) and left == right else path
    if isinstance(left, str) or isinstance(right, str):
        return None if type(left) is str and type(right) is str and left == right else path
    if isinstance(left, int) or isinstance(right, int):
        return None if type(left) is int and type(right) is int and left == right else path
    if isinstance(left, float) or isinstance(right, float):
        return None if type(left) is float and type(right) is float and left == right else path
    if isinstance(left, list) or isinstance(right, list):
        if not isinstance(left, list) or not isinstance(right, list) or len(left) != len(right):
            return path
        for index, (item, other) in enumerate(zip(left, right)):
            found = difference(item, other, f"{path}[{index}]")
            if found:
                return found
        return None
    if isinstance(left, dict) or isinstance(right, dict):
        if not isinstance(left, dict) or not isinstance(right, dict) or set(left) != set(right):
            return path
        for key in left:
            found = difference(left[key], right[key], f"{path}.{key}")
            if found:
                return found
        return None
    return None if left == right else path


def check_sidecar_exact(order: Order, sidecar: dict) -> CheckResult:
    name = "sidecar exact"
    if not isinstance(sidecar, dict):
        return CheckResult(name, False, "sidecar.json is not an object")
    found = difference(order.approved_values, sidecar.get("approved_values"), "approved_values")
    if found:
        return CheckResult(name, False, f"approved values differ at {found}")
    if sidecar.get("prt_packet_id") != order.packet_id:
        return CheckResult(name, False, "PRT packet ID differs")
    found = difference(order.sources, sidecar.get("sources"), "sources")
    if found:
        return CheckResult(name, False, f"sources differ at {found}")
    geometry = sidecar.get("geometry")
    if not isinstance(geometry, dict):
        return CheckResult(name, False, "sidecar geometry is missing")
    for family in order.families:
        record = geometry.get(family)
        if not isinstance(record, dict):
            return CheckResult(name, False, f"geometry for {family} is missing")
        if record.get("method") != order.methods[family]:
            return CheckResult(name, False, f"geometry method for {family} differs")
        found = difference(order.inputs[family], record.get("inputs"), f"geometry.{family}.inputs")
        if found:
            return CheckResult(name, False, f"geometry inputs differ at {found}")
    if order.plate_kind == "map":
        for key in ("meters_per_pixel", "nautical_miles_per_pixel"):
            if key not in sidecar:
                return CheckResult(name, False, f"map sidecar is missing {key}")
        if sidecar.get("projection") != "EPSG:3857":
            return CheckResult(name, False, "map projection is not EPSG:3857")
    else:
        for key in ("meters_per_pixel", "nautical_miles_per_pixel", "bbox", "projection"):
            if key in sidecar:
                return CheckResult(name, False, f"orbital sidecar must not include {key}")
        for key, expected in (
            ("frame", order.frame),
            ("epoch", order.epoch),
            ("units", order.units),
        ):
            if sidecar.get(key) != expected:
                return CheckResult(name, False, f"{key} differs")
    return CheckResult(name, True)


def check_svg_no_text(svg_texts: list[tuple[str, str]]) -> CheckResult:
    name = "svg no text"
    if not svg_texts:
        return CheckResult(name, False, "no SVG files")
    for label, text in svg_texts:
        if TAG_RE.search(text):
            return CheckResult(name, False, f"{label} contains a text or font element")
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            return CheckResult(name, False, f"{label} is not well-formed XML")
        for element in root.iter():
            local = _local(element.tag)
            if local in FORBIDDEN_TAGS:
                return CheckResult(name, False, f"{label} contains <{local}>")
            for attr, value in element.attrib.items():
                attr_name = _local(attr)
                if "font" in attr_name:
                    return CheckResult(name, False, f"{label} sets {attr_name}")
                if attr_name == "style" and re.search(r"font", value, re.IGNORECASE):
                    return CheckResult(name, False, f"{label} style sets a font")
    return CheckResult(name, True)


def check_png_canvas_transparent(
    pngs: list[tuple[str, Path]],
    canvas: tuple[int, int],
) -> CheckResult:
    name = "png canvas + transparent"
    if not pngs:
        return CheckResult(name, False, "no PNG files")
    width, height = canvas
    for label, path in pngs:
        try:
            image = Image.open(path)
            image.load()
        except OSError as exc:
            return CheckResult(name, False, f"{label} is not a readable PNG ({exc})")
        if image.format != "PNG":
            return CheckResult(name, False, f"{label} is not a PNG")
        if image.size != (width, height):
            return CheckResult(
                name,
                False,
                f"{label} is {image.size[0]}x{image.size[1]}, canvas is {width}x{height}",
            )
        if image.mode != "RGBA":
            return CheckResult(name, False, f"{label} has no alpha channel (mode {image.mode})")
        if not _is_srgb(image):
            return CheckResult(name, False, f"{label} is not tagged sRGB")
        alpha_min, _alpha_max = image.getchannel("A").getextrema()
        if alpha_min != 0:
            return CheckResult(name, False, f"{label} background is not transparent")
    return CheckResult(name, True)


def check_canvas_aspect(
    aspect: str,
    svg_sizes: list[tuple[str, tuple[int, int] | None, str | None]],
    png_sizes: list[tuple[str, tuple[int, int]]],
) -> CheckResult:
    name = "canvas matches aspect"
    if aspect is None or str(aspect).strip() == "":
        aspect = "16:9"
    try:
        expected = expected_canvas(aspect)
    except PlateError as exc:
        return CheckResult(name, False, str(exc).removeprefix("STOP: "))
    if not svg_sizes or not png_sizes:
        return CheckResult(name, False, "missing SVG or PNG")
    for label, size, view_box in svg_sizes:
        if size != expected:
            got = "missing" if size is None else f"{size[0]}x{size[1]}"
            return CheckResult(
                name,
                False,
                f"{label} is {got}, aspect {aspect} requires {expected[0]}x{expected[1]}",
            )
        if not _view_box_matches(view_box, expected):
            return CheckResult(name, False, f"{label} viewBox does not match aspect {aspect}")
    for label, size in png_sizes:
        if size != expected:
            return CheckResult(
                name,
                False,
                f"{label} is {size[0]}x{size[1]}, aspect {aspect} requires {expected[0]}x{expected[1]}",
            )
    return CheckResult(name, True)


def check_anchors(anchors: list, svg_texts: list[str]) -> CheckResult:
    name = "anchors within 1 px"
    if not isinstance(anchors, list):
        return CheckResult(name, False, "anchors is not a list")
    if not anchors:
        return CheckResult(name, True, "")
    shapes = []
    for text in svg_texts:
        try:
            shapes.extend(parse_svg_shapes(text))
        except (ET.ParseError, ValueError) as exc:
            return CheckResult(name, False, f"could not read SVG geometry ({exc})")
    if not shapes:
        return CheckResult(name, False, "SVG files have no geometry")
    for anchor in anchors:
        if not isinstance(anchor, dict) or "name" not in anchor or "x" not in anchor or "y" not in anchor:
            return CheckResult(name, False, "an anchor is missing name, x, or y")
        try:
            point = (float(anchor["x"]), float(anchor["y"]))
        except (TypeError, ValueError):
            return CheckResult(name, False, f"anchor {anchor.get('name')} has a non-numeric position")
        distance = min(_distance_to_shape(point, shape) for shape in shapes)
        if distance > WITHIN_PX + 1e-6:
            return CheckResult(
                name,
                False,
                f"anchor {anchor['name']} is {distance:.4f} px from drawn geometry",
            )
    return CheckResult(name, True)


def judge_filename_new(
    expected_relpaths: list[str],
    tree_relpaths: list[str],
    historical_adds: list[str],
) -> CheckResult:
    """A layer filename may appear once, at this path, and nowhere else in history."""
    name = "filename new"
    if not expected_relpaths:
        return CheckResult(name, False, "no output filenames")
    for expected in expected_relpaths:
        basename = Path(expected).name
        tree_hits = [path for path in tree_relpaths if Path(path).name == basename]
        if tree_hits != [expected]:
            if not tree_hits:
                return CheckResult(name, False, f"{basename} is missing")
            return CheckResult(
                name,
                False,
                f"{basename} already used ({len(tree_hits)} paths in the tree)",
            )
        history_hits = [path for path in historical_adds if Path(path).name == basename]
        if len(history_hits) > 1 or (len(history_hits) == 1 and history_hits[0] != expected):
            return CheckResult(name, False, f"{basename} was used before")
    return CheckResult(name, True)


def assert_filenames_available(root: Path, expected_relpaths: list[str]) -> None:
    tree = iter_relpaths(root)
    history = git_added_paths(root)
    for expected in expected_relpaths:
        basename = Path(expected).name
        if any(Path(path).name == basename for path in tree):
            raise PlateError(f"STOP: filename already used: {basename}")
        if any(Path(path).name == basename for path in history):
            raise PlateError(f"STOP: filename already used: {basename}")


def run_checks(order_path: Path, root: Path) -> list[CheckResult]:
    order = load_order(order_path)
    root = Path(root)
    folder = root / out_dir_rel(order.control)
    svg_paths = []
    png_paths = []
    for rel in layer_relpaths(order.control, order.families, order.revision):
        path = root / rel
        if path.suffix == ".svg":
            svg_paths.append(path)
        else:
            png_paths.append(path)
    svg_texts: list[tuple[str, str]] = []
    svg_sizes = []
    for path in svg_paths:
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            svg_texts.append((path.name, text))
            svg_sizes.append((path.name, *_svg_size(text)))
        else:
            svg_sizes.append((path.name, None, None))
    png_sizes = []
    png_for_check = []
    missing_png: list[str] = []
    for path in png_paths:
        if path.is_file():
            png_for_check.append((path.name, path))
            with Image.open(path) as image:
                png_sizes.append((path.name, image.size))
        else:
            missing_png.append(path.name)
            png_sizes.append((path.name, (-1, -1)))
    sidecar_path = folder / SIDECAR_NAME
    sidecar: dict = {}
    if sidecar_path.is_file():
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    anchors_path = folder / ANCHORS_NAME
    anchors: list = []
    if anchors_path.is_file():
        payload = json.loads(anchors_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            anchors = payload.get("anchors", [])
    png_result = check_png_canvas_transparent(png_for_check, (order.width, order.height))
    if missing_png:
        png_result = CheckResult("png canvas + transparent", False, f"missing {missing_png[0]}")
    results = [
        check_sidecar_exact(order, sidecar if isinstance(sidecar, dict) else {}),
        check_svg_no_text(svg_texts),
        png_result,
        check_canvas_aspect(order.aspect, svg_sizes, png_sizes),
        check_anchors(anchors, [text for _label, text in svg_texts]),
        judge_filename_new(
            layer_relpaths(order.control, order.families, order.revision),
            iter_relpaths(root),
            git_added_paths(root),
        ),
    ]
    return results


def iter_relpaths(root: Path) -> list[str]:
    rels: list[str] = []
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in SKIP_DIRS and not name.endswith(".egg-info")
        ]
        for filename in filenames:
            rels.append(Path(dirpath, filename).relative_to(root).as_posix())
    return rels


def git_added_paths(root: Path) -> list[str]:
    try:
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "log",
                "--all",
                "--diff-filter=A",
                "--pretty=format:",
                "--name-only",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return []
    if completed.returncode != 0:
        return []
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def parse_svg_shapes(text: str) -> list[dict]:
    root = ET.fromstring(text)
    shapes: list[dict] = []
    for element in root.iter():
        local = _local(element.tag)
        attrs = {_local(key): value for key, value in element.attrib.items()}
        style = _style_map(attrs.get("style", ""))
        merged = {**style, **attrs}
        if local == "polyline":
            points = _parse_points(merged.get("points", ""))
            shapes.append({"kind": "polyline", "points": points, "filled": _filled(merged)})
        elif local == "polygon":
            points = _parse_points(merged.get("points", ""))
            shapes.append({"kind": "polygon", "points": points, "filled": _filled(merged)})
        elif local == "line":
            shapes.append(
                {
                    "kind": "segment",
                    "a": (float(merged["x1"]), float(merged["y1"])),
                    "b": (float(merged["x2"]), float(merged["y2"])),
                }
            )
        elif local == "circle":
            shapes.append(
                {
                    "kind": "circle",
                    "c": (float(merged["cx"]), float(merged["cy"])),
                    "r": float(merged["r"]),
                    "filled": _filled(merged),
                }
            )
        elif local == "rect":
            shapes.append(
                {
                    "kind": "rect",
                    "x": float(merged.get("x", "0")),
                    "y": float(merged.get("y", "0")),
                    "w": float(merged["width"]),
                    "h": float(merged["height"]),
                    "filled": _filled(merged),
                }
            )
        elif local == "path":
            points = _path_points(merged.get("d", ""))
            if len(points) >= 2:
                shapes.append({"kind": "polyline", "points": points, "filled": _filled(merged)})
    return shapes


def _distance_to_shape(point: tuple[float, float], shape: dict) -> float:
    kind = shape["kind"]
    if kind in {"polyline", "polygon"}:
        points = shape["points"]
        edge = _distance_to_polyline(point, points, closed=kind == "polygon")
        if shape.get("filled") and _point_in_ring(point, points):
            return 0.0
        return edge
    if kind == "segment":
        return _distance_to_segment(point, shape["a"], shape["b"])
    if kind == "circle":
        distance = math.hypot(point[0] - shape["c"][0], point[1] - shape["c"][1])
        if shape.get("filled"):
            return 0.0 if distance <= shape["r"] else distance - shape["r"]
        return abs(distance - shape["r"])
    if kind == "rect":
        return _distance_to_rect(point, shape)
    return math.inf


def _distance_to_polyline(point, points, closed: bool) -> float:
    if len(points) == 1:
        return math.hypot(point[0] - points[0][0], point[1] - points[0][1])
    best = math.inf
    pairs = list(zip(points, points[1:]))
    if closed and points[0] != points[-1]:
        pairs.append((points[-1], points[0]))
    for start, end in pairs:
        best = min(best, _distance_to_segment(point, start, end))
    return best


def _distance_to_segment(point, start, end) -> float:
    px, py = point
    ax, ay = start
    bx, by = end
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _distance_to_rect(point, shape) -> float:
    x, y, w, h = shape["x"], shape["y"], shape["w"], shape["h"]
    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    inside = x <= point[0] <= x + w and y <= point[1] <= y + h
    edge = _distance_to_polyline(point, corners, closed=True)
    if shape.get("filled") and inside:
        return 0.0
    return edge


def _point_in_ring(point, ring) -> bool:
    if len(ring) < 3:
        return False
    x, y = point
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        intersects = (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-30) + xi
        if intersects:
            inside = not inside
        j = i
    return inside


def _filled(attrs: dict) -> bool:
    # SVG's initial fill is black. Shapes we emit set fill explicitly.
    fill = attrs.get("fill")
    if fill is None:
        return True
    return fill.strip().lower() not in {"none", "transparent"}


def _style_map(style: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for part in style.split(";"):
        if ":" not in part:
            continue
        key, value = part.split(":", 1)
        parsed[key.strip().lower()] = value.strip()
    return parsed


def _parse_points(attr: str) -> list[tuple[float, float]]:
    numbers = [float(item) for item in NUMBER_RE.findall(attr)]
    if len(numbers) % 2:
        raise ValueError("odd coordinate count")
    return list(zip(numbers[0::2], numbers[1::2]))


def _path_points(d: str) -> list[tuple[float, float]]:
    """Absolute and relative M, L, H, V, Z only. Other commands are rejected."""
    tokens = re.findall(r"[MmLlHhVvZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", d)
    points: list[tuple[float, float]] = []
    command = None
    cx = cy = 0.0
    start: tuple[float, float] | None = None
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if re.fullmatch(r"[MmLlHhVvZz]", token):
            command = token
            index += 1
            if command in {"Z", "z"} and start is not None:
                points.append(start)
                cx, cy = start
            continue
        if command in {"M", "L"}:
            x, y = float(token), float(tokens[index + 1])
            index += 2
            points.append((x, y))
            cx, cy = x, y
            if command == "M":
                start = (x, y)
                command = "L"
        elif command in {"m", "l"}:
            x, y = cx + float(token), cy + float(tokens[index + 1])
            index += 2
            points.append((x, y))
            cx, cy = x, y
            if command == "m":
                start = (x, y)
                command = "l"
        elif command == "H":
            cx = float(token)
            index += 1
            points.append((cx, cy))
        elif command == "h":
            cx += float(token)
            index += 1
            points.append((cx, cy))
        elif command == "V":
            cy = float(token)
            index += 1
            points.append((cx, cy))
        elif command == "v":
            cy += float(token)
            index += 1
            points.append((cx, cy))
        else:
            raise ValueError(f"unsupported path command {command}")
    return points


def _svg_size(text: str) -> tuple[tuple[int, int] | None, str | None]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None, None
    width = _length(root.attrib.get("width"))
    height = _length(root.attrib.get("height"))
    if width is None or height is None:
        return None, root.attrib.get("viewBox")
    return (width, height), root.attrib.get("viewBox")


def _length(value: str | None) -> int | None:
    if value is None or not re.fullmatch(r"[+-]?\d+", value.strip()):
        return None
    return int(value)


def _view_box_matches(view_box: str | None, expected: tuple[int, int]) -> bool:
    if not view_box:
        return False
    parts = view_box.replace(",", " ").split()
    if len(parts) != 4:
        return False
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        return False
    return numbers == [0.0, 0.0, float(expected[0]), float(expected[1])]


def _is_srgb(image: Image.Image) -> bool:
    icc = image.info.get("icc_profile")
    if not icc:
        return False
    try:
        profile = ImageCms.ImageCmsProfile(BytesIO(icc))
        description = ImageCms.getProfileDescription(profile) or ""
    except Exception:
        return False
    return "srgb" in description.lower()


def _local(tag: str) -> str:
    if "}" in tag:
        tag = tag.split("}", 1)[1]
    return tag.lower()


def format_results(results: list[CheckResult]) -> str:
    return "\n".join(result.line() for result in results) + "\n"
