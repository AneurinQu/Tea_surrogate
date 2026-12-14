"""Calibrated mug CFD for Yorkshire Tea: the one file to import.

    from calibrated_cfd import brew
    r = brew(tea_g=3.125, water_ml=250, temp=85, time=4)
    r["A_per_cm"]   # tea strength, absorbance per cm at 445 nm

Calibrated on 14 Dec 2026 to our 14-brew log (calibration/):
  * heat loss of the mug scaled by HEAT_LOSS_SCALE (end-temp RMS 2.3 C fitted, 1.6 C held out)
  * A_per_cm = K * concentration (mg GAE/mL), K fitted with a camera-ceiling model
    (held-out RMS 0.105 A/cm; leave-one-out 0.135 A/cm, ~15% median error)
"""
import os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfd"))
import convection_sim as _cs          # noqa: E402
import teabag_mug_sim as _mug         # noqa: E402

HEAT_LOSS_SCALE = 0.75   # x the mug's default heat-loss coefficients
K = 1.543                # A per cm per (mg/mL)
A_MAX = 3.40             # phone-camera ceiling (only for camera_A)
TEA_G_DEFAULT = 3.125    # one Yorkshire Tea bag (assumed; not weighed)
BOUNDS = _cs.BREW_BOUNDS

for _k in ("U_INNER", "H_TOP", "H_TOP_RAD", "H_OUTER"):
    setattr(_mug, _k, getattr(_mug, _k) * HEAT_LOSS_SCALE)


def camera_A(A_per_cm, path_cm):
    """What our phone-camera method would read through path_cm of tea (saturates at A_MAX)."""
    return -np.log10(10 ** (-A_per_cm * path_cm) + 10 ** (-A_MAX))


def brew(tea_g=TEA_G_DEFAULT, water_ml=250.0, temp=85.0, time=4.0, history=False):
    """Run one calibrated CFD brew (~5-15 s).

    tea_g 1-6 g, water_ml 150-400 mL, temp 60-100 C (pour), time 0.5-10 min.
    Returns dict: A_per_cm, mg_per_mL, T_end_C; with history=True also
    t_min, A_per_cm_t, T_C_t (every 15 s).
    """
    kw = dict(return_fields=True)
    if history:
        kw["snapshot_every_s"] = 15
    C, info = _cs.simulate_brew(tea_g, water_ml, temp, time, **kw)
    out = dict(A_per_cm=K * C, mg_per_mL=C, T_end_C=info["T_mean"])
    if history:
        vol = info["grid"].vol
        sn = info["snapshots"]
        out["t_min"] = np.array([s["t_min"] for s in sn])
        out["A_per_cm_t"] = K * np.array([np.sum(s["c"] * vol) / vol.sum() for s in sn])
        out["T_C_t"] = np.array([np.sum(s["T"] * vol) / vol.sum() for s in sn])
    return out


if __name__ == "__main__":
    import time as _t
    t0 = _t.perf_counter()
    r = brew()
    print(f"3.125 g, 250 mL, 85 C, 4 min -> {r['A_per_cm']:.3f} A/cm "
          f"({r['mg_per_mL']:.3f} mg/mL), tea at {r['T_end_C']:.1f} C  [{_t.perf_counter()-t0:.1f} s]")
