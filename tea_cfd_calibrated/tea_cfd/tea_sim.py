"""
Tea strength simulator (v2, calibrated to measured black-tea kinetics)
======================================================================

Cheap, physically grounded model of how strong a cup of black tea is.
Only dependency: numpy. Vectorised: 100,000 inputs in ~5 ms (~0.1 s with cooling on).

Inputs you vary
---------------
ratio : tea-to-water ratio, grams of leaf per litre (g/L). 2 g in 200 mL = 10.
temp  : initial water temperature (deg C)
time  : steep time (minutes)
Suggested bounds are in BOUNDS (the calibration covers 60-100 C, 0.25-60 min).

Output
------
strength : total polyphenol concentration in the cup, mg gallic acid
           equivalents per mL (mg GAE/mL), as measured by the Folin-Ciocalteu
           assay. This is the standard lab measure of tea "strength"; it tracks
           colour and astringency (not caffeine).

Model: two-compartment extraction
---------------------------------
Leaf solids hold polyphenols in two pools (Spiro & co-workers; Price & Spiro):
  * a fast pool in broken/surface cells (fraction PHI_FAST), rate k_fast
  * a slow pool inside intact leaf tissue that must diffuse out, rate k_slow
Each pool obeys first-order release towards its share of equilibrium:
      dc_i/dt = k_i(T) * (phi_i * c_inf(T) - c_i),     c = c_fast + c_slow
Temperature acts twice (Arrhenius in both):
      k_i(T)    = k_i,ref * exp(-E_k/R (1/T - 1/T_ref))
      x_eq(T)   = X_REF  * exp(-E_x/R (1/T - 1/T_ref))   [mg GAE / g leaf]
Equilibrium in the cup with leaf retention (Spiro & Siddique 1981 mass balance):
      c_inf     = x_eq * r / (1 + ALPHA * r),     r = ratio in g/mL
Optional Newton cooling of the water: T(t) = T_amb + (T0 - T_amb) e^(-t/tau).
The ODEs are integrated with an exact-exponential step (exact when T is
constant, 32 steps otherwise). Extraction is one-way: a cooling cup does not
pull polyphenols back into the leaf.

Calibration and accuracy (see calibrate.py)
-------------------------------------------
Fitted to Muzolf-Panek, Kaczmarek & Gliszczynska-Swiglo (2021) J Food Meas
Charact 15:1422, black tea, 20 g/L loose leaf, stirred, held at 60/70/90/100 C,
0.25-60 min. Their published Arrhenius-Peleg fit of the measured TPC data was
used as the target (raw tables are not accessible); 80 C held out.
  * Error vs that fit: 0.27 mg/g RMSE at the held-out 80 C (0.9 %).
  * That fit itself is within 6.1 % (CV of RMSE) of their measurements at 80 C,
    so expect ~6 % error vs real lab data in the calibrated conditions.
  * 60 min at 100 C: model 57.2 mg/g vs 55.6 measured (+3 %).
Not calibrated (physics-based extrapolation, larger uncertainty):
  * tea-to-water ratio other than 20 g/L (via the mass-balance term, ALPHA)
  * cooling (default off = water held at temperature, as in the experiment)
  * tea bags (rate x0.74 from Yadav et al. 2017 bag vs loose k_obs)
  * temperatures below 60 C or above 100 C, times beyond 60 min.
"""

import numpy as np

R_GAS = 8.314               # J/(mol K)
T_REF_C = 90.0              # reference temperature for the Arrhenius terms

# Fitted parameters (calibrate.py), black tea, loose leaf, stirred
X_REF = 55.09               # extractable polyphenols at 90 C, mg GAE / g leaf
E_X = 12.93e3               # J/mol, temperature dependence of equilibrium yield
PHI_FAST = 0.541            # fraction of solute in the fast pool
K_FAST_REF = 0.723          # 1/min at 90 C
K_SLOW_REF = 0.1148         # 1/min at 90 C
E_K = 4.86e3                # J/mol, temperature dependence of release rates

ALPHA_ML_PER_G = 4.0        # wet-leaf retention volume (Yadav 2017 swelling)
BAG_RATE_FACTOR = 0.74      # tea bag vs loose leaf rate (Yadav 2017)
T_AMBIENT_C = 20.0
TAU_MUG_MIN = 20.0          # mug losing ~15 C in the first 5 min
N_STEPS = 32

BOUNDS = {"ratio": (4.0, 25.0), "temp": (60.0, 100.0), "time": (0.25, 10.0)}


def _arrhenius(T_c, E):
    return np.exp(-E / R_GAS * (1.0 / (T_c + 273.15) - 1.0 / (T_REF_C + 273.15)))


def _c_inf(T_c, r):
    return X_REF * _arrhenius(T_c, E_X) * r / (1.0 + ALPHA_ML_PER_G * r)


def simulate(ratio, temp, time, bag=False, cooling=False):
    """
    Tea strength in mg GAE/mL.

    ratio [g/L], temp [deg C], time [min]: scalars or arrays (broadcast).
    bag     : True for a tea bag (slower release), False for loose leaf.
    cooling : False = water held at temp (calibrated case);
              True  = mug cooling (tau 20 min); a number = tau in minutes.
    """
    ratio, temp, time = np.broadcast_arrays(
        np.asarray(ratio, float), np.asarray(temp, float), np.asarray(time, float))
    r = ratio / 1000.0
    f = BAG_RATE_FACTOR if bag else 1.0
    kf_ref, ks_ref = f * K_FAST_REF, f * K_SLOW_REF

    if cooling is False or cooling is None:
        ci = _c_inf(temp, r)
        a = _arrhenius(temp, E_K) * time
        return ci * (PHI_FAST * (1 - np.exp(-kf_ref * a))
                     + (1 - PHI_FAST) * (1 - np.exp(-ks_ref * a)))

    tau = TAU_MUG_MIN if cooling is True else float(cooling)
    dt = time / N_STEPS
    cf = np.zeros_like(time)
    cs = np.zeros_like(time)
    for n in range(N_STEPS):
        t_mid = (n + 0.5) * dt
        T = T_AMBIENT_C + (temp - T_AMBIENT_C) * np.exp(-t_mid / tau)
        ci = _c_inf(T, r)
        a = _arrhenius(T, E_K) * dt
        cf = np.maximum(cf, PHI_FAST * ci + (cf - PHI_FAST * ci) * np.exp(-kf_ref * a))
        cs = np.maximum(cs, (1 - PHI_FAST) * ci
                        + (cs - (1 - PHI_FAST) * ci) * np.exp(-ks_ref * a))
    return cf + cs


if __name__ == "__main__":
    print("Mug: 2 g in 200 mL (10 g/L), 100 C")
    for t in [0.5, 1, 2, 3, 5, 10]:
        print(f"  {t:4.1f} min: loose {float(simulate(10, 100, t)):.3f}   "
              f"bag+cooling {float(simulate(10, 100, t, bag=True, cooling=True)):.3f}"
              "  mg GAE/mL")
