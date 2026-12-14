#!/usr/bin/env python3
"""B23 static-fire acoustics v2 (Elara, B23-ACOU-1214). Reads Sprucc inputs. Far-field model valid r>=500 m only.
Near-field (<500 m, incl. camera 80-160 m): NO model number / NO TNT equivalent; anchored-range only (Kellison & Casiano 2025)."""
import json, math
import numpy as np
D = "/workspace/b23-static-fire-acoustics/"
S = json.load(open("/workspace/b23-static-fire/sprucc_inputs.json"))
G0 = 9.80665
T_C, RH, P_KPA = 24.1, 52.7, 101.66          # KBRO interpolated to 21:25 UTC 11 Dec 2026
WIND_FROM, CAM_BRG = 140.0, 204.0
WIND_TO = (WIND_FROM + 180) % 360
theta = (CAM_BRG - WIND_TO + 540) % 360 - 180   # angle between receiver bearing and downwind direction
cosd = math.cos(math.radians(theta))
MARKS = [500.0, 1000.0, 5000.0]

# thrust cases (CONFLICT - OPEN, no winner)
CASES = {"A_280tf_Raptor3_SpaceX_X_post": 2.746e6, "B_250tf_spacex_com": 2.452e6}
# low/central/high scenario knobs (Inference unless noted)
K = {
 "low":     dict(eta=0.002,  throttle=0.9, U=S["exit_velocity_m_s"]["low"],     DI=0.0, ground=3.0, inst=-6.0, refr=-5.0*abs(cosd), crest=10.0),
 "central": dict(eta=0.0035, throttle=1.0, U=S["exit_velocity_m_s"]["central"], DI=2.5, ground=6.0, inst=-3.0, refr=-1.1,           crest=15.0),
 "high":    dict(eta=0.01,   throttle=1.0, U=S["exit_velocity_m_s"]["high"],    DI=5.0, ground=6.0, inst=0.0,  refr=1.0,            crest=20.0),
}
N = S["n_engines"]["central"]; DEXIT = {"low": 1.25, "central": 1.30, "high": 1.35}

def alpha(f):
    T = T_C + 273.15; T0 = 293.15; T01 = 273.16; pr = 101.325; pa = P_KPA
    C = -6.8346 * (T01 / T) ** 1.261 + 4.6151; h = RH * (10 ** C) / (pa / pr)
    frO = (pa / pr) * (24 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
    frN = (pa / pr) * (T / T0) ** -0.5 * (9 + 280 * h * math.exp(-4.170 * ((T / T0) ** (-1 / 3) - 1)))
    return 8.686 * f ** 2 * (1.84e-11 * (pa / pr) ** -1 * (T / T0) ** 0.5 + (T / T0) ** -2.5 * (0.01275 * math.exp(-2239.1 / T) / (frO + f ** 2 / frO) + 0.1068 * math.exp(-3352.0 / T) / (frN + f ** 2 / frN)))
BANDS = 1000.0 * 2.0 ** (np.arange(-30, 1) / 3.0)
def shape(fp):
    x = np.log10(BANDS / fp); w = 10 ** (np.where(x < 0, 12 * x, -15 * x) / 10); return w / w.sum()
AL = np.array([alpha(f) for f in BANDS])
def kg(Z): return 808 * (1 + (Z / 4.5) ** 2) / math.sqrt((1 + (Z / 0.048) ** 2) * (1 + (Z / 0.32) ** 2) * (1 + (Z / 1.35) ** 2))
def invZ(ratio):
    lo, hi = 0.05, 1e6
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        if kg(mid) > ratio: lo = mid
        else: hi = mid
    return math.sqrt(lo * hi)
def gee_launch(F, U, r_h):   # Gee/Mathews Eq.(1): eta .0035, DI 5, +6 ground, 20 deg elevation
    r = r_h / math.cos(math.radians(20)); return 10 * math.log10(0.0035 * F * U / r ** 2) + 117

def run(case, Fe, sc):
    k = K[sc]; F = N * Fe * k["throttle"]; U = k["U"]
    Wm = 0.5 * F * U; Wa = k["eta"] * Wm; Lw = 10 * math.log10(Wa / 1e-12)
    fp = 0.02 * U / (DEXIT[sc] * math.sqrt(N)); sh = shape(fp)
    def at(r):
        Lg = Lw - 10 * math.log10(4 * math.pi * r ** 2) + k["DI"] + k["ground"] + k["inst"]
        La = 10 * math.log10(float(np.sum(sh * 10 ** (-AL * r / 10))))
        ramp = min(1.0, max(0.0, (r - 1000) / 4000)); L = Lg + La + k["refr"] * ramp
        prms = 20e-6 * 10 ** (L / 20); pk = prms * 10 ** (k["crest"] / 20); Z = invZ(pk / (P_KPA * 1000)); Wf = (r / Z) ** 3
        cap = gee_launch(N * Fe, K["central"]["U"], r)   # Starship Flight-5/6-calibrated launch envelope at this horiz. range
        return dict(r_m=r, OASPL_dB=round(L, 1), p_rms_Pa=round(prms, 1), p_peak_Pa=round(pk, 1), p_peak_psf=round(pk / 47.88, 2),
                    Z_m_kg13=round(Z, 1), TNT_free_air_kg=float(f"{Wf:.3g}"), TNT_ground_kg=float(f"{Wf/1.8:.3g}"),
                    launch_envelope_OASPL_dB=round(cap, 1), exceeds_launch_envelope=bool(L > cap + 0.05),
                    model_edge_flag=bool(r <= 500.0), Z_within_KB_range=bool(Z <= 40))
    return dict(case=case, scenario=sc, F_total_N=F, OAPWL_dB=round(Lw, 1), peak_freq_Hz=round(fp, 1), marks=[at(r) for r in MARKS],
                sweep=[at(float(r)) for r in sorted(set([500.0, 600, 800, 1000, 1500, 2000, 3000, 5000, 7000, 9000, 12000, 15000]))])

def nearfield():
    # Anchor: Kellison & Casiano 2025 JASA-EL 5(10) 103601, Artemis I ML tower sensors at 2 and 4 De_eff (De_eff=7.06 m -> 14 m, 28 m)
    DeS = 7.06; L4 = 163.0; L2 = 171.0      # read from text: 4De data ~3 dB below 166 pred; 2De data ~2 dB above 169 pred (Inference on reading)
    DeB = 1.30 * math.sqrt(N)                # equivalent single-nozzle diameter of 33 x 1.30 m (Inference)
    out = []
    for r in (80.0, 100.0, 160.0):
        x = r / DeB
        lo = L4 - 20 * math.log10(x / 4.0)                   # spherical decay from 4-De data
        hi = L2 - 10 * math.log10(x / 2.0)                   # cylindrical decay from 2-De data
        mid = L4 - 15 * math.log10(x / 4.0)
        out.append(dict(r_m=r, x_in_De=round(x, 1), unscaled_low=round(lo, 1), unscaled_mid=round(mid, 1), unscaled_high=round(hi, 1)))
    # power scaling: SLS OAPWL 202.4 dB (measured, Kellison & Gee 2023) vs B23 OAPWL (eta .35%, Sprucc F,U)
    res = {}
    for case, Fe in CASES.items():
        Wa = 0.0035 * 0.5 * N * Fe * K["central"]["U"]; Lw = 10 * math.log10(Wa / 1e-12)
        d = Lw - 202.4 - 20 * math.log10(DeB / DeS)
        res[case] = dict(B23_OAPWL_dB=round(Lw, 1), delta_vs_SLS_dB=round(d, 1))
    sc = res["A_280tf_Raptor3_SpaceX_X_post"]["delta_vs_SLS_dB"]; scB = res["B_250tf_spacex_com"]["delta_vs_SLS_dB"]
    for o in out:
        o["bounded_range_dB_caseA"] = [o["unscaled_low"], round(o["unscaled_high"] + sc, 1)]
        o["bounded_range_dB_caseB"] = [o["unscaled_low"], round(o["unscaled_high"] + scB, 1)]
        o["bounded_range_rms_Pa_caseA"] = [round(20e-6 * 10 ** (o["bounded_range_dB_caseA"][0] / 20)), round(20e-6 * 10 ** (o["bounded_range_dB_caseA"][1] / 20))]
    return dict(label="ANCHORED to measured near-pad data from SLS Artemis I (ML tower), NOT MODELED; no peak value, no TNT equivalent (crest factor Not found in near field)", anchor="Kellison & Casiano 2025 (SLS Artemis I ML tower): 162 to >170 dB OASPLmax at 2 and 4 De_eff, De_eff=7.06 m, source ~10 De downstream",
                De_B23_equiv_m=round(DeB, 2), by_range=out, power_scaling=res,
                bounds_text="lower = spherical decay from 4-De datum, no power scaling; upper = cylindrical decay from 2-De datum + power scaling")

def azimuth_bounds():
    rows = []
    for az in range(0, 360, 30):
        c = math.cos(math.radians((az - WIND_TO + 540) % 360 - 180))
        rows.append(dict(az_deg=az, delta_dB_low=round(-5 * abs(c) if c < 0 else 0.0, 1), delta_dB_high=round(3 * c if c > 0 else 0.0, 1)))
    return rows

if __name__ == "__main__":
    res = dict(model="B23-ACOU-1214 v2 (Elara)", status="PROVISIONAL / PRT Step 2 REVIEW basis", air=dict(T_C=T_C, RH_pct=RH, p_kPa=P_KPA),
               camera=dict(bearing_from_OLM_deg=CAM_BRG, wind_from_deg=WIND_FROM, wind_toward_deg=WIND_TO, angle_from_downwind_deg=round(theta, 1),
                           cos=round(cosd, 2), note="receiver is ~116 deg off downwind: slightly upwind/crosswind side, so refraction bound skews negative"),
               label="equivalent TNT = a charge giving the same peak overpressure at this distance; NOT energy released",
               far_field={}, near_field=nearfield(), azimuth_refraction_bounds=azimuth_bounds(), sprucc_inputs_ref="/workspace/b23-static-fire/sprucc_inputs.json")
    for case, Fe in CASES.items():
        res["far_field"][case] = {sc: run(case, Fe, sc) for sc in ("low", "central", "high")}
    res["camera_headline"] = "beyond far-field model range at 80-160 m; no model number, no TNT equivalent"
    json.dump(res, open(D + "B23-ACOU-1214_sidecar_v2.json", "w"), indent=1)
    for case in res["far_field"]:
        print(case)
        for sc in ("low", "central", "high"):
            s = res["far_field"][case][sc]; print(" ", sc, "F=%.1f MN OAPWL %.1f fp %.1f" % (s["F_total_N"] / 1e6, s["OAPWL_dB"], s["peak_freq_Hz"]))
            for m in s["marks"]: print("    %5.0f m OASPL %5.1f prms %7.1f pk %7.1f Pa (%6.2f psf) Z %5.1f TNTgnd %.3g kg launchcap %.1f exceed=%s KB=%s" % (m["r_m"], m["OASPL_dB"], m["p_rms_Pa"], m["p_peak_Pa"], m["p_peak_psf"], m["Z_m_kg13"], m["TNT_ground_kg"], m["launch_envelope_OASPL_dB"], m["exceeds_launch_envelope"], m["Z_within_KB_range"]))
    print(json.dumps(res["near_field"], indent=1)); print(res["camera"])
