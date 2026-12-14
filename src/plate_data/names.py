"""Layer filenames. A name is never reused, and the first issue has no -r1."""

from __future__ import annotations

import re

from plate_data.errors import PlateError

FAMILY_ALIASES = {
    "track": "track",
    "projected": "projected",
    "projected dotted line": "projected",
    "projected_dotted_line": "projected",
    "points": "points",
    "axes": "axes",
    "axes/scale": "axes",
    "axes_scale": "axes",
    "basemap": "basemap",
}

FAMILY_SLUG = {
    "track": "track",
    "projected": "projected",
    "points": "points",
    "axes": "axes",
    "basemap": "basemap",
}

CONTROL_RE = re.compile(r"^[A-Z][A-Z0-9]*-IMG-[0-9]{4}$")

# Fixed names inside one plate's out directory. They are not the layer
# filenames the "never reuse" rule is about; each plate still refuses to
# overwrite them.
SIDECAR_NAME = "sidecar.json"
ANCHORS_NAME = "anchors.json"


def canonical_family(name: str) -> str:
    key = name.strip().lower()
    if key not in FAMILY_ALIASES:
        known = ", ".join(
            ["track", "projected dotted line", "points", "axes/scale", "basemap"]
        )
        raise PlateError(
            f"STOP: unknown data family {name!r}. Expected one of: {known}."
        )
    return FAMILY_ALIASES[key]


def layer_basename(control: str, family: str, revision: int | None, ext: str) -> str:
    slug = FAMILY_SLUG[family]
    stem = f"{control}_{slug}"
    if revision is not None:
        stem = f"{stem}-r{revision}"
    return f"{stem}.{ext}"


def layer_basenames(control: str, families: list[str], revision: int | None) -> list[str]:
    names: list[str] = []
    for family in families:
        names.append(layer_basename(control, family, revision, "svg"))
        names.append(layer_basename(control, family, revision, "png"))
    return names


def out_dir_rel(control: str) -> str:
    return f"plates/{control}/out"


def layer_relpaths(control: str, families: list[str], revision: int | None) -> list[str]:
    folder = out_dir_rel(control)
    return [f"{folder}/{name}" for name in layer_basenames(control, families, revision)]
