"""Quick start: run the calibrated mug CFD for one brew.
Run from the repo root:  python calibration/try_cfd.py
"""
import sys, os
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "simulator"))
import convection_sim as cs, teabag_mug_sim as m

# calibration from your 14 Dec brew log
for k in ("U_INNER", "H_TOP", "H_TOP_RAD", "H_OUTER"):
    setattr(m, k, getattr(m, k) * 0.75)       # heat loss x0.75
K = 1.543                                     # A per cm per (mg/mL)

# --- change these four ---
tea_g, water_ml, temp_C, time_min = 3.125, 250, 85, 4

C, info = cs.simulate_brew(tea_g, water_ml, temp_C, time_min, return_fields=True)
print(f"strength  {K * C:.3f} A/cm   ({C:.3f} mg/mL)")
print(f"tea temp at end  {info['T_mean']:.1f} C")
