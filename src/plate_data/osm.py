"""OSM basemap geometry. Ways are drawn. Names, labels, and credits are not."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from plate_data.errors import PlateError

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
USER_AGENT = "plate-data-renderer/1.0 (geometry only; no labels)"


def build_overpass_query(bbox: list[float] | tuple[float, float, float, float]) -> str:
    west, south, east, north = bbox
    box = f"{south},{west},{north},{east}"
    return (
        "[out:json][timeout:60];\n"
        "(\n"
        f'  way["natural"="coastline"]({box});\n'
        f'  way["natural"="water"]({box});\n'
        f'  way["waterway"="riverbank"]({box});\n'
        f'  way["waterway"="river"]({box});\n'
        f'  way["highway"]({box});\n'
        ");\n"
        "out geom;\n"
    )


def fetch_overpass(bbox: list[float] | tuple[float, float, float, float]) -> dict:
    body = urllib.parse.urlencode({"data": build_overpass_query(bbox)}).encode("utf-8")
    request = urllib.request.Request(
        OVERPASS_URL,
        data=body,
        headers={"User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = response.read()
    except urllib.error.URLError as exc:
        raise PlateError(
            "STOP: OSM basemap request failed: "
            f"{exc}. The renderer will not invent a basemap."
        ) from exc
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise PlateError(
            "STOP: OSM basemap response was not JSON. The renderer will not invent a basemap."
        ) from exc
    if not isinstance(data, dict):
        raise PlateError(
            "STOP: OSM basemap response was not an object. The renderer will not invent a basemap."
        )
    return data


def parse_overpass(payload: dict) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Return closed rings and open lines as (lon, lat) sequences."""
    elements = payload.get("elements")
    if not isinstance(elements, list):
        raise PlateError("STOP: OSM basemap response has no elements list.")
    polygons: list[list[tuple[float, float]]] = []
    lines: list[list[tuple[float, float]]] = []
    for element in elements:
        if not isinstance(element, dict) or element.get("type") != "way":
            continue
        geometry = element.get("geometry")
        if not isinstance(geometry, list) or len(geometry) < 2:
            continue
        coords: list[tuple[float, float]] = []
        for node in geometry:
            if not isinstance(node, dict) or "lon" not in node or "lat" not in node:
                raise PlateError(
                    f"STOP: OSM way {element.get('id')} has a node without lon and lat."
                )
            coords.append((float(node["lon"]), float(node["lat"])))
        if len(coords) >= 4 and coords[0] == coords[-1]:
            polygons.append(coords)
        else:
            lines.append(coords)
    return polygons, lines
