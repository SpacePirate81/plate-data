"""Geometry from approved inputs. Samples of a named method are drawing only."""

from __future__ import annotations

import math
from dataclasses import dataclass

from plate_data.errors import PlateError
from plate_data.project import (
    WindowView,
    eccentric_from_true,
    perifocal_xy,
    rotate_perifocal,
    view_xy,
)
from plate_data.osm import parse_overpass

MAX_VERTICES = 5000

PROCEDURES = {
    "mercator_straight_segments": (
        "Straight segments in EPSG:3857 between the approved fixes, in the given order. "
        "Longitude is not wrapped. No positions are added to the approved values."
    ),
    "spherical_great_circle": (
        "Spherical great-circle arcs between consecutive approved waypoints. "
        "The sphere radius is the WGS84 semi-major axis, a constant of this method. "
        "Samples are drawing geometry only and are not approved values."
    ),
    "mercator_points": (
        "Each approved point is projected to EPSG:3857 and drawn as a filled circle."
    ),
    "mercator_polygons": (
        "Approved rings are projected to EPSG:3857 and filled. "
        "A ring is closed by repeating its first vertex when the input is not already closed. "
        "That repeat is not a new approved value."
    ),
    "osm_vector": (
        "OSM ways inside the shared bbox, projected to EPSG:3857. "
        "No names, labels, credits, or scale marks are drawn."
    ),
    "straight_segments": (
        "Straight segments in the view plane between the approved fixes, in the given order."
    ),
    "view_points": (
        "Each approved view-plane point is drawn as a filled circle."
    ),
    "keplerian_ellipse": (
        "Ellipse from the approved Keplerian elements in the perifocal frame, "
        "rotated by the approved angles into the stated frame, then projected by the stated view angle. "
        "Samples are drawing geometry only. A named true-anomaly key point is included on the path."
    ),
    "axis_ticks": (
        "Tick marks at start + i * interval across the approved range. "
        "The interval and the range are the approved inputs. Tick length is a drawing input, not a data value."
    ),
    "axis_grid": (
        "Grid lines at start + i * interval across the approved range. "
        "The interval and the range are the approved inputs."
    ),
}


@dataclass(frozen=True)
class PolylineGeom:
    points: list[tuple[float, float]]


@dataclass(frozen=True)
class PointGeom:
    x: float
    y: float


@dataclass(frozen=True)
class PolygonGeom:
    points: list[tuple[float, float]]


@dataclass(frozen=True)
class SegmentGeom:
    x1: float
    y1: float
    x2: float
    y2: float


Geom = PolylineGeom | PointGeom | PolygonGeom | SegmentGeom


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PlateError(f"STOP: {label} must be a finite number.")
    if isinstance(value, float) and not math.isfinite(value):
        raise PlateError(f"STOP: {label} must be a finite number.")
    return float(value)


def _ticks(start: object, stop: object, interval: object, label: str) -> list[float]:
    from decimal import Decimal

    def as_decimal(value: object, name: str) -> Decimal:
        if value is None:
            raise PlateError(f"STOP: {name} is missing.")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise PlateError(f"STOP: {name} must be a finite number.")
        if isinstance(value, float) and not math.isfinite(value):
            raise PlateError(f"STOP: {name} must be a finite number.")
        if isinstance(value, int):
            return Decimal(value)
        return Decimal(repr(value))

    origin = as_decimal(start, label)
    end = as_decimal(stop, label)
    step = as_decimal(interval, label)
    if step <= 0:
        raise PlateError(f"STOP: {label} interval must be greater than zero.")
    if end < origin:
        raise PlateError(f"STOP: {label} max is less than min.")
    values: list[float] = []
    index = 0
    while True:
        current = origin + step * index
        if current > end:
            break
        values.append(float(current))
        index += 1
        if index > MAX_VERTICES:
            raise PlateError(
                f"STOP: {label} interval produces more than {MAX_VERTICES} lines. "
                "The renderer will not thin them."
            )
    if not values:
        raise PlateError(f"STOP: {label} produced no ticks.")
    return values


def _lonlat_list(records: object, label: str) -> list[tuple[float, float]]:
    if not isinstance(records, list) or not records:
        raise PlateError(f"STOP: {label} is missing.")
    points: list[tuple[float, float]] = []
    for index, record in enumerate(records):
        if isinstance(record, dict) and "lon" in record and "lat" in record:
            lon = _number(record["lon"], f"{label}[{index}].lon")
            lat = _number(record["lat"], f"{label}[{index}].lat")
        elif (
            isinstance(record, (list, tuple))
            and len(record) == 2
        ):
            lon = _number(record[0], f"{label}[{index}] lon")
            lat = _number(record[1], f"{label}[{index}] lat")
        else:
            raise PlateError(f"STOP: {label}[{index}] needs lon and lat.")
        points.append((lon, lat))
    return points


def _xy_list(records: object, label: str) -> list[tuple[float, float]]:
    if not isinstance(records, list) or not records:
        raise PlateError(f"STOP: {label} is missing.")
    points: list[tuple[float, float]] = []
    for index, record in enumerate(records):
        if not isinstance(record, dict) or "x" not in record or "y" not in record:
            raise PlateError(f"STOP: {label}[{index}] needs x and y.")
        points.append(
            (
                _number(record["x"], f"{label}[{index}].x"),
                _number(record["y"], f"{label}[{index}].y"),
            )
        )
    return points


def _no_dateline_jump(lonlats: list[tuple[float, float]]) -> None:
    previous: float | None = None
    for lon, _lat in lonlats:
        if previous is not None and abs(lon - previous) > 180:
            raise PlateError(
                "STOP: a segment crosses more than 180 degrees of longitude. "
                "The renderer will not wrap the antimeridian. Split the fixes in the brief."
            )
        previous = lon


def _guard_count(count: int, label: str) -> None:
    if count > MAX_VERTICES:
        raise PlateError(
            f"STOP: {label} exceeds {MAX_VERTICES} vertices. The renderer will not thin them."
        )


def _project_lonlats(lonlats: list[tuple[float, float]], project) -> list[tuple[float, float]]:
    return [project(lon, lat) for lon, lat in lonlats]


def _close_ring(coords: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if coords[0] != coords[-1]:
        return coords + [coords[0]]
    return list(coords)


def _slerp(
    start: tuple[float, float],
    end: tuple[float, float],
    fraction: float,
) -> tuple[float, float]:
    def unit(lon: float, lat: float) -> tuple[float, float, float]:
        lon_r = math.radians(lon)
        lat_r = math.radians(lat)
        cos_lat = math.cos(lat_r)
        return (cos_lat * math.cos(lon_r), cos_lat * math.sin(lon_r), math.sin(lat_r))

    def to_lonlat(vector: tuple[float, float, float]) -> tuple[float, float]:
        x, y, z = vector
        return (
            math.degrees(math.atan2(y, x)),
            math.degrees(math.atan2(z, math.hypot(x, y))),
        )

    a = unit(*start)
    b = unit(*end)
    dot = max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))
    if dot > 0.999999:
        return start if fraction < 1 else end
    if dot < -0.999999:
        raise PlateError(
            "STOP: great-circle waypoints are antipodal. "
            "The renderer will not pick a path between them."
        )
    omega = math.acos(dot)
    sin_omega = math.sin(omega)
    scale_a = math.sin((1.0 - fraction) * omega) / sin_omega
    scale_b = math.sin(fraction * omega) / sin_omega
    blended = (
        scale_a * a[0] + scale_b * b[0],
        scale_a * a[1] + scale_b * b[1],
        scale_a * a[2] + scale_b * b[2],
    )
    return to_lonlat(blended)


def _inward(
    edge: tuple[float, float],
    toward: tuple[float, float],
    length_px: float,
) -> tuple[float, float]:
    dx = toward[0] - edge[0]
    dy = toward[1] - edge[1]
    norm = math.hypot(dx, dy)
    if norm == 0:
        raise PlateError("STOP: tick direction is undefined.")
    scale = length_px / norm
    return (edge[0] + dx * scale, edge[1] + dy * scale)


def build_geoms(
    plate_kind: str,
    method: str,
    inputs: dict,
    project,
    *,
    window: WindowView | None = None,
    view_angle: dict | None = None,
    key_points: list | None = None,
    family: str | None = None,
    osm_payload: dict | None = None,
) -> list[Geom]:
    if method == "mercator_straight_segments":
        lonlats = _lonlat_list(inputs.get("fixes"), "fixes")
        if len(lonlats) < 2:
            raise PlateError("STOP: mercator_straight_segments needs at least two fixes.")
        _no_dateline_jump(lonlats)
        return [PolylineGeom(_project_lonlats(lonlats, project))]

    if method == "spherical_great_circle":
        lonlats = _lonlat_list(inputs.get("waypoints"), "waypoints")
        if len(lonlats) < 2:
            raise PlateError("STOP: spherical_great_circle needs at least two waypoints.")
        segments = inputs.get("segments_between")
        if isinstance(segments, bool) or not isinstance(segments, int) or segments < 1:
            raise PlateError(
                "STOP: spherical_great_circle inputs need segments_between, an integer of 1 or more."
            )
        _guard_count((len(lonlats) - 1) * segments + 1, "great-circle samples")
        sampled: list[tuple[float, float]] = [lonlats[0]]
        for start, end in zip(lonlats, lonlats[1:]):
            for step in range(1, segments):
                sampled.append(_slerp(start, end, step / segments))
            sampled.append(end)
        _no_dateline_jump(sampled)
        return [PolylineGeom(_project_lonlats(sampled, project))]

    if method == "mercator_points":
        lonlats = _lonlat_list(inputs.get("points"), "points")
        return [PointGeom(*project(lon, lat)) for lon, lat in lonlats]

    if method == "mercator_polygons":
        rings = inputs.get("rings")
        if not isinstance(rings, list) or not rings:
            raise PlateError("STOP: mercator_polygons inputs need rings.")
        geoms: list[Geom] = []
        for index, ring in enumerate(rings):
            lonlats = _lonlat_list(ring, f"rings[{index}]")
            if len(lonlats) < 3:
                raise PlateError(f"STOP: rings[{index}] needs at least three positions.")
            _no_dateline_jump(lonlats)
            closed = _close_ring(lonlats)
            geoms.append(PolygonGeom(_project_lonlats(closed, project)))
        return geoms

    if method == "osm_vector":
        if osm_payload is None:
            raise PlateError("STOP: OSM basemap payload is missing.")
        polygons, lines = parse_overpass(osm_payload)
        if not polygons and not lines:
            raise PlateError(
                "STOP: OSM basemap returned no ways. The renderer will not invent a basemap."
            )
        geoms = []
        for ring in polygons:
            _no_dateline_jump(ring)
            geoms.append(PolygonGeom(_project_lonlats(_close_ring(ring), project)))
        for line in lines:
            _no_dateline_jump(line)
            geoms.append(PolylineGeom(_project_lonlats(line, project)))
        _guard_count(sum(len(getattr(g, "points", [])) for g in geoms), "OSM vertices")
        return geoms

    if method == "straight_segments":
        points = _xy_list(inputs.get("fixes"), "fixes")
        if len(points) < 2:
            raise PlateError("STOP: straight_segments needs at least two fixes.")
        if window is None:
            raise PlateError("STOP: orbital plate is missing window.")
        return [PolylineGeom([window.to_px(x, y) for x, y in points])]

    if method == "view_points":
        points = _xy_list(inputs.get("points"), "points")
        if window is None:
            raise PlateError("STOP: orbital plate is missing window.")
        return [PointGeom(*window.to_px(x, y)) for x, y in points]

    if method == "keplerian_ellipse":
        return [_kepler_polyline(inputs, window, view_angle, key_points or [], family)]

    if method == "axis_grid":
        return _axis_lines(plate_kind, inputs, project, window, ticks_only=False)

    if method == "axis_ticks":
        return _axis_lines(plate_kind, inputs, project, window, ticks_only=True)

    raise PlateError(f"STOP: unknown geometry method {method!r}.")


def ellipse_elements(inputs: dict) -> tuple[float, float, float, float, float]:
    a = _number(inputs.get("a"), "a")
    e = _number(inputs.get("e"), "e")
    if a <= 0:
        raise PlateError("STOP: semi-major axis a must be greater than zero.")
    if e < 0 or e >= 1:
        raise PlateError("STOP: eccentricity e must be at least 0 and less than 1.")
    return (
        a,
        e,
        _number(inputs.get("i_deg"), "i_deg"),
        _number(inputs.get("raan_deg"), "raan_deg"),
        _number(inputs.get("argp_deg"), "argp_deg"),
    )


def ellipse_pixel(inputs: dict, view_angle: dict, window: WindowView, eccentric_anomaly: float) -> tuple[float, float]:
    """One point on the approved ellipse, in canvas pixels."""
    a, e, inc, raan, argp = ellipse_elements(inputs)
    azimuth = _number(view_angle.get("azimuth_deg"), "view_angle.azimuth_deg")
    elevation = _number(view_angle.get("elevation_deg"), "view_angle.elevation_deg")
    xp, yp = perifocal_xy(a, e, eccentric_anomaly)
    xyz = rotate_perifocal(xp, yp, raan, inc, argp)
    sx, sy = view_xy(xyz, azimuth, elevation)
    return window.to_px(sx, sy)


def true_anomaly_pixel(inputs: dict, view_angle: dict, window: WindowView, true_anomaly_deg: float) -> tuple[float, float]:
    _a, e, _inc, _raan, _argp = ellipse_elements(inputs)
    anomaly = eccentric_from_true(e, true_anomaly_deg) % (2.0 * math.pi)
    return ellipse_pixel(inputs, view_angle, window, anomaly)


def _kepler_polyline(inputs, window, view_angle, key_points, family) -> PolylineGeom:
    if window is None or view_angle is None:
        raise PlateError("STOP: orbital plate is missing view angle or window.")
    _a, e, _inc, _raan, _argp = ellipse_elements(inputs)
    samples = inputs.get("samples")
    if isinstance(samples, bool) or not isinstance(samples, int) or samples < 8:
        raise PlateError("STOP: keplerian_ellipse inputs need samples, an integer of 8 or more.")
    _guard_count(samples + len(key_points) + 1, "keplerian samples")
    anomalies = [2.0 * math.pi * index / samples for index in range(samples)]
    for key_point in key_points:
        if not isinstance(key_point, dict):
            continue
        if key_point.get("family") not in (None, family):
            continue
        if "true_anomaly_deg" not in key_point:
            continue
        true_anomaly = _number(key_point["true_anomaly_deg"], "true_anomaly_deg")
        anomalies.append(eccentric_from_true(e, true_anomaly) % (2.0 * math.pi))
    anomalies = sorted(set(round(angle, 12) for angle in anomalies))
    pixels = [ellipse_pixel(inputs, view_angle, window, anomaly) for anomaly in anomalies]
    pixels.append(pixels[0])
    return PolylineGeom(pixels)


def _axis_lines(plate_kind, inputs, project, window, *, ticks_only: bool) -> list[Geom]:
    length = None
    if ticks_only:
        length = _number(inputs.get("tick_length_px"), "tick_length_px")
        if length <= 0:
            raise PlateError("STOP: tick_length_px must be greater than zero.")
    if plate_kind == "map":
        lons = _ticks(
            inputs.get("lon_min"),
            inputs.get("lon_max"),
            inputs.get("lon_interval_deg"),
            "longitude",
        )
        lats = _ticks(
            inputs.get("lat_min"),
            inputs.get("lat_max"),
            inputs.get("lat_interval_deg"),
            "latitude",
        )
        lon_min = _number(inputs.get("lon_min"), "lon_min")
        lon_max = _number(inputs.get("lon_max"), "lon_max")
        lat_min = _number(inputs.get("lat_min"), "lat_min")
        lat_max = _number(inputs.get("lat_max"), "lat_max")
        mid_lon = (lon_min + lon_max) / 2.0
        mid_lat = (lat_min + lat_max) / 2.0
        center = project(mid_lon, mid_lat)
        geoms: list[Geom] = []
        if ticks_only:
            for lon in lons:
                south = project(lon, lat_min)
                north = project(lon, lat_max)
                end_s = _inward(south, center, length)
                end_n = _inward(north, center, length)
                geoms.append(SegmentGeom(south[0], south[1], end_s[0], end_s[1]))
                geoms.append(SegmentGeom(north[0], north[1], end_n[0], end_n[1]))
            for lat in lats:
                west = project(lon_min, lat)
                east = project(lon_max, lat)
                end_w = _inward(west, center, length)
                end_e = _inward(east, center, length)
                geoms.append(SegmentGeom(west[0], west[1], end_w[0], end_w[1]))
                geoms.append(SegmentGeom(east[0], east[1], end_e[0], end_e[1]))
            return geoms
        for lon in lons:
            a = project(lon, lat_min)
            b = project(lon, lat_max)
            geoms.append(PolylineGeom([a, b]))
        for lat in lats:
            a = project(lon_min, lat)
            b = project(lon_max, lat)
            geoms.append(PolylineGeom([a, b]))
        return geoms

    if window is None:
        raise PlateError("STOP: orbital plate is missing window.")
    xs = _ticks(window.x_min, window.x_max, inputs.get("x_interval"), "x")
    ys = _ticks(window.y_min, window.y_max, inputs.get("y_interval"), "y")
    center = window.to_px(
        (window.x_min + window.x_max) / 2.0,
        (window.y_min + window.y_max) / 2.0,
    )
    geoms = []
    if ticks_only:
        for x in xs:
            bottom = window.to_px(x, window.y_min)
            top = window.to_px(x, window.y_max)
            end_b = _inward(bottom, center, length)
            end_t = _inward(top, center, length)
            geoms.append(SegmentGeom(bottom[0], bottom[1], end_b[0], end_b[1]))
            geoms.append(SegmentGeom(top[0], top[1], end_t[0], end_t[1]))
        for y in ys:
            left = window.to_px(window.x_min, y)
            right = window.to_px(window.x_max, y)
            end_l = _inward(left, center, length)
            end_r = _inward(right, center, length)
            geoms.append(SegmentGeom(left[0], left[1], end_l[0], end_l[1]))
            geoms.append(SegmentGeom(right[0], right[1], end_r[0], end_r[1]))
        return geoms
    for x in xs:
        a = window.to_px(x, window.y_min)
        b = window.to_px(x, window.y_max)
        geoms.append(PolylineGeom([a, b]))
    for y in ys:
        a = window.to_px(window.x_min, y)
        b = window.to_px(window.x_max, y)
        geoms.append(PolylineGeom([a, b]))
    return geoms
