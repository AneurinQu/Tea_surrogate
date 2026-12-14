"""
Tea bag in a mug simulator (physical model, water cools freely)
===============================================================

A tea bag sits in a ceramic mug of just-poured water and is left alone.
The water is NOT held at temperature: it heats the mug, loses heat through the
mug wall, and cools by evaporation and convection from its open surface.
Strength is computed from the same calibrated leaf chemistry as tea_sim.py.

Only dependency: numpy. Vectorised fixed-step RK4: 100,000 runs in ~1 s,
step error below 0.01 %.

    from teabag_mug_sim import simulate_mug
    strength = simulate_mug(ratio=8, temp=100, time=4)       # g/L, C, min
    strength, info = simulate_mug(8, 100, [1, 2, 3], return_details=True)
    info["T_water"]                                          # water temp at end, C

Inputs (same meaning as tea_sim.py)
-----------------------------------
ratio : g of leaf per litre of water poured (one 2 g bag in 250 mL = 8 g/L)
temp  : water temperature as it is poured (C)
time  : how long the bag stays in (min)
Optional: volume_ml (250), mug_mass_g (300), room_temp (20), humidity (0.5),
          squeeze (False: bag lifted out; True: bag squeezed into the mug).

Output: polyphenol strength of the tea you drink, mg GAE/mL.

Physics
-------
States: water temperature T_w, mug temperature T_m, polyphenol released from
the leaf (fast and slow pools, R_f and R_s, mg) and polyphenol in the liquid
held inside the bag (M_b, mg). The rest is in the mug bulk.

1. Heat (lumped, two nodes):
     C_w dT_w/dt = -UA_wm (T_w - T_m) - Q_top(T_w)
     C_m dT_m/dt =  UA_wm (T_w - T_m) - UA_ma (T_m - T_room)
   Q_top = convection + radiation + evaporation from the open surface.
   Evaporation uses the Lewis analogy: mass-transfer coefficient
   h_m = h_c / (rho_air c_p,air), vapour density from the Antoine equation.
   The cold mug soaks up heat in the first ~2 min (the familiar drop of
   10-15 C on pouring); after that evaporation is the largest single loss.

2. Leaf release into the liquid inside the bag (calibrated two-pool kinetics
   from tea_sim.py, Arrhenius in the water temperature):
     dR_i/dt = k_i(T_w) [ phi_i X(T_w) - R_i - phi_i K W c_bag ],  clipped >= 0
   X = x_eq(T) W is the extractable polyphenol, K W c_bag is what the leaf
   solids keep in equilibrium with the liquid around them. Clipping makes
   extraction one-way: a cooling mug does not push tea back into the leaf.

3. Transfer out of the bag (the bag paper plus the stagnant liquid around
   the leaves acts as a barrier):
     flux = G(T_w) (c_bag - c_bulk),   G(T) proportional to D(T) ~ T / mu(T)
   (Stokes-Einstein diffusion, water viscosity from the Vogel equation).
   The bulk of the mug is taken as well mixed by natural convection.

What is calibrated vs assumed
-----------------------------
Calibrated (data):
  * leaf kinetics and equilibrium: Muzolf-Panek et al. 2021 via tea_sim.py
  * bag conductance G at 90 C: set so the bag extracts 0.74x as fast as
    loose leaf (Yadav et al. 2017 tea bag vs loose k_obs). One number.
Physical constants / standard correlations:
  * heat capacities, latent heat, Antoine vapour pressure, Vogel viscosity,
    Stokes-Einstein scaling, Lewis analogy
Assumed (typical values, not measured for your mug):
  * mug 300 g ceramic, 8 cm inner diameter; inside film + wall U = 200 W/m2K;
    outside h = 12 W/m2K (convection + radiation); open-surface h_c = 6 W/m2K
  * water held inside a swollen bag: 3 mL per g leaf; leaf-solid partition
    K = 1 mL/g (together = the 4 mL/g retention used in tea_sim.py)
  * the mug starts at room temperature, no lid, no stirring or dunking
Not checked against measured mug-of-tea data. From a 100 C pour the water
is ~83 C after 2 min, ~69 C after 10 min and ~60 C after ~17 min, in line
with everyday experience, but treat the cooling curve as an estimate.
"""

import numpy as np
import tea_sim as _ts

# ---- physical constants ----
C_WATER = 4184.0         # J/(kg K)
RHO_WATER = 1000.0       # kg/m3 (close enough over 20-100 C for a mug)
C_CERAMIC = 850.0        # J/(kg K)
LATENT_HEAT = 2.26e6     # J/kg
RHO_AIR, CP_AIR = 1.1, 1005.0
M_WATER, R_GAS = 0.018015, 8.314

# ---- mug geometry and heat transfer (assumed typical values) ----
MUG_INNER_DIAM = 0.08    # m
MUG_WALL = 0.005         # m
U_INNER = 200.0          # W/(m2 K): water-side natural convection + half the wall
H_OUTER = 12.0           # W/(m2 K): outer wall convection + radiation
H_TOP = 6.0              # W/(m2 K): convection at the open surface
H_TOP_RAD = 6.0          # W/(m2 K): radiation from the open surface

# ---- tea bag (assumed / calibrated) ----
BAG_WATER_ML_PER_G = 3.0   # liquid held inside a swollen bag, per g leaf
K_SOLID_ML_PER_G = 1.0     # leaf-solid partition; total retention = 4 mL/g

N_STEPS = 30             # RK4 steps (more for long brews, max step 0.4 min)
BOUNDS = {"ratio": (4.0, 25.0), "temp": (60.0, 100.0), "time": (0.25, 10.0)}


def _p_sat(T_c):
    """Saturation vapour pressure of water, Pa (Antoine, 1-100 C)."""
    return 133.322 * 10 ** (8.07131 - 1730.63 / (233.426 + T_c))


def _vapour_density(T_c, rel_humidity=1.0):
    return rel_humidity * _p_sat(T_c) * M_WATER / (R_GAS * (T_c + 273.15))


def _viscosity(T_c):
    """Water viscosity, Pa s (Vogel equation)."""
    return 2.414e-5 * 10 ** (247.8 / (T_c + 273.15 - 140.0))


def _diffusion_factor(T_c):
    """Stokes-Einstein D(T) relative to 90 C."""
    return ((T_c + 273.15) / _viscosity(T_c)) / ((90 + 273.15) / _viscosity(90.0))


def _rates(y, p):
    """Time derivatives (per minute) of the state y = [T_w, T_m, R_f, R_s, M_b]."""
    T_w, T_m, R_f, R_s, M_b = y
    W, V_bulk, V_bag, C_w, C_m, UA_wm, UA_ma, A_top, T_room, rh, G_ref = p

    # heat, W
    evap = (H_TOP / (RHO_AIR * CP_AIR)) * (_vapour_density(T_w) - _vapour_density(T_room, rh))
    Q_top = A_top * ((H_TOP + H_TOP_RAD) * (T_w - T_room) + np.maximum(evap, 0) * LATENT_HEAT)
    Q_wm = UA_wm * (T_w - T_m)
    Q_ma = UA_ma * (T_m - T_room)
    dT_w = 60.0 * (-Q_wm - Q_top) / C_w
    dT_m = 60.0 * (Q_wm - Q_ma) / C_m

    # leaf release into bag liquid, mg/min
    c_bag = M_b / V_bag
    X = _ts.X_REF * _ts._arrhenius(T_w, _ts.E_X) * W
    a = _ts._arrhenius(T_w, _ts.E_K)
    phi = _ts.PHI_FAST
    dR_f = np.maximum(_ts.K_FAST_REF * a * (phi * X - R_f - phi * K_SOLID_ML_PER_G * W * c_bag), 0)
    dR_s = np.maximum(_ts.K_SLOW_REF * a * ((1 - phi) * X - R_s
                                           - (1 - phi) * K_SOLID_ML_PER_G * W * c_bag), 0)

    # transfer through the bag into the mug, mg/min
    c_bulk = (R_f + R_s - M_b) / V_bulk
    flux = G_ref * W * _diffusion_factor(T_w) * (c_bag - c_bulk)
    return np.stack([dT_w, dT_m, dR_f, dR_s, dR_f + dR_s - flux])


def _setup(ratio, temp, volume_ml, mug_mass_g, room_temp, humidity, G_ref):
    W = ratio * volume_ml / 1000.0                       # g leaf
    V_bag = BAG_WATER_ML_PER_G * W                        # mL inside the bag
    V_bulk = volume_ml - V_bag                            # mL in the mug proper
    C_w = RHO_WATER * volume_ml * 1e-6 * C_WATER          # J/K
    C_m = mug_mass_g * 1e-3 * C_CERAMIC
    r = MUG_INNER_DIAM / 2
    h = volume_ml * 1e-6 / (np.pi * r**2)
    A_in = 2 * np.pi * r * h + np.pi * r**2
    A_out = 2 * np.pi * (r + MUG_WALL) * (h + 0.015) + np.pi * (r + MUG_WALL) ** 2
    A_top = np.pi * r**2 * np.ones_like(W)
    return [W, V_bulk, V_bag, C_w, C_m, U_INNER * A_in, H_OUTER * A_out, A_top,
            room_temp, humidity, G_ref]


def simulate_mug(ratio, temp, time, volume_ml=250.0, mug_mass_g=300.0,
                 room_temp=20.0, humidity=0.5, squeeze=False,
                 return_details=False, _G_ref=None):
    """Strength (mg GAE/mL) of tea from a bag left in a freely cooling mug."""
    ratio, temp, time = np.broadcast_arrays(
        np.asarray(ratio, float), np.asarray(temp, float), np.asarray(time, float))
    G_ref = BAG_G_REF if _G_ref is None else _G_ref
    p = _setup(ratio, temp, *np.broadcast_arrays(
        np.asarray(volume_ml, float) + 0 * ratio, np.asarray(mug_mass_g, float) + 0 * ratio,
        np.asarray(room_temp, float) + 0 * ratio, np.asarray(humidity, float) + 0 * ratio),
        G_ref)
    room = p[8]
    zero = np.zeros_like(ratio)
    y = np.stack([temp.copy(), room.copy(), zero, zero.copy(), zero.copy()])
    n_steps = max(N_STEPS, int(np.ceil(np.max(time, initial=0) / 0.4)))
    dt = time / n_steps
    for _ in range(n_steps):                              # classic RK4
        k1 = _rates(y, p)
        k2 = _rates(y + 0.5 * dt * k1, p)
        k3 = _rates(y + 0.5 * dt * k2, p)
        k4 = _rates(y + dt * k3, p)
        y = y + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)

    T_w, T_m, R_f, R_s, M_b = y
    W, V_bulk, V_bag = p[0], p[1], p[2]
    c_bulk = (R_f + R_s - M_b) / V_bulk
    strength = (R_f + R_s) / (V_bulk + V_bag) if squeeze else c_bulk
    if return_details:
        return strength, dict(T_water=T_w, T_mug=T_m, c_in_bag=M_b / V_bag,
                              released_mg=R_f + R_s)
    return strength


def _calibrate_bag(target_factor=_ts.BAG_RATE_FACTOR):
    """Choose G so that, at constant 90 C, the bag reaches half of its final
    strength 1/target_factor times later than loose leaf (Yadav et al. 2017).
    Loose-leaf reference: the calibrated tea_sim.py model."""
    t = np.linspace(0.02, 30, 1500)

    def t_half(c):
        return np.interp(0.5 * c[-1], c, t)
    target = t_half(_ts.simulate(8.0, 90.0, t)) / target_factor
    lo, hi = 0.05, 50.0
    for _ in range(40):
        mid = np.sqrt(lo * hi)
        if t_half(_isothermal(8.0, 90.0, t, mid)) > target:
            lo = mid          # too slow: need a larger conductance
        else:
            hi = mid
    return np.sqrt(lo * hi)


def _isothermal(ratio, T, t, G):
    """Same leaf/bag model with the water held at T (used only for calibration)."""
    global H_TOP, H_TOP_RAD, H_OUTER, U_INNER
    saved = (H_TOP, H_TOP_RAD, H_OUTER, U_INNER)
    H_TOP = H_TOP_RAD = H_OUTER = U_INNER = 0.0
    try:
        return simulate_mug(ratio, T, t, room_temp=T, humidity=1.0, _G_ref=G)
    finally:
        H_TOP, H_TOP_RAD, H_OUTER, U_INNER = saved


# Value from _calibrate_bag(); stored so importing stays instant.
# Re-run with: python -c "import teabag_mug_sim as m; print(m._calibrate_bag())"
BAG_G_REF = 5.8831


if __name__ == "__main__":
    print(f"Calibrated bag conductance G(90 C) = {BAG_G_REF} mL/min per g leaf")
    print("One 2 g bag in 250 mL, poured at 100 C, left in a 300 g mug:")
    for t in [1, 2, 3, 4, 5, 7, 10]:
        s, d = simulate_mug(8, 100, t, return_details=True)
        print(f"  {t:4.1f} min: {float(s):.3f} mg GAE/mL   water {float(d['T_water']):5.1f} C")
