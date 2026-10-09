"""Web Mercator (EPSG:3857) and orbital view projection.

Map scale is ground meters per pixel at the center latitude given in the
brief. The renderer does not replace that latitude with the bbox midpoint.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from plate_data.errors import PlateError

# EPSG:3857 uses a sphere with the WGS84 semi-major axis.
EARTH_RADIUS_M = 6378137.0
NAUTICAL_MILE_M = 1852.0
MERCATOR_LIMIT_DEG = 85.0511287798066


def mercator_xy(lon_deg: float, lat_deg: float) -> tuple[float, float]:
    if lat_deg <= -MERCATOR_LIMIT_DEG or lat_deg >= MERCATOR_LIMIT_DEG:
        raise PlateError(
            f"STOP: latitude {lat_deg} is outside the Web Mercator range "
            f"(-{MERCATOR_LIMIT_DEG} to {MERCATOR_LIMIT_DEG})."
        )
    x = EARTH_RADIUS_M * math.radians(lon_deg)
    y = EARTH_RADIUS_M * math.log(
        math.tan(math.pi / 4.0 + math.radians(lat_deg) / 2.0)
    )
    return x, y


@dataclass(frozen=True)
class MercatorView:
    bbox: tuple[float, float, float, float]
    center_latitude: float
    canvas_width: int
    canvas_height: int
    origin_px: tuple[float, float]
    mapped_size_px: tuple[float, float]
    mercator_meters_per_pixel: float
    meters_per_pixel: float
    nautical_miles_per_pixel: float

    def to_px(self, lon_deg: float, lat_deg: float) -> tuple[float, float]:
        west, south, east, north = self.bbox
        x, y = mercator_xy(lon_deg, lat_deg)
        x0, y_south = mercator_xy(west, south)
        _x1, y_north = mercator_xy(east, north)
        px = self.origin_px[0] + (x - x0) / self.mercator_meters_per_pixel
        py = self.origin_px[1] + (y_north - y) / self.mercator_meters_per_pixel
        return px, py


def fit_mercator(
    bbox: tuple[float, float, float, float],
    center_latitude: float,
    width: int,
    height: int,
) -> MercatorView:
    """Fit the bbox uniformly inside the canvas. Leftover canvas stays empty.

    meters_per_pixel is ground distance at ``center_latitude``:
    mercator meters per pixel times cos(center_latitude). Nautical miles
    divide that by 1852.
    """
    west, south, east, north = bbox
    x0, y0 = mercator_xy(west, south)
    x1, y1 = mercator_xy(east, north)
    span_x = x1 - x0
    span_y = y1 - y0
    if span_x <= 0 or span_y <= 0:
        raise PlateError("STOP: map bbox has zero area in Web Mercator.")
    merc_per_px = max(span_x / width, span_y / height)
    draw_w = span_x / merc_per_px
    draw_h = span_y / merc_per_px
    origin = ((width - draw_w) / 2.0, (height - draw_h) / 2.0)
    ground = merc_per_px * math.cos(math.radians(center_latitude))
    if not math.isfinite(ground) or ground <= 0:
        raise PlateError("STOP: meters per pixel is not a positive finite number.")
    return MercatorView(
        bbox=bbox,
        center_latitude=center_latitude,
        canvas_width=width,
        canvas_height=height,
        origin_px=origin,
        mapped_size_px=(draw_w, draw_h),
        mercator_meters_per_pixel=merc_per_px,
        meters_per_pixel=ground,
        nautical_miles_per_pixel=ground / NAUTICAL_MILE_M,
    )


@dataclass(frozen=True)
class WindowView:
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    canvas_width: int
    canvas_height: int

    def to_px(self, x: float, y: float) -> tuple[float, float]:
        px = (x - self.x_min) / (self.x_max - self.x_min) * self.canvas_width
        py = (self.y_max - y) / (self.y_max - self.y_min) * self.canvas_height
        return px, py


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normalize(v: tuple[float, float, float]) -> tuple[float, float, float]:
    norm = math.sqrt(_dot(v, v))
    if norm == 0:
        raise PlateError("STOP: view direction is undefined.")
    return (v[0] / norm, v[1] / norm, v[2] / norm)


def view_xy(
    xyz: tuple[float, float, float],
    azimuth_deg: float,
    elevation_deg: float,
) -> tuple[float, float]:
    """Project a frame vector onto the view plane.

    Azimuth is degrees from +X toward +Y. Elevation is degrees up from the
    XY plane toward +Z. The camera sits on that ray and looks at the origin.
    Screen +Y is toward frame +Z except when the camera is on the Z axis,
    where screen +Y is toward frame +Y.
    """
    azimuth = math.radians(azimuth_deg)
    elevation = math.radians(elevation_deg)
    camera = (
        math.cos(elevation) * math.cos(azimuth),
        math.cos(elevation) * math.sin(azimuth),
        math.sin(elevation),
    )
    z_axis = _normalize(camera)
    if abs(z_axis[2]) > 0.999:
        up_ref = (0.0, 1.0, 0.0)
    else:
        up_ref = (0.0, 0.0, 1.0)
    right = _normalize(_cross(up_ref, z_axis))
    up = _cross(z_axis, right)
    return (_dot(xyz, right), _dot(xyz, up))


def rotate_perifocal(
    xp: float,
    yp: float,
    raan_deg: float,
    inc_deg: float,
    argp_deg: float,
) -> tuple[float, float, float]:
    """PQW to the stated frame. Angles are the approved elements, in degrees."""
    raan = math.radians(raan_deg)
    inc = math.radians(inc_deg)
    argp = math.radians(argp_deg)
    cos_o, sin_o = math.cos(raan), math.sin(raan)
    cos_i, sin_i = math.cos(inc), math.sin(inc)
    cos_w, sin_w = math.cos(argp), math.sin(argp)
    r11 = cos_o * cos_w - sin_o * sin_w * cos_i
    r12 = -cos_o * sin_w - sin_o * cos_w * cos_i
    r21 = sin_o * cos_w + cos_o * sin_w * cos_i
    r22 = -sin_o * sin_w + cos_o * cos_w * cos_i
    r31 = sin_w * sin_i
    r32 = cos_w * sin_i
    return (r11 * xp + r12 * yp, r21 * xp + r22 * yp, r31 * xp + r32 * yp)


def perifocal_xy(a: float, e: float, eccentric_anomaly: float) -> tuple[float, float]:
    return (
        a * (math.cos(eccentric_anomaly) - e),
        a * math.sqrt(1.0 - e * e) * math.sin(eccentric_anomaly),
    )


def eccentric_from_true(e: float, true_anomaly_deg: float) -> float:
    true_anomaly = math.radians(true_anomaly_deg)
    cos_e = (e + math.cos(true_anomaly)) / (1.0 + e * math.cos(true_anomaly))
    sin_e = math.sqrt(1.0 - e * e) * math.sin(true_anomaly) / (
        1.0 + e * math.cos(true_anomaly)
    )
    return math.atan2(sin_e, cos_e)
