"""Small work-order dicts for stop-condition tests. Not plates."""

from __future__ import annotations

import copy
import json
from pathlib import Path


def map_order() -> dict:
    return {
        "control": "SAMPLE-IMG-0001",
        "aspect": "16:9",
        "canvas": {"width": 3840, "height": 2160},
        "plate_kind": "map",
        "prt_packet_id": "PRT-TEST-0001",
        "sources": ["unit test"],
        "approved_values": {"marker": 1},
        "families": ["track"],
        "hexes": {"track": "#112233"},
        "map": {
            "bbox": [0, 0, 1, 1],
            "center_latitude": 0.5,
            "projection": "EPSG:3857",
        },
        "geometry": {
            "track": {
                "method": "mercator_straight_segments",
                "inputs": {
                    "fixes": [
                        {"lon": 0.2, "lat": 0.2},
                        {"lon": 0.8, "lat": 0.8},
                    ]
                },
            }
        },
    }


def orbit_order() -> dict:
    return {
        "control": "ORBIT-IMG-0001",
        "aspect": "16:9",
        "canvas": {"width": 3840, "height": 2160},
        "plate_kind": "orbital",
        "prt_packet_id": "PRT-TEST-ORB1",
        "sources": ["unit test"],
        "approved_values": {"a": 7000},
        "families": ["track"],
        "hexes": {"track": "#ABCDEF"},
        "frame": "ECI",
        "view_angle": {"azimuth_deg": 0, "elevation_deg": 90},
        "epoch": "2000-01-01T00:00:00Z",
        "units": "km",
        "window": {"x_min": -10000, "x_max": 10000, "y_min": -10000, "y_max": 10000},
        "geometry": {
            "track": {
                "method": "keplerian_ellipse",
                "inputs": {
                    "a": 7000,
                    "e": 0,
                    "i_deg": 0,
                    "raan_deg": 0,
                    "argp_deg": 0,
                    "samples": 36,
                },
            }
        },
        "key_points": [{"name": "PERI", "family": "track", "true_anomaly_deg": 0}],
    }


def write_order(directory: Path, data: dict, name: str = "order.json") -> Path:
    path = directory / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def cloned(data: dict) -> dict:
    return copy.deepcopy(data)
