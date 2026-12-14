"""Work-order checks. Missing or disagreeing inputs stop the renderer."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from plate_data.errors import PlateError
from plate_data.names import CONTROL_RE, canonical_family
from plate_data.project import MERCATOR_LIMIT_DEG

# Spec v1 defaults. A width does not scale the other width's set.
# 2160-wide set confirmed by Stellar Oct 8, 2026, 11:37 PM ET.
DEFAULT_STROKES_3840 = {
    "track": {"width": 6},
    "projected": {"width": 4, "dash": 16, "gap": 12},
    "points": {"diameter": 18},
    "axes": {"width": 2},
}
DEFAULT_STROKES_2160 = {
    "track": {"width": 4},
    "projected": {"width": 3, "dash": 10, "gap": 8},
    "points": {"diameter": 12},
    "axes": {"width": 2},
}
STROKE_DEFAULTS_BY_WIDTH = {
    3840: DEFAULT_STROKES_3840,
    2160: DEFAULT_STROKES_2160,
}

STROKE_FIELDS = {
    "track": ("width",),
    "projected": ("width", "dash", "gap"),
    "points": ("diameter",),
    "axes": ("width",),
}

LINE_METHODS = {
    "mercator_straight_segments",
    "spherical_great_circle",
    "straight_segments",
    "keplerian_ellipse",
}
POINT_METHODS = {"mercator_points", "view_points"}
MAP_METHODS = {
    "mercator_straight_segments",
    "spherical_great_circle",
    "mercator_points",
    "mercator_polygons",
    "osm_vector",
    "axis_ticks",
    "axis_grid",
}
ORBIT_METHODS = {
    "straight_segments",
    "view_points",
    "keplerian_ellipse",
    "axis_ticks",
    "axis_grid",
}

FAMILY_METHODS = {
    "track": LINE_METHODS,
    "projected": LINE_METHODS,
    "points": POINT_METHODS,
    "axes": {"axis_ticks", "axis_grid"},
    "basemap": {"mercator_polygons", "osm_vector"},
}

CANVAS = {"16:9": (3840, 2160), "9:16": (2160, 3840)}


@dataclass
class Order:
    raw: dict
    path: Path
    control: str
    revision: int | None
    aspect: str
    width: int
    height: int
    plate_kind: str
    packet_id: str
    sources: list
    approved_values: dict
    families: list[str]
    hexes: dict[str, str]
    strokes: dict[str, dict]
    stroke_source: dict[str, str]
    methods: dict[str, str]
    inputs: dict[str, dict]
    key_points: list
    map_bbox: list | None = None
    center_latitude: int | float | None = None
    projection: str | None = None
    frame: str | None = None
    view_angle: dict | None = None
    epoch: str | None = None
    units: str | None = None
    window: dict | None = None
    test_data: bool = False
    disclaimer: str | None = None


def load_order(path: Path) -> Order:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PlateError(f"STOP: cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PlateError(f"STOP: {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise PlateError("STOP: the work order must be a JSON object.")
    return validate(data, path)


def expected_canvas(aspect: str) -> tuple[int, int]:
    try:
        return CANVAS[aspect]
    except KeyError as exc:
        raise PlateError("STOP: aspect must be 16:9, 9:16, or blank.") from exc


def validate(data: dict, path: Path | None = None) -> Order:
    control = data.get("control")
    if not isinstance(control, str) or not CONTROL_RE.fullmatch(control):
        raise PlateError(
            "STOP: control number is missing. Expected TOPIC-IMG-MMDD, "
            "for example EXAMPLE-IMG-0000."
        )
    revision = _revision(data)
    aspect = _aspect(data)
    width, height = _canvas(data, aspect)
    packet_id = data.get("prt_packet_id")
    if not isinstance(packet_id, str) or not packet_id.strip():
        raise PlateError("STOP: PRT packet ID is missing.")
    sources = data.get("sources")
    if (
        not isinstance(sources, list)
        or not sources
        or not all(isinstance(item, str) and item.strip() for item in sources)
    ):
        raise PlateError("STOP: the source list is missing.")
    approved = data.get("approved_values")
    if not isinstance(approved, dict) or not approved:
        raise PlateError("STOP: approved values are missing.")
    plate_kind = data.get("plate_kind")
    if plate_kind not in {"map", "orbital", "trajectory"}:
        raise PlateError("STOP: plate kind is missing. Expected map, orbital, or trajectory.")
    families = _families(data)
    hexes = _hexes(data, families)
    methods, inputs = _methods(data, families, plate_kind)
    map_bbox = None
    center = None
    projection = None
    frame = view_angle = epoch = units = window = None
    if plate_kind == "map":
        map_bbox, center, projection = _map_fields(data, approved, methods, inputs)
    else:
        frame, view_angle, epoch, units, window = _orbit_fields(data, approved)
    strokes, stroke_source = _strokes(data, families, methods, width)
    key_points = _key_points(data, plate_kind, families, methods)
    test_data = data.get("test_data") is True
    disclaimer = data.get("disclaimer") if isinstance(data.get("disclaimer"), str) else None
    return Order(
        raw=data,
        path=path or Path("-"),
        control=control,
        revision=revision,
        aspect=aspect,
        width=width,
        height=height,
        plate_kind=plate_kind,
        packet_id=packet_id,
        sources=sources,
        approved_values=approved,
        families=families,
        hexes=hexes,
        strokes=strokes,
        stroke_source=stroke_source,
        methods=methods,
        inputs=inputs,
        key_points=key_points,
        map_bbox=map_bbox,
        center_latitude=center,
        projection=projection,
        frame=frame,
        view_angle=view_angle,
        epoch=epoch,
        units=units,
        window=window,
        test_data=test_data,
        disclaimer=disclaimer,
    )


def _revision(data: dict) -> int | None:
    if "revision" not in data or data["revision"] is None:
        return None
    revision = data["revision"]
    if isinstance(revision, bool) or not isinstance(revision, int) or revision < 2:
        raise PlateError(
            "STOP: revision must be omitted, null, or an integer 2 or greater (-r2, -r3, ...)."
        )
    return revision


def _aspect(data: dict) -> str:
    if "aspect" not in data or data["aspect"] is None or str(data["aspect"]).strip() == "":
        return "16:9"
    aspect = data["aspect"]
    if aspect not in CANVAS:
        raise PlateError("STOP: aspect must be 16:9, 9:16, or blank.")
    if aspect == "9:16":
        reason = data.get("aspect_reason")
        if not isinstance(reason, str) or not reason.strip():
            raise PlateError("STOP: aspect is 9:16 but no one-line reason was given.")
        if "\n" in reason or "\r" in reason:
            raise PlateError("STOP: the 9:16 aspect reason must be one line.")
    return aspect


def _canvas(data: dict, aspect: str) -> tuple[int, int]:
    canvas = data.get("canvas")
    if not isinstance(canvas, dict) or "width" not in canvas or "height" not in canvas:
        raise PlateError("STOP: canvas is missing.")
    width = canvas["width"]
    height = canvas["height"]
    if isinstance(width, bool) or not isinstance(width, int) or isinstance(height, bool) or not isinstance(height, int):
        raise PlateError("STOP: canvas width and height must be integers.")
    expected = expected_canvas(aspect)
    if (width, height) != expected:
        raise PlateError(
            f"STOP: canvas is {width}x{height} but aspect {aspect} requires "
            f"{expected[0]}x{expected[1]}."
        )
    return width, height


def _families(data: dict) -> list[str]:
    raw = data.get("families")
    if not isinstance(raw, list) or not raw:
        raise PlateError("STOP: no data families were named.")
    families: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            raise PlateError("STOP: a data family name must be a string.")
        canonical = canonical_family(item)
        if canonical in families:
            raise PlateError(f"STOP: data family {canonical!r} is named more than once.")
        families.append(canonical)
    return families


def _hexes(data: dict, families: list[str]) -> dict[str, str]:
    raw = data.get("hexes")
    if not isinstance(raw, dict):
        raise PlateError(
            "STOP: hexes are missing. The renderer does not pick a color."
        )
    hexes: dict[str, str] = {}
    for family in families:
        # Accept the canonical key or the original alias keys.
        value = _hex_for(raw, family)
        if value is None:
            raise PlateError(
                f"STOP: family {family!r} has no hex. The renderer does not pick a color."
            )
        if not isinstance(value, str) or len(value) != 7 or not _hex_ok(value):
            raise PlateError(
                f"STOP: hex for {family!r} must be #RRGGBB from the brief. "
                "The renderer does not pick a color."
            )
        hexes[family] = value
    return hexes


def _hex_for(raw: dict, family: str) -> str | None:
    aliases = [family]
    if family == "projected":
        aliases += ["projected dotted line", "projected_dotted_line"]
    if family == "axes":
        aliases += ["axes/scale", "axes_scale"]
    for alias in aliases:
        if alias in raw:
            return raw[alias]
    return None


def _hex_ok(value: str) -> bool:
    if not value.startswith("#"):
        return False
    digits = value[1:]
    return all(ch in "0123456789abcdefABCDEF" for ch in digits)


def _methods(data: dict, families: list[str], plate_kind: str) -> tuple[dict[str, str], dict[str, dict]]:
    raw = data.get("geometry")
    if not isinstance(raw, dict):
        raise PlateError("STOP: geometry method is missing.")
    allowed_plate = MAP_METHODS if plate_kind == "map" else ORBIT_METHODS
    methods: dict[str, str] = {}
    inputs: dict[str, dict] = {}
    for family in families:
        spec = _geom_for(raw, family)
        if not isinstance(spec, dict) or not isinstance(spec.get("method"), str) or not spec["method"].strip():
            raise PlateError(f"STOP: family {family!r} has no geometry method.")
        method = spec["method"]
        if method not in allowed_plate:
            raise PlateError(
                f"STOP: geometry method {method!r} is not used on a {plate_kind} plate."
            )
        if method not in FAMILY_METHODS[family]:
            raise PlateError(
                f"STOP: geometry method {method!r} cannot draw the {family} family."
            )
        if not isinstance(spec.get("inputs"), dict):
            raise PlateError(f"STOP: geometry method {method!r} has no inputs.")
        _require_method_inputs(method, spec["inputs"])
        methods[family] = method
        inputs[family] = spec["inputs"]
    return methods, inputs


def _geom_for(raw: dict, family: str) -> dict | None:
    aliases = [family]
    if family == "projected":
        aliases += ["projected dotted line", "projected_dotted_line"]
    if family == "axes":
        aliases += ["axes/scale", "axes_scale"]
    for alias in aliases:
        if alias in raw:
            return raw[alias]
    return None


def _require_method_inputs(method: str, inputs: dict) -> None:
    if method == "spherical_great_circle":
        segments = inputs.get("segments_between")
        if isinstance(segments, bool) or not isinstance(segments, int) or segments < 1:
            raise PlateError(
                "STOP: spherical_great_circle inputs need segments_between, an integer of 1 or more."
            )
    if method == "keplerian_ellipse":
        samples = inputs.get("samples")
        if isinstance(samples, bool) or not isinstance(samples, int) or samples < 8:
            raise PlateError(
                "STOP: keplerian_ellipse inputs need samples, an integer of 8 or more."
            )
        e = inputs.get("e")
        if isinstance(e, bool) or not isinstance(e, (int, float)) or not (0 <= float(e) < 1):
            raise PlateError("STOP: eccentricity e must be at least 0 and less than 1.")
    if method == "axis_ticks":
        length = inputs.get("tick_length_px")
        if isinstance(length, bool) or not isinstance(length, (int, float)) or float(length) <= 0:
            raise PlateError("STOP: axis_ticks inputs need tick_length_px greater than zero.")


def _map_fields(data, approved, methods, inputs):
    raw = data.get("map")
    if not isinstance(raw, dict):
        raise PlateError("STOP: map plate is missing the shared bbox.")
    bbox = raw.get("bbox")
    if not isinstance(bbox, list) or len(bbox) != 4:
        raise PlateError("STOP: map plate is missing the shared bbox.")
    if any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in bbox):
        raise PlateError("STOP: map bbox must be west, south, east, north as numbers.")
    west, south, east, north = bbox
    if not (float(west) < float(east) and float(south) < float(north)):
        raise PlateError("STOP: map bbox must have west < east and south < north.")
    if abs(float(south)) >= MERCATOR_LIMIT_DEG or abs(float(north)) >= MERCATOR_LIMIT_DEG:
        raise PlateError("STOP: map bbox latitude is outside the Web Mercator range.")
    if "center_latitude" not in raw:
        raise PlateError("STOP: map plate is missing center latitude for m/px and nm/px.")
    center = raw["center_latitude"]
    if isinstance(center, bool) or not isinstance(center, (int, float)) or not math.isfinite(float(center)):
        raise PlateError("STOP: map plate is missing center latitude for m/px and nm/px.")
    if abs(float(center)) >= MERCATOR_LIMIT_DEG:
        raise PlateError("STOP: center latitude is outside the Web Mercator range.")
    if not (float(south) <= float(center) <= float(north)):
        raise PlateError("STOP: center latitude is outside the shared bbox.")
    projection = raw.get("projection", "EPSG:3857")
    if projection != "EPSG:3857":
        raise PlateError(
            "STOP: map plates use EPSG:3857. The order names a different projection."
        )
    _disagree_map(approved, bbox, center)
    for family, method in methods.items():
        if method in {"axis_ticks", "axis_grid"}:
            _axis_matches_bbox(inputs[family], bbox)
        if method == "osm_vector" and "bbox" in inputs[family]:
            other = inputs[family]["bbox"]
            if not _same_seq(other, bbox):
                raise PlateError("STOP: OSM bbox and the shared map bbox disagree.")
    return list(bbox), center, projection


def _axis_matches_bbox(axis_inputs: dict, bbox: list) -> None:
    keys = ("lon_min", "lat_min", "lon_max", "lat_max")
    if any(key not in axis_inputs for key in keys):
        raise PlateError("STOP: axis range is missing lon_min, lon_max, lat_min, and lat_max.")
    compared = [
        axis_inputs["lon_min"],
        axis_inputs["lat_min"],
        axis_inputs["lon_max"],
        axis_inputs["lat_max"],
    ]
    # bbox is west, south, east, north == lon_min, lat_min, lon_max, lat_max
    if not _same_seq(compared, bbox):
        raise PlateError("STOP: axis range and the shared bbox disagree.")


def _orbit_fields(data, approved):
    frame = _required_text(data.get("frame"), "frame")
    epoch = _required_text(data.get("epoch"), "epoch")
    units = _required_text(data.get("units"), "units")
    view_angle = data.get("view_angle")
    if not isinstance(view_angle, dict):
        raise PlateError(
            "STOP: orbital or trajectory plate is missing view angle. "
            "It needs azimuth_deg and elevation_deg. The renderer will not assume a view."
        )
    for key in ("azimuth_deg", "elevation_deg"):
        value = view_angle.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise PlateError(
                "STOP: orbital or trajectory plate is missing view angle. "
                "It needs azimuth_deg and elevation_deg. The renderer will not assume a view."
            )
    window = data.get("window")
    if not isinstance(window, dict):
        raise PlateError(
            "STOP: orbital or trajectory plate is missing window "
            "(x_min, x_max, y_min, y_max in the stated units). "
            "The renderer will not invent a plot scale."
        )
    for key in ("x_min", "x_max", "y_min", "y_max"):
        value = window.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise PlateError(
                "STOP: orbital or trajectory plate is missing window "
                "(x_min, x_max, y_min, y_max in the stated units). "
                "The renderer will not invent a plot scale."
            )
    if float(window["x_min"]) >= float(window["x_max"]) or float(window["y_min"]) >= float(window["y_max"]):
        raise PlateError("STOP: window min must be less than window max.")
    _disagree_orbit(approved, frame, view_angle, epoch, units, window)
    return frame, view_angle, epoch, units, window


def _required_text(value, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlateError(f"STOP: orbital or trajectory plate is missing {label}.")
    return value


def _disagree_map(approved: dict, bbox: list, center) -> None:
    if "bbox" in approved and not _same_seq(approved["bbox"], bbox):
        raise PlateError("STOP: approved bbox and the map bbox disagree.")
    if "center_latitude" in approved and not _same_number(approved["center_latitude"], center):
        raise PlateError("STOP: approved center latitude and the map center latitude disagree.")


def _disagree_orbit(approved, frame, view_angle, epoch, units, window) -> None:
    for label, brief in (("frame", frame), ("epoch", epoch), ("units", units)):
        if label in approved and approved[label] != brief:
            raise PlateError(f"STOP: approved {label} and the brief disagree.")
    if "view_angle" in approved and not _exact(approved["view_angle"], view_angle):
        raise PlateError("STOP: approved view angle and the brief disagree.")
    if "window" in approved and not _same_window(approved["window"], window):
        raise PlateError("STOP: approved window and the brief disagree.")


def _strokes(data, families, methods, width: int):
    raw = data.get("strokes")
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise PlateError("STOP: strokes must be an object when present.")
    strokes: dict[str, dict] = {}
    source: dict[str, str] = {}
    missing: list[str] = []
    defaults = STROKE_DEFAULTS_BY_WIDTH.get(width)
    for family in families:
        if family == "basemap" and methods[family] == "mercator_polygons":
            continue
        if family == "basemap" and methods[family] == "osm_vector":
            given = _stroke_for(raw, family)
            if not isinstance(given, dict) or "width" not in given:
                raise PlateError(
                    "STOP: osm_vector basemap requires strokes.basemap.width. "
                    "There is no default basemap stroke."
                )
            strokes[family] = {"width": _positive(given["width"], "strokes.basemap.width")}
            source[family] = "override"
            continue
        fields = STROKE_FIELDS.get(family)
        if fields is None:
            continue
        given = _stroke_for(raw, family)
        if defaults is not None:
            resolved = dict(defaults[family])
            if isinstance(given, dict):
                unknown = set(given) - set(fields)
                if unknown:
                    raise PlateError(
                        f"STOP: unknown stroke field on {family}: {', '.join(sorted(unknown))}."
                    )
                for name in fields:
                    if name in given:
                        resolved[name] = _positive(given[name], f"strokes.{family}.{name}")
                source[family] = "override"
            else:
                source[family] = "default"
            strokes[family] = resolved
        else:
            if not isinstance(given, dict) or any(name not in given for name in fields):
                missing.append(family)
                continue
            unknown = set(given) - set(fields)
            if unknown:
                raise PlateError(
                    f"STOP: unknown stroke field on {family}: {', '.join(sorted(unknown))}."
                )
            strokes[family] = {
                name: _positive(given[name], f"strokes.{family}.{name}") for name in fields
            }
            source[family] = "override"
    if missing:
        raise PlateError(
            f"STOP: canvas width is {width}. "
            f"Stroke overrides are required for: {', '.join(missing)}. "
            "The 3840 and 2160 defaults are not scaled to this width."
        )
    return strokes, source


def _stroke_for(raw: dict, family: str):
    aliases = [family]
    if family == "projected":
        aliases += ["projected dotted line", "projected_dotted_line"]
    if family == "axes":
        aliases += ["axes/scale", "axes_scale"]
    for alias in aliases:
        if alias in raw:
            return raw[alias]
    return None


def _positive(value, label: str):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise PlateError(f"STOP: {label} must be a finite number.")
    if float(value) <= 0:
        raise PlateError(f"STOP: {label} must be greater than zero.")
    return value


def _key_points(data, plate_kind: str, families: list[str], methods: dict[str, str]) -> list:
    if "key_points" not in data or data["key_points"] is None:
        return []
    raw = data["key_points"]
    if not isinstance(raw, list):
        raise PlateError("STOP: key_points must be a list when present.")
    names: set[str] = set()
    kepler_families = [family for family, method in methods.items() if method == "keplerian_ellipse"]
    for index, point in enumerate(raw):
        if not isinstance(point, dict) or not isinstance(point.get("name"), str) or not point["name"].strip():
            raise PlateError(f"STOP: key point {index} is missing a name.")
        if point["name"] in names:
            raise PlateError(f"STOP: key point {point['name']!r} is named more than once.")
        names.add(point["name"])
        if plate_kind == "map":
            if "lon" not in point or "lat" not in point:
                raise PlateError(f"STOP: key point {point['name']!r} is missing lon and lat.")
        else:
            has_xy = "x" in point and "y" in point
            has_ta = "true_anomaly_deg" in point
            if has_xy and has_ta:
                raise PlateError(
                    f"STOP: key point {point['name']!r} has both x,y and a true anomaly."
                )
            if not has_xy and not has_ta:
                raise PlateError(
                    f"STOP: key point {point['name']!r} needs x and y in view-plane units, "
                    "or a true anomaly."
                )
            if has_ta:
                if len(kepler_families) > 1 and point.get("family") not in kepler_families:
                    raise PlateError(
                        f"STOP: key point {point['name']!r} needs a family. "
                        "More than one Keplerian method is named."
                    )
                if len(kepler_families) == 0:
                    raise PlateError(
                        f"STOP: key point {point['name']!r} gives a true anomaly, "
                        "but no keplerian_ellipse method is named."
                    )
                if point.get("family") is not None and point.get("family") not in families:
                    raise PlateError(
                        f"STOP: key point {point['name']!r} names a family that is not drawn."
                    )
    return raw


def _same_number(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    return False


def _same_seq(a, b) -> bool:
    if not isinstance(a, (list, tuple)) or not isinstance(b, (list, tuple)):
        return False
    if len(a) != len(b):
        return False
    return all(_same_number(left, right) for left, right in zip(a, b))


def _same_window(a, b) -> bool:
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    keys = ("x_min", "x_max", "y_min", "y_max")
    return all(key in a and key in b and _same_number(a[key], b[key]) for key in keys)


def _exact(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return False
        return all(_exact(a[key], b[key]) for key in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_exact(left, right) for left, right in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return _same_number(a, b)
    return a == b
