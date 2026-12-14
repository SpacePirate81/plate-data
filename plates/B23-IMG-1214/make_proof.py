"""Stack each chart's layers on three backgrounds. Proof images are not plate layers."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "out"
DEST = Path("/opt/cursor/artifacts/b23")
CHARTS = {
    "c1": ("c1-level-axes", "c1-level-sweep", "c1-level-marks"),
    "c2": ("c2-peak-axes", "c2-peak-sweep", "c2-peak-marks"),
    "c3": ("c3-charge-axes", "c3-charge-marks"),
    "c4": ("c4-nearfield-axes", "c4-nearfield-band"),
    "c5": ("c5-bearing-axes", "c5-bearing-bars"),
}
WIDTH = 1920


def checkerboard(width: int, height: int, cell: int = 48) -> Image.Image:
    tile = Image.new("RGBA", (cell * 2, cell * 2), (244, 244, 244, 255))
    draw = ImageDraw.Draw(tile)
    draw.rectangle((0, 0, cell - 1, cell - 1), fill=(207, 207, 207, 255))
    draw.rectangle((cell, cell, cell * 2 - 1, cell * 2 - 1), fill=(207, 207, 207, 255))
    image = Image.new("RGBA", (width, height))
    for y in range(0, height, cell * 2):
        for x in range(0, width, cell * 2):
            image.paste(tile, (x, y))
    return image


def solid(width: int, height: int, hex_color: str) -> Image.Image:
    channel = hex_color[1:]
    color = tuple(int(channel[i : i + 2], 16) for i in (0, 2, 4)) + (255,)
    return Image.new("RGBA", (width, height), color)


def stack(stems: tuple[str, ...], base: Image.Image) -> Image.Image:
    image = base.copy()
    for stem in stems:
        with Image.open(OUT / f"B23-IMG-1214_{stem}.png") as layer:
            image.alpha_composite(layer.convert("RGBA"))
    if image.width > WIDTH:
        height = max(1, round(image.height * WIDTH / image.width))
        image = image.resize((WIDTH, height), Image.Resampling.LANCZOS)
    return image


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    sample = Image.open(OUT / "B23-IMG-1214_c1-level-axes.png")
    width, height = sample.size
    sample.close()
    backgrounds = {
        "checker": checkerboard(width, height),
        "warm": solid(width, height, "#D6D0C8"),
        "dark": solid(width, height, "#0B0D10"),
    }
    for chart, stems in CHARTS.items():
        for name, base in backgrounds.items():
            path = DEST / f"{chart}-{name}.png"
            stack(stems, base).save(path, format="PNG")
            print(path)


if __name__ == "__main__":
    main()
