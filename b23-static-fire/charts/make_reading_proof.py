"""Labeled READING PROOF composites of the five B23 charts. Local only; nothing uploaded."""
from __future__ import annotations
import json, math, re
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/workspace/b23-static-fire-acoustics")
OUT = ROOT / "build-out/out"
DEST = ROOT / "reading-proof"
APPR = json.loads((ROOT / "build-out/src/B23-ACOU-1214_approved.json").read_text())
SIDE = json.loads((OUT / "sidecar.json").read_text())
ANCH = json.loads((OUT / "anchors.json").read_text())

BG = "#D6D0C8"; INK = "#2F3640"; A = "#1F5C99"; B = "#8A3FA0"; MUTED = "#3F4752"
LOW_BAR = "#4B5563"; HIGH_BAR = "#1B7F79"; WARN = "#7A2E0E"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(sz, bold=False): return ImageFont.truetype(FB if bold else FR, sz)

STATUS = SIDE["status"]
assert STATUS == "PROVISIONAL: provisional estimate, not a measurement, not a yield"
THRUST = APPR["text_labels"]["thrust_conflict"]
CHARGE = APPR["equivalent_charge_label_exact"]
REQ_SUB = APPR["equivalent_charge_label_required_substring"]
assert REQ_SUB in CHARGE
STAMP = "READING PROOF, not the final plate, not PRT-passed"
LOWNOTE = "low-end assumptions, not a probability"
LOWNOTE_2L = ["low-end assumptions,", "not a probability"]
F1_LEGEND = "hollow mark = low-end assumptions, not a probability; filled mark = central, best estimate under stated assumptions"
F2_NOTE = "peak = rms plus an assumed 15 dB crest factor (Inference)"
F2_FOOT = "Inference: crest factor, installation loss, directivity, efficiency, refraction."
LAYERS = {
    "c1": ("c1-level-axes", "c1-level-sweep", "c1-level-marks"),
    "c2": ("c2-peak-axes", "c2-peak-sweep", "c2-peak-marks"),
    "c3": ("c3-charge-axes", "c3-charge-marks"),
    "c4": ("c4-nearfield-axes", "c4-nearfield-band"),
    "c5": ("c5-bearing-axes", "c5-bearing-bars"),
}

def fmt(v):
    return str(v)

class Proof:
    def __init__(self, chart):
        self.chart = chart
        img = Image.new("RGBA", (3840, 2160), BG)
        geom = np.zeros((2160, 3840), dtype=np.uint8)
        for stem in LAYERS[chart]:
            lay = Image.open(OUT / f"B23-IMG-1214_{stem}.png").convert("RGBA")
            img.alpha_composite(lay)
            geom = np.maximum(geom, np.array(lay.getchannel("A")))
        self.geom = geom
        self.img = img
        self.d = ImageDraw.Draw(img)
        self.texts = []
        self.values = []

    def text(self, x, y, s, size=44, bold=False, color=INK, anchor="la", role="text", halo=False):
        f = font(size, bold)
        bb = self.d.textbbox((x, y), s, font=f, anchor=anchor)
        if halo:
            self.d.rounded_rectangle((bb[0]-10, bb[1]-6, bb[2]+10, bb[3]+6), radius=10, fill=BG)
        self.d.text((x, y), s, font=f, fill=color, anchor=anchor)
        rec = {"chart": self.chart, "text": s, "bbox": [round(v, 1) for v in bb], "role": role, "size": size, "halo": halo}
        self.texts.append(rec)
        return rec

    def value_label(self, x, y, s, anchor, element, value, unit, size=46, color=INK, halo=True, leader_to=None, bold=True):
        rec = self.text(x, y, s, size=size, bold=bold, color=color, anchor=anchor, role="value", halo=halo)
        if leader_to is not None:
            # leader from the label box edge toward the mark
            bb = rec["bbox"]
            cx = min(max(leader_to[0], bb[0]), bb[2]); cy = min(max(leader_to[1], bb[1]), bb[3])
            self.d.line((leader_to[0], leader_to[1], cx, cy), fill=MUTED, width=3)
            # redraw text on top
            self.d.text((x, y), s, font=font(size, bold), fill=color, anchor=anchor)
        self.values.append({"chart": self.chart, "element": element, "value": value, "unit": unit, "text": s,
                            "bbox": rec["bbox"], "anchor_xy": [x, y], "anchor": anchor})
        return rec

    def marker(self, x, y, shape, color, filled, r=20):
        if shape == "circle":
            self.d.ellipse((x-r, y-r, x+r, y+r), fill=color if filled else BG, outline=None if filled else color, width=5)
        elif shape == "square":
            self.d.rectangle((x-r+2, y-r+2, x+r-2, y+r-2), fill=color if filled else BG, outline=None if filled else color, width=5)
        elif shape == "diamond":
            self.d.polygon([(x, y-r-4), (x+r+4, y), (x, y+r+4), (x-r-4, y)], fill=color)
        elif shape == "line":
            self.d.line((x-r-12, y, x+r+12, y), fill=color, width=8)
        elif shape == "bar":
            self.d.rectangle((x-r-8, y-9, x+r+8, y+9), fill=color)
        elif shape == "band":
            self.d.rectangle((x-r-8, y-18, x+r+8, y+18), fill="#A9ADB3", outline=INK, width=2)

    def save(self):
        DEST.mkdir(parents=True, exist_ok=True)
        rgb = self.img.convert("RGB")
        p = DEST / f"B23-IMG-1214_{self.chart}-reading-proof.png"
        rgb.save(p)
        rgb.resize((1920, 1080), Image.Resampling.LANCZOS).save(DEST / f"B23-IMG-1214_{self.chart}-reading-proof-half.png")
        return p

def header(p, title, subtitle=None):
    p.text(60, 36, title, size=84, bold=True, role="title")
    p.text(60, 146, STATUS, size=46, bold=True, color=WARN, role="status")
    if subtitle:
        p.text(60, 214, subtitle, size=42, role="subtitle")
    p.text(3780, 150, THRUST, size=42, bold=True, role="thrust", anchor="ra")

def legend(p, x, y, items, size=40, dy=58):
    for i, (sh, col, fl, lab) in enumerate(items):
        yy = y + i*dy
        p.marker(x+26, yy+size*0.55, sh, col, fl, r=18)
        p.text(x+76, yy, lab, size=size, role="legend")
    return y + len(items)*dy

LEG_A_F = ("circle", A, True, "280 tf per engine case, central estimate (filled blue circle)")
LEG_A_H = ("circle", A, False, "280 tf per engine case, low end (hollow blue circle)")
LEG_B_F = ("square", B, True, "250 tf per engine case, central estimate (filled purple square)")
LEG_B_H = ("square", B, False, "250 tf per engine case, low end (hollow purple square)")
LEG_BYU = ("diamond", INK, True, "BYU measured Starship launch, not a static fire (diamond)")

def footer(p, extra, line2=None):
    if line2:
        p.text(1240, 2108, line2, size=30, color=MUTED, role="footer")
    p.text(60, 2104, "Sources: PRT packet B23-SYN-1214 (numbers cleared for charts)" + ("; " + "; ".join(extra) if extra else "") + ".",
           size=34, color=MUTED, role="footer")
    p.text(3780, 2100, STAMP, size=36, bold=True, color=WARN, anchor="ra", role="stamp")

def axis_ticks(stem):
    s = (OUT / f"B23-IMG-1214_{stem}.svg").read_text()
    xs, ys = [], []
    for m in re.finditer(r'<line x1="([\d.]+)" y1="([\d.]+)" x2="([\d.]+)" y2="([\d.]+)"([^>]*)>', s):
        x1, y1, x2, y2 = map(float, m.groups()[:4])
        if "0.25" in m.group(5): continue
        if abs(y1-1740) < 0.01 and y2 < y1 and abs(x1-x2) < 0.01: xs.append(x1)
        if abs(x1-420) < 0.01 and x2 > x1 and abs(y1-y2) < 0.01: ys.append(y1)
    return sorted(set(xs)), sorted(set(ys), reverse=True)

def ytitle(p, s, size=52, x=64):
    f = font(size, True)
    tmp = Image.new("RGBA", (1600, 100), (0, 0, 0, 0))
    ImageDraw.Draw(tmp).text((0, 0), s, font=f, fill=INK)
    tmp = tmp.crop(tmp.getbbox()).rotate(90, expand=True)
    yy = int(1020 - tmp.height/2)
    p.img.alpha_composite(tmp, (x, yy))
    p.texts.append({"chart": p.chart, "text": s, "bbox": [x, yy, x+tmp.width, yy+tmp.height], "role": "axis-title", "size": size, "halo": False})

def mark_center(eid, hollow):
    a = ANCH[eid]
    return a["x"], a["y"] + (9.0 if hollow else 0.0)

# ---------------- C1 / C2 ----------------
def far_field(chart):
    p = Proof(chart)
    is_c1 = chart == "c1"
    key = "OASPL_dB" if is_c1 else "peak_Pa"
    unit = "dB" if is_c1 else "Pa"
    if is_c1:
        header(p, "C1 · Sound level vs distance from the B23 static fire",
               "Estimated overall sound level (OASPL, dB) 500 m to 15,000 m from the pad, for two thrust cases. Lines = central sweep.")
    else:
        header(p, "C2 · Peak overpressure vs distance from the B23 static fire",
               "Estimated peak overpressure (Pa) 500 m to 15,000 m from the pad, for two thrust cases. Lines = central sweep.")
    xs, ys = axis_ticks(f"{chart}-{'level' if is_c1 else 'peak'}-axes")
    xt = [500, 1000, 2000, 5000, 10000, 15000]
    assert len(xs) == len(xt)
    for x, m in zip(xs, xt):
        p.text(x, 1760, f"{m:,} m", size=46, anchor="ma", role="tick")
    yt = [105, 110, 115, 120, 125, 130, 135, 140, 145, 150, 155] if is_c1 else [20, 50, 100, 200, 500, 1000, 2000, 4000]
    assert len(ys) == len(yt)
    for y, v in zip(ys, yt):
        p.text(400, y, f"{v:,}", size=46, anchor="rm", role="tick")
    p.text(1990, 1826, "Distance from pad (m), log scale", size=52, bold=True, anchor="ma", role="axis-title")
    ytitle(p, "Sound level, OASPL (dB), linear scale" if is_c1 else "Peak overpressure (Pa), log scale")

    fm = APPR["far_field_marks"]
    def mv(s, sc, r): return next(e[key] for e in fm[s][sc] if e["r_m"] == r)
    V = 46
    LN = 34  # size of the F1/F2 qualifier lines
    def qual(x, y, lines, anchor, color=MUTED, size=None, lead=42):
        for i, ln in enumerate(lines):
            p.text(x, y + i*lead, ln, size=size or LN, anchor=anchor, role="qualifier", halo=True, color=color)
    for s_, col in (("A", A), ("B", B)):
        cx, cy = mark_center(f"{chart}-mark-{s_}-central-500", False)
        v = mv(s_, "central", 500)
        # stacked above the pair, just right of the 500 m gridline, clear of the y tick numbers
        yy = 326 if s_ == "A" else 384
        p.value_label(cx+40, yy, f"{fmt(v)} {unit}", "la", f"{chart}-mark-{s_}-central-500", v, unit, size=V, color=col,
                      leader_to=(cx+6, cy-16))
        cx, cy = mark_center(f"{chart}-mark-{s_}-low-500", True)
        v = mv(s_, "low", 500)
        ly = cy + (-52 if s_ == "A" else 52)
        p.value_label(cx+36, ly, f"{fmt(v)} {unit}", "lm", f"{chart}-mark-{s_}-low-500", v, unit, size=V, color=col)
    # low pair at 500 m: qualifier lines to the right, under the lower value
    cx, cy = mark_center(f"{chart}-mark-B-low-500", True)
    cxA, cyA5 = mark_center(f"{chart}-mark-A-low-500", True)
    wA = max(font(V, True).getlength(f"{fmt(mv(k, 'low', 500))} {unit}") for k in ("A", "B"))
    qx = cxA + 36 + wA + 36
    qual(qx, cyA5 - 52 - 18, LOWNOTE_2L, "la")
    if not is_c1:
        qual(qx, cyA5 - 52 - 18 + 84, ["peak = rms plus an assumed", "15 dB crest factor (Inference)"], "la")
    for r in (1000, 5000):
        for s_, col, dy, anc in (("A", A, -28, "mb"), ("B", B, 28, "mt")):
            cx, cy = mark_center(f"{chart}-mark-{s_}-central-{r}", False)
            v = mv(s_, "central", r)
            p.value_label(cx, cy+dy, f"{fmt(v)} {unit}", anc, f"{chart}-mark-{s_}-central-{r}", v, unit, size=V, color=col)
        for s_, col, dx, anc in (("A", A, -32, "rm"), ("B", B, 32, "lm")):
            cx, cy = mark_center(f"{chart}-mark-{s_}-low-{r}", True)
            v = mv(s_, "low", r)
            p.value_label(cx+dx, cy, f"{fmt(v)} {unit}", anc, f"{chart}-mark-{s_}-low-{r}", v, unit, size=V, color=col)
        # qualifier lines centred under the hollow pair
        cx, cyA = mark_center(f"{chart}-mark-A-low-{r}", True)
        _, cyB = mark_center(f"{chart}-mark-B-low-{r}", True)
        if r == 1000:
            bx, byB = mark_center(f"{chart}-mark-B-low-1000", True)
            bw = font(V, True).getlength(f"{fmt(mv('B', 'low', 1000))} {unit}")
            qual(bx + 32 + bw + 40, (cyA + byB)/2 - 40, LOWNOTE_2L + (["peak = rms plus an assumed", "15 dB crest factor (Inference)"] if not is_c1 else []), "lm")
        elif is_c1:
            qual(cx, max(cyA, cyB) + 44, LOWNOTE_2L, "ma")
        else:
            qual(cx, min(cyA, cyB) - 44 - 84, LOWNOTE_2L, "md")
            qual(cx, max(cyA, cyB) + 44, [F2_NOTE], "ma")
    # F2 on C2 central marks: qualifier under the B (lower) label
    if not is_c1:
        for r in (1000, 5000):
            cx, cy = mark_center(f"c2-mark-B-central-{r}", False)
            qual(cx, cy + 28 + 60, [F2_NOTE], "ma")
        cx, cy = mark_center("c2-mark-A-central-500", False)
        qual(cx+40, 384 + 58, [F2_NOTE], "la")
    sw = APPR["far_field_sweep_central"]
    for s_, col, dy, anc in (("A", A, -26, "lb"), ("B", B, 26, "lt")):
        a_ = ANCH[f"{chart}-sweep-{s_}-last"]
        v = next(e[key] for e in sw[s_] if e["r_m"] == 15000)
        p.value_label(a_["x"]+32, a_["y"]+dy, f"{fmt(v)} {unit}", anc, f"{chart}-sweep-{s_}-last", v, unit, size=V, color=col)
    if not is_c1:
        a_ = ANCH["c2-sweep-B-last"]
        qual(3540, 1250, [F2_NOTE], "rb")
    if is_c1:
        for r in (1000, 5000, 10000):
            a_ = ANCH[f"c1-mark-BYU-{r}"]
            v = next(e["OASPL_dB"] for e in APPR["byu_reference_measured_starship_launch"]["points"] if e["r_m"] == r)
            p.value_label(a_["x"]+36, a_["y"], f"{fmt(v)} dB", "lm", f"c1-mark-BYU-{r}", v, "dB", size=V, color=INK)
    # bottom band: legend rows (36 px), F1 legend line, sources
    legend(p, 440, 1894, [("line", A, True, "280 tf per engine, central sweep (blue line)"),
                         ("line", B, True, "250 tf per engine, central sweep (purple line)")], size=34, dy=52)
    legend(p, 1440, 1894, [LEG_A_F, LEG_A_H], size=34, dy=52)
    legend(p, 2680, 1894, [LEG_B_F, LEG_B_H], size=34, dy=52)
    if is_c1:
        legend(p, 440, 1998, [LEG_BYU], size=36, dy=52)
        p.text(1700, 1998, "model edge = the 500 m marks", size=36, role="note")
    else:
        p.text(440, 1998, "model edge = the 500 m marks", size=36, role="note")
        p.text(1700, 1998, "Every mark and both sweeps: " + F2_NOTE, size=36, bold=True, role="note")
    p.text(60, 2056, F1_LEGEND, size=36, bold=True, role="legend")
    footer(p, ["Gee et al., Acoustics 2025, p126 (BYU)"] if is_c1 else [], line2=None if is_c1 else F2_FOOT)
    return p

# ---------------- C3 ----------------
def c3():
    p = Proof("c3")
    header(p, "C3 · Equivalent TNT charge at three distances from the B23 static fire",
           "Each mark is ground-level TNT: " + REQ_SUB + ". Three separate distance slots; no curve.")
    xs, ys = axis_ticks("c3-charge-axes")
    assert len(xs) == 3
    for x, m in zip(xs, [500, 1000, 5000]):
        p.text(x, 1760, f"{m:,} m", size=46, anchor="ma", role="tick")
    yt = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000]
    assert len(ys) == len(yt)
    for y, v in zip(ys, yt):
        p.text(400, y, f"{v:,}", size=44, anchor="rm", role="tick")
    p.text(1990, 1826, "Distance from pad: three separate slots (not a continuous axis)", size=50, bold=True, anchor="ma", role="axis-title")
    ytitle(p, "Ground-level TNT charge (kg), log scale", size=50)
    fm = APPR["far_field_marks"]
    V = 46
    for r in (500, 1000, 5000):
        for s, col in (("A", A), ("B", B)):
            cx, cy = mark_center(f"c3-mark-{s}-central-{r}", False)
            v = next(e["ground_TNT_kg_doc_cleared"] for e in fm[s]["central"] if e["r_m"] == r)
            dx, anc = (-30, "rm") if s == "A" else (30, "lm")
            p.value_label(cx+dx, cy, f"{fmt(v)} kg", anc, f"c3-mark-{s}-central-{r}", v, "kg", size=V, color=col)
            cx, cy = mark_center(f"c3-mark-{s}-low-{r}", True)
            v = next(e["ground_TNT_kg_doc_cleared"] for e in fm[s]["low"] if e["r_m"] == r)
            p.value_label(cx+dx, cy, f"{fmt(v)} kg", anc, f"c3-mark-{s}-low-{r}", v, "kg", size=V, color=col)
    legend(p, 440, 1894, [LEG_A_F, LEG_A_H], size=36, dy=52)
    legend(p, 1740, 1894, [LEG_B_F, LEG_B_H], size=36, dy=52)
    p.text(3040, 1894, "Filled: best estimate, wide range", size=34, role="note")
    p.text(3040, 1946, "Hollow: low-end assumptions,", size=34, role="note")
    p.text(3040, 1990, "not a probability", size=34, role="note")
    p.text(440, 2010, "Every mark: " + CHARGE, size=38, bold=True, role="charge")
    p.text(3040, 2036, "model edge = the 500 m marks", size=34, role="note")
    footer(p, [])
    return p

# ---------------- C4 ----------------
def c4():
    p = Proof("c4")
    header(p, "C4 · Near-field sound level band at the camera (rms level, not peak)",
           "Bounded rms sound level ranges near the pad for camera distances of 80 m, 100 m and 160 m. Bars and band only; no peak, no TNT.")
    xs, ys = axis_ticks("c4-nearfield-axes")
    xt = [140, 145, 150, 155, 160, 165, 170, 175]
    assert len(xs) == len(xt)
    for x, v in zip(xs, xt):
        p.text(x, 1760, str(v), size=46, anchor="ma", role="tick")
    for y, r in zip(ys, [160, 100, 80]):  # ys runs bottom to top; 80 m row is at the top
        p.text(400, y, f"{r} m", size=50, bold=True, anchor="rm", role="tick")
    p.text(1990, 1826, "rms sound level (dB), linear scale", size=52, bold=True, anchor="ma", role="axis-title")
    ytitle(p, "Camera distance (category rows)")
    nf = APPR["near_field_band_rms"]
    V = 44
    for row in nf["by_range"]:
        r = row["r_m"]
        for s, col in (("A", A), ("B", B)):
            lo, hi = row[f"case{s}_dB"]
            a_lo = ANCH[f"c4-bar-{r}-{s}-lo"]; a_hi = ANCH[f"c4-bar-{r}-{s}-hi"]
            p.value_label(a_lo["x"]-18, a_lo["y"], f"{fmt(lo)} dB", "rm", f"c4-bar-{r}-{s}-lo", lo, "dB", size=V, color=col)
            p.value_label(a_hi["x"]+18, a_hi["y"], f"{fmt(hi)} dB", "lm", f"c4-bar-{r}-{s}-hi", hi, "dB", size=V, color=col)
    # band edges
    blo, bhi = nf["overall_dB"]
    tl = ANCH["c4-band-tl"]; tr = ANCH["c4-band-tr"]
    p.value_label(tl["x"]+14, tl["y"]+44, f"{blo} dB", "lm", "c4-band-left-edge", blo, "dB", size=V, color=INK)
    p.value_label(tr["x"]-14, tr["y"]+44, f"{bhi} dB", "rm", "c4-band-right-edge", bhi, "dB", size=V, color=INK)
    p.text(460, 335, "Grey area = overall band", size=38, bold=True, role="note")
    legend(p, 440, 1900, [("band", "#A9ADB3", True, f"overall band {blo} to {bhi} dB"), ("bar", A, True, "280 tf per engine case (blue bar)"),
                         ("bar", B, True, "250 tf per engine case (purple bar)")], size=40, dy=58)
    full = "Overall band (grey): " + nf["label"]
    cut = full.index("not modeled;") + len("not modeled;")
    p.text(1560, 1896, full[:cut], size=36, role="note")
    p.text(1560, 1944, full[cut:].strip(), size=36, role="note")
    p.text(1560, 1996, "Quantity: " + nf["quantity"] + ".   Camera: " + APPR["text_labels"]["camera"] + ".", size=36, bold=True, role="note")
    footer(p, ["Kellison and Casiano 2025 JASA-EL 5(10) 103601 (near-field anchor)"])
    return p

# ---------------- C5 ----------------
def c5():
    p = Proof("c5")
    header(p, "C5 · Sound level shift by bearing around the B23 pad",
           "Plan view, north up, bearing clockwise. Each spoke is a bearing of the receiver from the pad; bars show the level shift (dB) from 0.")
    cx, cy, rmax = 1990.0, 1020.0, 660.0
    def rad(d): return (d + 6) / 10 * rmax
    def pos(bearing, d, extra=0):
        rr = rad(d) + extra
        t = math.radians(bearing)
        return cx + rr*math.sin(t), cy - rr*math.cos(t)
    # bearing labels outside outer ring
    for bdeg in range(0, 360, 30):
        x, y = pos(bdeg, 4, 40)
        t = math.radians(bdeg)
        sx, sy = math.sin(t), -math.cos(t)
        anchor = ("lm" if sx > 0.3 else "rm" if sx < -0.3 else "mm")
        if abs(sx) <= 0.3: anchor = "mb" if sy < 0 else "mt"
        p.text(x + (10 if sx > 0.3 else -10 if sx < -0.3 else 0), y, f"{bdeg}°", size=48, bold=True, anchor=anchor, role="tick")
    # radial dB scale: numbered rings listed in the left panel (rings drawn every 2 dB)
    # bar value labels: placed by hand just beyond each bar end (anchor checked against anchors.json)
    tab = {row["az_deg"]: row for row in APPR["refraction_bounds_by_bearing"]["table"]}
    place = {  # bearing: (dx, dy, anchor) offset from the bar-end anchor
        0: (0, -62, "mb"), 30: (50, -40, "lm"), 60: (60, 30, "lm"),         90: (0, -56, "mb"),
        120: (40, -50, "lm"), 150: (-40, -50, "rm"), 180: (40, 10, "lm"), 210: (-60, 30, "rm"),
        240: (-50, 40, "rm"), 270: (0, -50, "mb"), 300: (40, -56, "lm"), 330: (-50, -40, "rm"),
    }
    for bdeg, row in tab.items():
        for which in ("delta_dB_low", "delta_dB_high"):
            v = row[which]
            if v == 0.0: continue
            tag = "dlow" if which == "delta_dB_low" else "dhigh"
            eid = f"c5-{tag}-{bdeg}-at-value"
            an = ANCH[eid]
            dx, dy, anc = place[bdeg]
            if which == "delta_dB_low":
                tt = math.radians(bdeg)
                ox, oy = pos(bdeg, 0, 80)
                an = {"x": ox, "y": oy}; dx, dy, anc = 0, 0, "mm"
            col = LOW_BAR if which == "delta_dB_low" else HIGH_BAR
            txt = f"{v:+.1f} dB".replace("-", "−")
            p.value_label(an["x"]+dx, an["y"]+dy, txt, anc, eid, v, "dB", size=44, color=col)
    # camera bearing label, lower right of plot
    cam = APPR["refraction_bounds_by_bearing"]["camera_bearing_deg"]
    a = ANCH["c5-camera-bearing"]
    lab = SIDE["elements"]["c5-camera-bearing"]["label"]
    p.value_label(a["x"]+330, a["y"]+150, lab, "lm", "c5-camera-bearing", cam["value"], "deg", size=42, color=INK,
                  leader_to=(a["x"]+14, a["y"]+30))
    # left panel
    p.text(60, 330, "Bearing = direction of the", size=40, role="note")
    p.text(60, 382, "receiver from the pad.", size=40, role="note")
    legend(p, 60, 470, [("bar", HIGH_BAR, True, "teal bar: high bound"), ("bar", LOW_BAR, True, "grey bar: low bound")], size=40, dy=60)
    p.text(60, 620, "Radial scale: dB shift,", size=40, role="note")
    p.text(60, 672, "linear, −6 to +4 dB.", size=40, role="note")
    p.text(60, 724, "Rings, inner to outer:", size=40, role="note")
    for i, d in enumerate((-6, -4, -2, 0, 2, 4)):
        lab = ("−6 dB (centre)" if d == -6 else "0 dB" if d == 0 else f"{d:+d} dB".replace("-", "−"))
        yy = 780 + i*52
        p.d.ellipse((110-14, yy+22-14, 110+14, yy+22+14), outline=INK, width=3)
        p.text(150, yy, lab, size=40, role="ringscale")
    p.text(60, 1130, "Chart note:", size=40, role="note")
    p.text(60, 1182, SIDE["elements"]["c5-bounds-label"]["label"], size=40, bold=True, role="note")
    p.text(60, 1250, "A bound of 0 dB draws no bar.", size=40, role="note")
    footer(p, [])
    return p

if __name__ == "__main__":
    recs = {"texts": [], "values": []}
    for p in (far_field("c1"), far_field("c2"), c3(), c4(), c5()):
        print(p.save(), "values printed:", len(p.values))
        recs["texts"] += p.texts; recs["values"] += p.values
        np.save(DEST / f"qc/geom_{p.chart}.npy", p.geom)
    (DEST / "qc/labels.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False))
