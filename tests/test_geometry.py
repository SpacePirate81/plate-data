"""Projection and named geometry methods."""

import math

import pytest

from plate_data.errors import PlateError
from plate_data.geometry import build_geoms, ellipse_pixel
from plate_data.osm import build_overpass_query, parse_overpass
from plate_data.project import EARTH_RADIUS_M, WindowView, fit_mercator, mercator_xy


def test_mercator_origin_and_equator_scale():
    assert mercator_xy(0, 0) == pytest.approx((0, 0), abs=1e-6)
    west, east, south = 0.0, 1.0, 0.0
    x_span = math.radians(east - west) * EARTH_RADIUS_M
    y_span = x_span * 2160 / 3840
    north = math.degrees(2 * math.atan(math.exp(y_span / EARTH_RADIUS_M)) - math.pi / 2)
    view = fit_mercator((west, south, east, north), 0.0, 3840, 2160)
    assert view.origin_px[0] == pytest.approx(0, abs=1e-4)
    assert view.origin_px[1] == pytest.approx(0, abs=1e-4)
    assert view.mercator_meters_per_pixel == pytest.approx(x_span / 3840, rel=1e-9)
    assert view.meters_per_pixel == pytest.approx(view.mercator_meters_per_pixel, rel=1e-12)
    assert view.nautical_miles_per_pixel == pytest.approx(view.meters_per_pixel / 1852, rel=1e-12)
    southwest = view.to_px(west, south)
    northeast = view.to_px(east, north)
    assert southwest == pytest.approx((0, 2160), abs=1e-3)
    assert northeast == pytest.approx((3840, 0), abs=1e-3)
    # The given center latitude is the scale latitude, even if it is not the bbox midpoint.
    shifted = fit_mercator((west, south, east, north), 60.0, 3840, 2160)
    assert shifted.meters_per_pixel == pytest.approx(shifted.mercator_meters_per_pixel * 0.5, rel=1e-12)


def test_great_circle_midpoint_is_not_an_approved_value():
    def identity(lon, lat):
        return (lon, lat)

    geoms = build_geoms(
        "map",
        "spherical_great_circle",
        {
            "waypoints": [{"lon": 0, "lat": 0}, {"lon": 10, "lat": 0}],
            "segments_between": 2,
        },
        identity,
    )
    midpoint = geoms[0].points[1]
    assert midpoint[0] == pytest.approx(5, abs=1e-6)
    assert midpoint[1] == pytest.approx(0, abs=1e-6)
    assert len(geoms[0].points) == 3


def test_antipodal_and_dateline_stop():
    def identity(lon, lat):
        return (lon, lat)

    with pytest.raises(PlateError, match="antipodal"):
        build_geoms(
            "map",
            "spherical_great_circle",
            {
                "waypoints": [{"lon": 0, "lat": 0}, {"lon": 180, "lat": 0}],
                "segments_between": 4,
            },
            identity,
        )
    with pytest.raises(PlateError, match="antimeridian"):
        build_geoms(
            "map",
            "mercator_straight_segments",
            {"fixes": [{"lon": 170, "lat": 0}, {"lon": -170, "lat": 0}]},
            identity,
        )


def test_kepler_circle_in_top_down_view():
    window = WindowView(-4, 4, -4, 4, 3840, 2160)
    inputs = {"a": 2, "e": 0, "i_deg": 0, "raan_deg": 0, "argp_deg": 0, "samples": 8}
    view = {"azimuth_deg": 0, "elevation_deg": 90}
    peri = ellipse_pixel(inputs, view, window, 0.0)
    assert peri == pytest.approx((2880, 1080), abs=1e-4)
    quarter = ellipse_pixel(inputs, view, window, math.pi / 2)
    assert quarter == pytest.approx((1920, 540), abs=1e-4)


def test_axis_ticks_use_the_interval_only():
    def identity(lon, lat):
        return (lon, lat)

    geoms = build_geoms(
        "map",
        "axis_grid",
        {
            "lon_min": 0,
            "lon_max": 2,
            "lat_min": 0,
            "lat_max": 1,
            "lon_interval_deg": 1,
            "lat_interval_deg": 0.5,
        },
        identity,
    )
    # Longitudes 0, 1, 2 and latitudes 0, 0.5, 1. No extra line at an invented value.
    assert len(geoms) == 6


def test_overpass_parser_keeps_geometry_and_drops_names():
    payload = {
        "elements": [
            {
                "type": "way",
                "id": 1,
                "tags": {"name": "should not be drawn"},
                "geometry": [
                    {"lon": 0, "lat": 0},
                    {"lon": 1, "lat": 0},
                    {"lon": 1, "lat": 1},
                    {"lon": 0, "lat": 0},
                ],
            },
            {
                "type": "way",
                "id": 2,
                "tags": {"name": "also not drawn"},
                "geometry": [
                    {"lon": 0, "lat": 0},
                    {"lon": 2, "lat": 0},
                ],
            },
        ]
    }
    polygons, lines = parse_overpass(payload)
    assert len(polygons) == 1
    assert len(lines) == 1
    query = build_overpass_query([0, 1, 2, 3])
    assert "0,1,3,2" in query or "1,0,3,2" in query
    # bbox order in the query is south,west,north,east.
    assert "(1,0,3,2)" in query
