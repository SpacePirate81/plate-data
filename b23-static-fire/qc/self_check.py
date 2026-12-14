"""Self-checks for WO-20261214-01. Prints one pass/fail line per check.

Reads approved.json for plotted values and the provenance sidecar only to
prove out/ does not carry the scenario that the work order forbids.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PIL import Image

from plate_data.checks import (
    check_anchors,
    check_canvas_aspect,
    check_png_canvas_transparent,
    check_svg_no_text,
    git_added_paths,
    iter_relpaths,
    judge_filename_new,
    _svg_size,
)
from plate_data.checks import difference

ROOT = Path(__file__).resolve().parents[2]
PLATE = Path(__file__).resolve().parent
OUT = PLATE / "out"
APPROVED_PATH = PLATE / "src" / "B23-ACOU-1214_approved.json"
PROVENANCE_PATH = PLATE / "src" / "B23-ACOU-1214_sidecar_v2.json"

sys.path.insert(0, str(PLATE))
from draw_layers import (  # noqa: E402
    STEMS,
    x_linear,
    x_log10,
    y_linear,
    y_log10,
    polar_xy,
    polar_radius,
    slot_center,
    SLOT_OFFSET,
    MARKER_RADIUS,
)

CHARGE_EXACT = (
    "ground-level TNT: a charge giving the same peak overpressure at this distance, not energy released"
)
REQUIRED_SUBSTRING = "a charge giving the same peak overpressure at this distance, not energy released"
DOC_CLEARED = {
    ("A", "central"): (2400, 2500, 1700),
    ("B", "central"): (2000, 2100, 1400),
    ("A", "low"): (7.9, 7.9, 3.6),
    ("B", "low"): (6.7, 6.7, 3.1),
}
LAYER_RELS = [
    f"plates/B23-IMG-1214/out/B23-IMG-1214_{stem}.{ext}"
    for stem in STEMS
    for ext in ("svg", "png")
]


def close(left: float, right: float) -> bool:
    return abs(left - right) <= 5e-4


def walk_numbers(obj, found: set) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        found.add(obj)
        return
    if isinstance(obj, str):
        return
    if isinstance(obj, dict):
        for value in obj.values():
            walk_numbers(value, found)
        return
    if isinstance(obj, list):
        for value in obj:
            walk_numbers(value, found)


def number_forms(value: float) -> set[str]:
    forms = {str(value), json.dumps(value)}
    if isinstance(value, float) and value.is_integer():
        forms.add(str(int(value)))
        forms.add(f"{value:.1f}")
    return forms


def main() -> int:
    approved = json.loads(APPROVED_PATH.read_text(encoding="utf-8"))
    provenance = json.loads(PROVENANCE_PATH.read_text(encoding="utf-8"))
    sidecar = json.loads((OUT / "sidecar.json").read_text(encoding="utf-8"))
    anchor_doc = json.loads((OUT / "anchors.json").read_text(encoding="utf-8"))
    lines: list[str] = []
    failed = False

    def report(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failed
        failed = failed or not ok
        text = f"  {name}: {'pass' if ok else 'fail'}"
        if not ok and detail:
            text += "\n  " + detail
        lines.append(text)

    # sidecar exact: every plotted value equals approved.json, same JSON type.
    mismatch = exact_values(approved, sidecar)
    report("sidecar exact", mismatch is None, mismatch or "")

    svg_texts = []
    svg_sizes = []
    for stem in STEMS:
        path = OUT / f"B23-IMG-1214_{stem}.svg"
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        svg_texts.append((path.name, text))
        if text:
            svg_sizes.append((path.name, *_svg_size(text)))
        else:
            svg_sizes.append((path.name, None, None))
    png_paths = []
    png_sizes = []
    for stem in STEMS:
        path = OUT / f"B23-IMG-1214_{stem}.png"
        if path.is_file():
            png_paths.append((path.name, path))
            with Image.open(path) as image:
                png_sizes.append((path.name, image.size))
        else:
            png_sizes.append((path.name, (-1, -1)))
    report("svg no text", check_svg_no_text(svg_texts).ok, check_svg_no_text(svg_texts).detail)
    png_result = check_png_canvas_transparent(png_paths, (3840, 2160))
    report("png canvas + transparent", png_result.ok, png_result.detail)
    aspect = check_canvas_aspect("16:9", svg_sizes, png_sizes)
    report("canvas matches aspect", aspect.ok, aspect.detail)
    anchor_result = check_anchors(anchor_doc.get("anchors", []), [text for _, text in svg_texts])
    report("anchors within 1 px", anchor_result.ok, anchor_result.detail)
    filename = judge_filename_new(LAYER_RELS, iter_relpaths(ROOT), git_added_paths(ROOT))
    report("filename new", filename.ok, filename.detail)
    report("forbidden-items scan", *forbidden(approved, provenance, sidecar))
    report("exact-charge-label", *charge_labels(sidecar))
    report("one file pair per family", *pairs())
    report("git diff scope", *scope())
    report("mapped pixels", *mapped(approved, sidecar))
    sys.stdout.write("\n".join(lines) + "\n")
    return 1 if failed else 0


def exact_values(approved: dict, sidecar: dict) -> str | None:
    if sidecar.get("prt_packet_id") != "B23-SYN-1214":
        return "packet id differs"
    if sidecar.get("status") != "PROVISIONAL: provisional estimate, not a measurement, not a yield":
        return "status line differs"
    elements = sidecar["elements"]
    for series in ("A", "B"):
        rows = approved["far_field_sweep_central"][series]
        element = elements[f"c1-sweep-{series}-first"]
        if difference(element["polyline"][0]["OASPL_dB"], rows[0]["OASPL_dB"]) is not None:
            return f"C1 sweep {series} OASPL differs"
        if [point["r_m"] for point in element["polyline"]] != [row["r_m"] for row in rows]:
            return f"C1 sweep {series} distances differ"
        if [point["OASPL_dB"] for point in element["polyline"]] != [row["OASPL_dB"] for row in rows]:
            return f"C1 sweep {series} levels differ"
        element = elements[f"c2-sweep-{series}-first"]
        if [point["peak_Pa"] for point in element["polyline"]] != [row["peak_Pa"] for row in rows]:
            return f"C2 sweep {series} pressure differs"
        for scenario in ("central", "low"):
            for row in approved["far_field_marks"][series][scenario]:
                c1 = elements[f"c1-mark-{series}-{scenario}-{row['r_m']}"]
                c2 = elements[f"c2-mark-{series}-{scenario}-{row['r_m']}"]
                c3 = elements[f"c3-mark-{series}-{scenario}-{row['r_m']}"]
                if difference(c1["OASPL_dB"], row["OASPL_dB"]) is not None:
                    return f"C1 mark {series} {scenario} {row['r_m']} level differs"
                if difference(c2["peak_Pa"], row["peak_Pa"]) is not None:
                    return f"C2 mark {series} {scenario} {row['r_m']} pressure differs"
                if difference(c3["ground_TNT_kg_doc_cleared"], row["ground_TNT_kg_doc_cleared"]) is not None:
                    return f"C3 mark {series} {scenario} {row['r_m']} charge differs"
                expected = DOC_CLEARED[(series, scenario)][(500, 1000, 5000).index(row["r_m"])]
                if difference(c3["ground_TNT_kg_doc_cleared"], expected) is not None:
                    return f"C3 used a value other than the doc-cleared charge at {series} {scenario} {row['r_m']}"
    for row in approved["byu_reference_measured_starship_launch"]["points"]:
        element = elements[f"c1-mark-BYU-{row['r_m']}"]
        if difference(element["OASPL_dB"], row["OASPL_dB"]) is not None:
            return f"BYU {row['r_m']} differs"
    near = approved["near_field_band_rms"]
    if difference(elements["c4-band-tl"]["overall_dB"], near["overall_dB"]) is not None:
        return "near-field band differs"
    for row in near["by_range"]:
        for series, key in (("A", "caseA_dB"), ("B", "caseB_dB")):
            lo = elements[f"c4-bar-{row['r_m']}-{series}-lo"]["dB"]
            hi = elements[f"c4-bar-{row['r_m']}-{series}-hi"]["dB"]
            if difference([lo, hi], row[key]) is not None:
                return f"near-field bar {row['r_m']} {series} differs"
    for row in approved["refraction_bounds_by_bearing"]["table"]:
        for kind in ("low", "high"):
            value = row[f"delta_dB_{kind}"]
            if value == 0:
                element = elements[f"c5-d{kind}-{row['az_deg']}"]
                if element.get("drawn") is not False or difference(element["delta_dB"], value) is not None:
                    return f"zero bar {row['az_deg']} {kind} was drawn or changed"
            else:
                element = elements[f"c5-d{kind}-{row['az_deg']}-at-value"]
                if difference(element["delta_dB"], value) is not None:
                    return f"bearing {row['az_deg']} {kind} differs"
    return None


def forbidden(approved: dict, provenance: dict, sidecar: dict) -> tuple[bool, str]:
    out_text = []
    names = []
    for path in sorted(OUT.iterdir()):
        names.append(path.name)
        if path.suffix in {".svg", ".json"}:
            out_text.append(path.read_text(encoding="utf-8"))
    blob = re.sub(r"\b[0-9a-fA-F]{32,}\b", "", "\n".join(out_text))
    names_blob = "\n".join(names)
    problems = []
    for pattern, label in (
        (r"\bKingery\b|\bK-B\b|Z_within_KB", "Kingery flag"),
        (r"explosion", "explosion"),
        (r"blast energy", "blast energy"),
        (r"trench", "trench"),
        (r"\bmidpoint\b", "midpoint"),
        (r"\benvelope\b", "envelope"),
        (r"\bmean\b", "mean"),
    ):
        if re.search(pattern, blob, re.IGNORECASE) or re.search(pattern, names_blob, re.IGNORECASE):
            problems.append(label)
    yield_hits = re.findall(r".{0,24}yield.{0,24}", blob, flags=re.IGNORECASE)
    if any("not a yield" not in hit and "not a measurement, not a yield" not in hit for hit in yield_hits):
        # Allow the status negation only.
        bad = [hit for hit in yield_hits if "not a yield" not in hit]
        if bad:
            problems.append("yield outside the status negation")
    winner_hits = re.findall(r".{0,40}winner.{0,40}", blob, flags=re.IGNORECASE)
    if any("no winner picked" not in hit for hit in winner_hits):
        problems.append("winner outside the required conflict line")
    if re.search(r"<text|<tspan|<font|foreignObject", blob, re.IGNORECASE):
        problems.append("text element")
    # Scenario kept out of out/: numbers that occur only in that block of the provenance file.
    kept = set()
    walk_numbers(approved, kept)
    far = provenance["far_field"]
    for case in far.values():
        for name in ("low", "central"):
            walk_numbers(case[name], kept)
    walk_numbers(provenance["near_field"], kept)
    walk_numbers(provenance["azimuth_refraction_bounds"], kept)
    banned_numbers = set()
    for case in far.values():
        walk_numbers(case["high"], banned_numbers)
    unique = set()
    for value in banned_numbers:
        if value in kept:
            continue
        for form in number_forms(value):
            token = re.escape(form)
            if re.search(rf"(?<![\d.]){token}(?![\d.])", blob) or re.search(
                rf"(?<![\d.]){token}(?![\d.])", names_blob
            ):
                unique.add(value)
                break
    if unique:
        problems.append(f"{len(unique)} provenance-only magnitudes present in out/")
    # Unrounded charge column must not be the plotted C3 value. Spot-check the known cleared set only.
    if '"scenario": "high"' in blob or re.search(r"\bhigh scenario\b", blob, re.IGNORECASE):
        problems.append("scenario name present")
    c3 = OUT / "B23-IMG-1214_c3-charge-marks.svg"
    c3_text = c3.read_text(encoding="utf-8")
    if "<polyline" in c3_text or "<line" in c3_text:
        problems.append("C3 marks file has a connecting line")
    c4 = (OUT / "B23-IMG-1214_c4-nearfield-band.svg").read_text(encoding="utf-8")
    if "<circle" in c4 or "<polygon" in c4:
        problems.append("C4 band file has a point marker")
    # TNT kilograms appear only on C3 elements.
    for element_id, element in sidecar["elements"].items():
        if "ground_TNT" in json.dumps(element) and not element_id.startswith("c3-"):
            problems.append(f"charge value on {element_id}")
            break
    return (not problems, "; ".join(problems))


def charge_labels(sidecar: dict) -> tuple[bool, str]:
    count = 0
    for element in sidecar["elements"].values():
        if element.get("chart") != "C3":
            continue
        count += 1
        if element.get("charge_label") != CHARGE_EXACT:
            return False, f"{element['id']} charge label differs"
        if REQUIRED_SUBSTRING not in element["charge_label"]:
            return False, f"{element['id']} missing required phrase"
        labels = " ".join(element.get("labels", []))
        if element["scenario"] == "low" and "low-end assumptions, not a probability" not in labels:
            return False, f"{element['id']} missing low-end phrase"
        if element["scenario"] == "central" and "best estimate, wide range" not in labels:
            return False, f"{element['id']} missing central phrase"
        if element["series"] in {"A", "B"} and "no winner picked" not in element.get("thrust_conflict", ""):
            return False, f"{element['id']} missing thrust conflict"
    if count != 12:
        return False, f"expected 12 charge marks, found {count}"
    return True, ""


def pairs() -> tuple[bool, str]:
    expected = {f"B23-IMG-1214_{stem}.{ext}" for stem in STEMS for ext in ("svg", "png")}
    expected.update({"anchors.json", "sidecar.json"})
    found = {path.name for path in OUT.iterdir()}
    if found != expected:
        return False, f"out names differ: extra {sorted(found - expected)} missing {sorted(expected - found)}"
    return True, ""


def scope() -> tuple[bool, str]:
    # Uncommitted and committed paths outside the plate folder fail this order.
    import subprocess

    completed = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain"],
        check=False,
        capture_output=True,
        text=True,
    )
    bad = []
    for line in completed.stdout.splitlines():
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if not path.startswith("plates/B23-IMG-1214/"):
            bad.append(path)
    if bad:
        return False, "paths outside the plate folder: " + ", ".join(bad)
    return True, ""


def mapped(approved: dict, sidecar: dict) -> tuple[bool, str]:
    elements = sidecar["elements"]
    for series in ("A", "B"):
        for row in approved["far_field_sweep_central"][series]:
            break
        first = elements[f"c1-sweep-{series}-first"]["point"]
        x, y = x_log10(first["r_m"], 400, 20000), y_linear(first["OASPL_dB"], 105, 155)
        if not close(first["x"], round(x, 4)) or not close(first["y"], round(y, 4)):
            return False, f"C1 sweep {series} first pixel differs"
        if first["x"] + 1 < round(x_log10(500, 400, 20000), 4):
            return False, "sweep drawn left of 500 m"
    for element in elements.values():
        if element.get("chart") == "C1" and element.get("family") == "marks":
            x = x_log10(element["r_m"], 400, 20000)
            y = y_linear(element["OASPL_dB"], 105, 155)
            mapped_px = element["mapped_px"]
            if not close(mapped_px["x"], round(x, 4)) or not close(mapped_px["y"], round(y, 4)):
                return False, f"{element['id']} mapped pixel differs"
            _anchor_agrees(element)
        if element.get("chart") == "C3" and element.get("family") == "marks":
            index = (500, 1000, 5000).index(element["r_m"])
            shift = -SLOT_OFFSET if element["series"] == "A" else SLOT_OFFSET
            x = slot_center(index) + shift
            y = y_log10(element["ground_TNT_kg_doc_cleared"], 1, 5000)
            mapped_px = element["mapped_px"]
            if not close(mapped_px["x"], round(x, 4)) or not close(mapped_px["y"], round(y, 4)):
                return False, f"{element['id']} mapped pixel differs"
    # C5 value end sits at the supplied delta radius.
    for element in elements.values():
        if element.get("role") == "bar end at delta":
            xy = polar_xy(element["bearing_deg"], polar_radius(element["delta_dB"]))
            anchor = element["anchor_px"]
            if not close(anchor["x"], round(xy[0], 4)) or not close(anchor["y"], round(xy[1], 4)):
                return False, f"{element['id']} polar pixel differs"
    return True, ""


def _anchor_agrees(element: dict) -> None:
    mapped_px = element["mapped_px"]
    anchor = element["anchor_px"]
    if element.get("filled"):
        if not close(anchor["x"], mapped_px["x"]) or not close(anchor["y"], mapped_px["y"]):
            raise RuntimeError(element["id"])
    else:
        if not close(anchor["x"], mapped_px["x"]) or not close(anchor["y"], mapped_px["y"] - MARKER_RADIUS):
            raise RuntimeError(element["id"])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as exc:
        print(f"  mapped pixels: fail\n  {exc}")
        sys.exit(1)
