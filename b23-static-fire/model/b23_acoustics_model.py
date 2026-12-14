#!/usr/bin/env python3
"""B23 static fire acoustic / equivalent-charge model (Elara, B23-ACOU-1214 working draft).
All vehicle inputs are PLACEHOLDERS until Sprucc supplies sourced values. Status labels in INPUTS."""
import json, math, sys
import numpy as np

# ---------------- INPUTS (edit / override via JSON arg) ----------------
INPUTS = {
  # --- vehicle: PLACEHOLDERS, awaiting Sprucc ---
  "n_engines":            {"low": 33, "central": 33, "high": 33, "status": "Placeholder (news: 33 lit; Sprucc to confirm)"},
  "thrust_per_engine_N":  {"low": 2.26e6, "central": 2.5e6, "high": 2.75e6, "status": "Placeholder (Raptor 2 ~230 tf .. Raptor 3 ~280 tf class; Sprucc to supply)"},
  "throttle_fraction":    {"low": 0.9, "central": 1.0, "high": 1.0, "status": "Placeholder (static-fire throttle not found)"},
  "exit_velocity_m_s":    {"low": 3000, "central": 3200, "high": 3300, "status": "Placeholder (Gee et al. used U=3.2 km/s for Raptor 2)"},
  "nozzle_exit_diam_m":   {"low": 1.3, "central": 1.3, "high": 1.3, "status": "Placeholder (Sprucc to supply)"},
  # --- acoustics ---
  "acoustic_efficiency":  {"low": 0.002, "central": 0.0035, "high": 0.01, "status": "SP-8072 range 0.2-1% (Inference band); 0.35% central = Gee/Mathews value, Verified in AAS2025 p126"},
  "directivity_index_dB": {"low": 0.0, "central": 5.0, "high": 5.0, "status": "5 dB = Gee peak DI (Verified, AAS2025); 0 dB low = off-peak bearing (Inference)"},
  "ground_gain_dB":       {"low": 3.0, "central": 6.0, "high": 6.0, "status": "+6 hard ground per Gee; +3 partly soft (Inference)"},
  "installation_suppr_dB":{"low": -6.0, "central": -3.0, "high": 0.0, "status": "Inference: deflector+deluge under plume for whole static fire (launch eq. calibrated after liftoff)"},
  "refraction_bound_dB":  {"low": -5.0, "central": 0.0, "high": 3.0, "status": "Inference bounds; Gee F5 vs F6 differ 3-4 dB at 10 km from meteorology (Verified). Ramp 0 at 1 km -> full at 5 km"},
  "crest_factor_dB":      {"low": 10.0, "central": 15.0, "high": 20.0, "status": "Inference: Lpk - OASPLmax(1 s). Starship-specific value Not found"},
  "strouhal_peak":        {"low": 0.02, "central": 0.02, "high": 0.02, "status": "SP-8072-style peak Strouhal (Inference); gives ~8 Hz, consistent with Gee 4-16 Hz at 10.5 km"},
  # --- test-day air (KBRO METAR interpolated to 21:25 UTC 11 Dec 2026) ---
  "T_C": 24.1, "RH_pct": 52.7, "p_kPa": 101.66,
}
DIST_MARKS_M = [1000, 2000, 5000, 9000]
NEAR_FIELD_LIMIT_M = 500.0
SURFACE_BURST_FACTOR = 1.8

def iso9613_alpha_dB_per_m(f, T_C, RH, p_kPa):
    T = T_C + 273.15; T0 = 293.15; T01 = 273.16; pr = 101.325; pa = p_kPa
    C = -6.8346 * (T01 / T) ** 1.261 + 4.6151
    h = RH * (10 ** C) / (pa / pr)
    frO = (pa / pr) * (24 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
    frN = (pa / pr) * (T / T0) ** -0.5 * (9 + 280 * h * math.exp(-4.170 * ((T / T0) ** (-1 / 3) - 1)))
    return 8.686 * f ** 2 * (1.84e-11 * (pa / pr) ** -1 * (T / T0) ** 0.5 + (T / T0) ** -2.5 * (
        0.01275 * math.exp(-2239.1 / T) / (frO + f ** 2 / frO) + 0.1068 * math.exp(-3352.0 / T) / (frN + f ** 2 / frN)))

BANDS = 1000.0 * 2.0 ** (np.arange(-30, 1) / 3.0)  # ~1 Hz .. 1 kHz third-octaves
def spectrum_shape(fp):
    # Inference: +12 dB/decade below peak, -15 dB/decade above (Gee: roll-off steeper than 10 dB/dec)
    x = np.log10(BANDS / fp)
    rel = np.where(x < 0, 12 * x, -15 * x)
    w = 10 ** (rel / 10); return w / w.sum()

def kinney_graham_ratio(Z):  # Ps/Pa, free-air TNT, Z in m/kg^(1/3)
    return 808 * (1 + (Z / 4.5) ** 2) / math.sqrt((1 + (Z / 0.048) ** 2) * (1 + (Z / 0.32) ** 2) * (1 + (Z / 1.35) ** 2))

def invert_Z(ratio):
    lo, hi = 0.05, 1e6
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if kinney_graham_ratio(mid) > ratio: lo = mid
        else: hi = mid
    return math.sqrt(lo * hi)

def scenario(case, inp):
    g = lambda k: inp[k][case]
    F = g("n_engines") * g("thrust_per_engine_N") * g("throttle_fraction")
    U = g("exit_velocity_m_s"); eta = g("acoustic_efficiency")
    W_mech = 0.5 * F * U; W_ac = eta * W_mech
    Lw = 10 * math.log10(W_ac / 1e-12)
    D_eff = g("nozzle_exit_diam_m") * math.sqrt(g("n_engines"))
    fp = g("strouhal_peak") * U / D_eff
    shape = spectrum_shape(fp)
    alpha = np.array([iso9613_alpha_dB_per_m(f, inp["T_C"], inp["RH_pct"], inp["p_kPa"]) for f in BANDS])
    pa = inp["p_kPa"] * 1000
    def at(r):
        L_geo = Lw - 10 * math.log10(4 * math.pi * r ** 2) + g("directivity_index_dB") + g("ground_gain_dB") + g("installation_suppr_dB")
        L_abs = 10 * math.log10(float(np.sum(shape * 10 ** (-alpha * r / 10))))
        ramp = min(1.0, max(0.0, (r - 1000) / 4000))
        L = L_geo + L_abs + g("refraction_bound_dB") * ramp
        prms = 20e-6 * 10 ** (L / 20); ppk = prms * 10 ** (g("crest_factor_dB") / 20)
        Z = invert_Z(ppk / pa); Wfree = (r / Z) ** 3
        return {"r_m": r, "OASPL_dB": round(L, 1), "atm_absorption_dB": round(L_abs, 2), "p_rms_Pa": round(prms, 1),
                "Lpk_dB": round(L + g("crest_factor_dB"), 1), "p_peak_Pa": round(ppk, 1), "p_peak_psf": round(ppk / 47.88, 2),
                "Z_m_per_kg13": round(Z, 1), "equiv_TNT_free_air_kg": float(f"{Wfree:.3g}"),
                "equiv_TNT_surface_kg": float(f"{Wfree / SURFACE_BURST_FACTOR:.3g}"), "near_field_flag": r < NEAR_FIELD_LIMIT_M}
    dists = sorted(set([float(round(d)) for d in np.logspace(2, math.log10(15000), 40)] + [float(d) for d in DIST_MARKS_M]))
    return {"case": case, "total_thrust_N": F, "mech_power_W": W_mech, "acoustic_power_W": W_ac, "OAPWL_dB_re_1pW": round(Lw, 1),
            "peak_freq_Hz": round(fp, 1), "sweep": [at(r) for r in dists], "marks": [at(float(r)) for r in DIST_MARKS_M]}

def check_against_gee():
    # Reproduce Gee AAS2025 Eq.(1) launch case: eta .0035, F 74 MN, U 3.2 km/s, 20 deg elevation, 1/5/10 km
    out = []
    for xh, meas in [(1000, 145.7), (5000, 131.5), (10000, 125.2)]:
        r = xh / math.cos(math.radians(20))
        out.append({"horiz_km": xh / 1000, "eq1_dB": round(10 * math.log10(0.0035 * 74e6 * 3200 / r ** 2) + 117, 1), "measured_dB": meas})
    return out

if __name__ == "__main__":
    inp = INPUTS
    if len(sys.argv) > 1:
        inp = {**INPUTS, **json.load(open(sys.argv[1]))}
    res = {"model": "B23-ACOU-1214 working draft (Elara)", "status": "PROVISIONAL - vehicle inputs are placeholders",
           "inputs": inp, "gee_eq1_check": check_against_gee(),
           "scenarios": {c: scenario(c, inp) for c in ("low", "central", "high")},
           "labels": {"equiv_charge": "a charge giving the same peak overpressure at this distance - NOT energy released",
                      "near_field": f"r < {NEAR_FIELD_LIMIT_M} m: compact-source model invalid (plume/deflector region)"}}
    # Launch-envelope cap: Gee Eq.(1) (calibrated on Flight 5/6 launch, 145.7/131.5/125.2 dB measured) with central thrust/U,
    # crest 15 dB. Inference: a pad static fire should not exceed a launch's max level at the same range.
    cen = res["scenarios"]["central"]; cap = []
    for r in DIST_MARKS_M:
        rs = r / math.cos(math.radians(20)); L = 10 * math.log10(0.0035 * cen["total_thrust_N"] * inp["exit_velocity_m_s"]["central"] / rs ** 2) + 117
        ppk = 20e-6 * 10 ** ((L + 15) / 20); Z = invert_Z(ppk / (inp["p_kPa"] * 1000)); Wf = (r / Z) ** 3
        cap.append({"r_m": r, "OASPL_dB": round(L, 1), "p_peak_Pa": round(ppk, 1), "equiv_TNT_surface_kg": float(f"{Wf/1.8:.3g}")})
    res["launch_envelope_cap"] = cap
    res["anchor_bound"] = "Gee et al. 2024 (F5): flyback boom 0.34 kPa was the highest-amplitude event at all 8 stations (9.7-35.5 km), so launch-noise peaks at ~10 km < ~340 Pa"
    print("CAP", json.dumps(cap))
    json.dump(res, open("B23-ACOU-1214_sidecar.json", "w"), indent=1)
    print(json.dumps(res["gee_eq1_check"]))
    for c in ("low", "central", "high"):
        s = res["scenarios"][c]
        print(c, "F=%.1f MN" % (s["total_thrust_N"] / 1e6), "OAPWL", s["OAPWL_dB_re_1pW"], "fp", s["peak_freq_Hz"])
        for m in s["marks"]:
            print("  %5.1f km OASPL %5.1f  abs %5.2f  pk %7.1f Pa (%5.2f psf)  Lpk %5.1f  TNTsurf %.3g kg  TNTfree %.3g kg" % (
                m["r_m"] / 1000, m["OASPL_dB"], m["atm_absorption_dB"], m["p_peak_Pa"], m["p_peak_psf"], m["Lpk_dB"], m["equiv_TNT_surface_kg"], m["equiv_TNT_free_air_kg"]))
