"""Verify reading-proof printed values against approved.json, label placement vs anchors.json, and required strings."""
import json, re
from pathlib import Path
from PIL import Image
D = Path("/workspace/b23-static-fire-acoustics")
RP = D / "labeled"
A = json.loads((D / "build-out/src/B23-ACOU-1214_approved.json").read_text())
AN = json.loads((D / "build-out/out/anchors.json").read_text())
L = json.loads((RP / "qc/labels.json").read_text())

def fm(s, sc, r, key): return next(e[key] for e in A["far_field_marks"][s][sc] if e["r_m"] == r)
exp = {c: {} for c in ["c1","c2","c3","c4","c5"]}
for ch, key in (("c1","OASPL_dB"), ("c2","peak_Pa")):
    for s in "AB":
        for sc in ("central","low"):
            for r in (500,1000,5000): exp[ch][f"{ch}-mark-{s}-{sc}-{r}"] = fm(s, sc, r, key)
        exp[ch][f"{ch}-sweep-{s}-last"] = next(e[key] for e in A["far_field_sweep_central"][s] if e["r_m"] == 15000)
for p in A["byu_reference_measured_starship_launch"]["points"]: exp["c1"][f"c1-mark-BYU-{p['r_m']}"] = p["OASPL_dB"]
for s in "AB":
    for sc in ("central","low"):
        for r in (500,1000,5000): exp["c3"][f"c3-mark-{s}-{sc}-{r}"] = fm(s, sc, r, "ground_TNT_kg_doc_cleared")
for row in A["near_field_band_rms"]["by_range"]:
    for s in "AB":
        lo, hi = row[f"case{s}_dB"]
        exp["c4"][f"c4-bar-{row['r_m']}-{s}-lo"] = lo; exp["c4"][f"c4-bar-{row['r_m']}-{s}-hi"] = hi
exp["c4"]["c4-band-left-edge"], exp["c4"]["c4-band-right-edge"] = A["near_field_band_rms"]["overall_dB"]
for row in A["refraction_bounds_by_bearing"]["table"]:
    for w, tag in (("delta_dB_low","dlow"), ("delta_dB_high","dhigh")):
        if row[w] != 0.0: exp["c5"][f"c5-{tag}-{row['az_deg']}-at-value"] = row[w]
exp["c5"]["c5-camera-bearing"] = A["refraction_bounds_by_bearing"]["camera_bearing_deg"]["value"]

def num(text):
    m = re.search(r"[-−+]?\d[\d,]*\.?\d*", text)
    return float(m.group(0).replace(",", "").replace("−", "-")) if m else None

bad = 0; counts = {}
for ch in exp:
    vals = [v for v in L["values"] if v["chart"] == ch]
    data_vals = [v for v in vals if not v["element"].startswith("c5-ring-")]
    counts[ch] = len(data_vals)
    seen = set()
    for v in vals:
        if v["element"].startswith("c5-ring-"): continue
        e = v["element"]; seen.add(e)
        if e not in exp[ch]: print("UNEXPECTED", ch, e); bad += 1; continue
        want = exp[ch][e]
        if float(v["value"]) != float(want) or num(v["text"]) != float(want):
            print("MISMATCH", ch, e, v["text"], v["value"], "expected", want); bad += 1
        # placement: distance from label box to the element anchor
        if e in AN:
            ax, ay = AN[e]["x"], AN[e]["y"]
            if ("low" in e and "-mark-" in e): ay += 9  # hollow anchor is top of outline
            x0, y0, x1, y1 = v["bbox"]
            dx = max(x0 - ax, 0, ax - x1); dy = max(y0 - ay, 0, ay - y1)
            dist = (dx*dx + dy*dy) ** 0.5
            lim = 420 if ch == "c5" or e.endswith("500") and ch in ("c1","c2") else 120
            if dist > lim: print("FAR", ch, e, round(dist), v["text"])
    missing = set(exp[ch]) - seen
    if missing: print("MISSING", ch, sorted(missing)); bad += 1
    dup = len(data_vals) - len(seen)
    if dup: print("DUP", ch, dup)

# required strings present in each chart's text records
texts = {c: [t["text"] for t in L["texts"] if t["chart"] == c] for c in exp}
req = {
 "all": ["PROVISIONAL: provisional estimate, not a measurement, not a yield", "CONFLICT - OPEN: thrust per engine 280 tf vs 250 tf; no winner picked",
         "READING PROOF, not the final plate, not PRT-passed"],
 "c1": ["hollow mark = low-end assumptions, not a probability; filled mark = central, best estimate under stated assumptions"],
 "c2": ["hollow mark = low-end assumptions, not a probability; filled mark = central, best estimate under stated assumptions"],
 "c5": ["bounds from Inference, not a measured pattern", "camera bearing about 204 degrees (195 to 215), Inference"],
}
for ch in exp:
    allt = " | ".join(texts[ch])
    for s in req["all"] + req.get(ch, []):
        if s not in texts[ch]: print("REQ MISSING", ch, s); bad += 1
    if not any(t.startswith("Sources:") for t in texts[ch]): print("NO SOURCES", ch); bad += 1
    if ch in ("c1","c2"):
        n = texts[ch].count("not a probability")
        print(ch, "'not a probability' lines:", n, "| 'low-end assumptions,' lines:", texts[ch].count("low-end assumptions,"))
    if ch == "c2":
        print("c2 crest-factor mentions:", sum(t.count("crest factor (Inference)") for t in texts[ch]))
        if not any(t.startswith("Inference: crest factor, installation loss, directivity, efficiency, refraction.") for t in texts[ch]): print("F2 footer missing"); bad += 1
    if ch == "c3":
        sub = "a charge giving the same peak overpressure at this distance, not energy released"
        print("c3 texts containing required charge phrase:", sum(sub in t for t in texts[ch]))
    if ch == "c4":
        lab = A["near_field_band_rms"]["label"]
        joined = " ".join(texts[ch])
        print("c4 band note complete:", all(part in joined for part in lab.split("; ")))
for ch in exp:
    for suf in ("",):
        im = Image.open(RP / f"B23-IMG-1214_{ch}-labeled{suf}.png")
        exp_size = (3840, 2160)
        if im.size != exp_size: print("SIZE", ch, suf, im.size); bad += 1
        # background corner colour
        px = im.convert("RGB").getpixel((5, 2155 if not suf else 1075))
        if px != (0xD6, 0xD0, 0xC8): print("BG", ch, suf, px)
print("counts (data values printed):", counts, "total", sum(counts.values()))
print("problems:", bad)
