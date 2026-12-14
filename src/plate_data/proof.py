"""Composite layer PNGs on a checkerboard. The composite is not a plate layer."""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from plate_data.errors import PlateError

LAYER_ORDER = ("basemap", "axes", "track", "projected", "points")
CHECKER_A = (207, 207, 207, 255)
CHECKER_B = (244, 244, 244, 255)


def find_layer_pngs(out_dir: Path) -> list[Path]:
    found: dict[str, Path] = {}
    for path in sorted(out_dir.glob("*.png")):
        for family in LAYER_ORDER:
            if re.search(rf"_{family}(-r\d+)?$", path.stem):
                found[family] = path
    ordered = [found[family] for family in LAYER_ORDER if family in found]
    if not ordered:
        raise PlateError(f"STOP: no layer PNGs in {out_dir}.")
    return ordered


def composite_checkerboard(out_dir: Path, output: Path, max_width: int = 0) -> Path:
    layers = find_layer_pngs(out_dir)
    first = Image.open(layers[0])
    width, height = first.size
    first.close()
    plate = _checkerboard(width, height)
    for path in layers:
        with Image.open(path) as layer:
            plate.alpha_composite(layer.convert("RGBA"))
    banner_h = 160
    canvas = Image.new("RGBA", (width, height + banner_h), (28, 25, 23, 255))
    _banner(canvas, width, banner_h)
    canvas.paste(plate, (0, banner_h))
    if max_width and canvas.width > max_width:
        scaled_h = max(1, round(canvas.height * max_width / canvas.width))
        canvas = canvas.resize((max_width, scaled_h), Image.Resampling.LANCZOS)
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, format="PNG")
    return output


def _checkerboard(width: int, height: int, cell: int = 48) -> Image.Image:
    tile = Image.new("RGBA", (cell * 2, cell * 2), CHECKER_B)
    draw = ImageDraw.Draw(tile)
    draw.rectangle((0, 0, cell - 1, cell - 1), fill=CHECKER_A)
    draw.rectangle((cell, cell, cell * 2 - 1, cell * 2 - 1), fill=CHECKER_A)
    image = Image.new("RGBA", (width, height))
    for y in range(0, height, cell * 2):
        for x in range(0, width, cell * 2):
            image.paste(tile, (x, y))
    return image


def _banner(canvas: Image.Image, width: int, height: int) -> None:
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=48)
    small = ImageFont.load_default(size=28)
    draw.text(
        (width / 2, 48),
        "FAKE TEST DATA    EXAMPLE-IMG-0000    made-up numbers    not a plate",
        fill=(255, 255, 255, 255),
        font=font,
        anchor="mm",
    )
    draw.text(
        (width / 2, 112),
        "Checkerboard shows through transparent pixels. These layers are not a plate.",
        fill=(214, 211, 209, 255),
        font=small,
        anchor="mm",
    )
