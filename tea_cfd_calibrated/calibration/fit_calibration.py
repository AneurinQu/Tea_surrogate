"""Refit the colour scale from the brew log (absorbance per cm).
Uses CFD concentrations stored in cfd_runs.jsonl (heat-loss scan; f=0.75 rows).
Regenerate a row: python calibration/run_brew.py B01 0.75"""
import json, os
import numpy as np
from scipy.optimize import least_squares
from brew_data import ROWS

d = os.path.dirname(os.path.abspath(__file__))
H = {r["b"]: r for r in map(json.loads, open(os.path.join(d, "data", "cfd_runs.jsonl"))) if r["f"] == 0.75}
R = {r[0]: r for r in ROWS}            # brew, purpose, target, time, water, T_start, T_end, path_cm, A, A_err
cal = [b for b in R if R[b][1] != "held"]
held = [b for b in R if R[b][1] == "held"]


def get(bs):
    C = np.array([H[b]["cfd"] for b in bs])
    L = np.array([R[b][7] for b in bs])
    return C, np.array([R[b][8] for b in bs]) / L, L      # y = A per cm


def camera(p, C, L):
    k, amax = p
    return -np.log10(10 ** (-k * C * L) + 10 ** (-amax)) / L


C, y, L = get(cal)
k, amax = least_squares(lambda p: camera(p, C, L) - y, [1.5, 3.4], bounds=([0, 1], [20, 6])).x
print(f"K = {k:.3f} A/cm per mg/mL, A_MAX = {amax:.2f}")
for name, bs in (("calibration", cal), ("held out", held)):
    C, y, L = get(bs)
    p = camera([k, amax], C, L)
    print(f"{name:12s} RMS {np.sqrt(np.mean((p - y) ** 2)):.3f} A/cm")
    for b, pp, yy in zip(bs, p, y):
        print(f"   {b}  CFD {pp:.3f}  measured {yy:.3f}  ({(pp - yy) / yy * 100:+.0f}%)")
for b in R:
    print(f"{b} end temp: measured {R[b][6]:.1f} C, CFD {H[b]['Tcfd']:.1f} C")
