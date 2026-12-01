"""
Tea diffusion simulator: Fick's law inside the leaf particles
==============================================================

Tea leaf particles are modelled as spheres with a spread of sizes. Inside
each particle the dissolved polyphenols obey Fick's second law of diffusion;
at the particle surface they must also cross a thin stagnant water film
(a surface mass-transfer resistance). The water in the cup is well mixed.

Same interface as tea_sim.py:

    from diffusion_sim import simulate
    simulate(ratio=10, temp=95, time=3)                    # finite-difference PDE (default)
    simulate(10, 95, 3, method="series")                   # fast analytic approximation
    simulate(10, 100, 4, cooling=True)                     # water cooling in a mug

Inputs: ratio (g leaf per L water), temp (C at the start), time (min).
Output: polyphenol strength in the cup, mg GAE/mL.

Equations
---------
Inside a particle of radius R (r = radial position), with u = leaf solute
concentration relative to its starting value:

    du/dt = D(T) (1/r^2) d/dr ( r^2 du/dr )                     Fick's 2nd law
    -D du/dr |_(r=R) = h (u_surface - u_ext)                    surface film
    u_ext = alpha * c_bulk / x_eq                               leaf-water equilibrium

Biot number Bi = h R / D measures film vs internal resistance. Particle radii
follow a log-normal distribution (width SIGMA); h and D are the same for all
particles, so smaller particles have a smaller Bi and a much faster diffusion
time R^2/D. Temperature: D(T) and h(T) follow one Arrhenius law (E_D), so Bi is
temperature independent, and the extractable amount x_eq(T) follows another
(E_X), set by the temperature at the start of the brew.

Two solution methods
--------------------
method="fd" (default, the reference): finite-volume (finite-difference)
  solution of the PDE on a 24-cell radial grid in each of 9 size classes,
  backward Euler in time on 200 steps (finer early), fully coupled to a
  finite cup by mass conservation. Grid-converged (doubling both grids changes
  results by ~0.1 %). ~0.1 s for one call, ~3.5 ms per run when vectorised.
method="series": the analytic series solution for a sphere with a surface
  resistance in an infinitely large bath (Crank, The Mathematics of Diffusion,
  ch. 6):  F = 1 - sum_n 6 Bi^2 exp(-b_n^2 tau) / (b_n^2 (b_n^2 + Bi(Bi-1))),
  b_n cot b_n = 1 - Bi,  tau = integral D(T) dt / R^2, averaged over sizes and
  scaled by the cup equilibrium c_inf = x_eq r / (1 + alpha r). Ignoring the
  cup filling up makes it 2.5 % lower than "fd" on average (up to 8 %, worst at
  high ratio and early times). 100,000 runs in ~1 s. A natural low-fidelity
  partner to "fd".

Calibration and accuracy
------------------------
Six parameters fitted with method="fd" to the same target as tea_sim.py: the
Arrhenius-Peleg fit of Muzolf-Panek et al. (2021) black tea total polyphenols,
20 g/L, loose leaf, stirred, 60/70/90/100 C, 0.25-60 min; 80 C held out.
  * held-out 80 C error: 0.23 mg/g max, 0.48 % RMSE (two-pool tea_sim: 0.9 %;
    method="series" with the same parameters: 2.3 %)
  * model comparison on the same test: plain sphere diffusion 5.9 %, adding
    the surface film 3.1 %, film + size spread (this model) 0.5 %
  * 60 min at 100 C: 57.5 mg/g vs 55.6 measured (+3 %)
  * the target is itself ~6 % from the measured data, so expect ~6 % vs real
    lab tea. Ratios other than 20 g/L and cooling are physics, not data.
Physical reading of the fit: Bi ~ 0.34 at the median size, so the surface
film, not internal diffusion, limits release from typical particles, and the
spread of sizes (SIGMA ~ 0.8, radii ranging over ~5x either side of the
median) produces the fast-then-slow extraction. Only D/R^2 is identifiable:
with Farakte et al.'s D ~ 6e-10 m2/s at 90 C the median effective radius would
be ~0.12 mm, plausible for broken black-tea leaf fragments. The fitted
temperature dependence of D (4.9 kJ/mol) is weaker than Farakte's (~33 kJ/mol);
forcing their value raises the held-out error to ~2.7 %.
"""

import numpy as np

R_GAS = 8.314
T_REF_C = 90.0

# ---- fitted parameters (Muzolf-Panek 2021 target, see docstring) ----
X_REF = 56.28637                       # extractable at 90 C, mg GAE/g leaf
E_X = 12.9120e3                        # J/mol, extractable amount vs temperature
DR2_REF = 2.47366                      # D / R_median^2 at 90 C, 1/min
E_D = 4.9211e3                         # J/mol, diffusion and film vs temperature
BIOT_MEDIAN = 0.341374                 # h R / D for the median particle
SIGMA = 0.795936                       # log-normal width of particle radius

ALPHA_ML_PER_G = 4.0                   # leaf retention (as tea_sim.py)
T_AMBIENT_C = 20.0
TAU_MUG_MIN = 20.0

BOUNDS = {"ratio": (4.0, 25.0), "temp": (60.0, 100.0), "time": (0.25, 10.0)}

# size classes: 9-point Gauss-Hermite over log-radius, weighted by volume
_gx, _gw = np.polynomial.hermite_e.hermegauss(9)
SIZE_R = np.exp(SIGMA * _gx)                       # radius / median radius
SIZE_W = _gw * SIZE_R**3
SIZE_W = SIZE_W / SIZE_W.sum()
SIZE_BI = BIOT_MEDIAN * SIZE_R                     # h fixed, so Bi scales with R


def _roots(bi, n=60):
    """First n positive roots of b cot b = 1 - Bi (bisection, vectorised)."""
    k = np.arange(n)
    lo, hi = k * np.pi + 1e-12, (k + 1) * np.pi - 1e-12
    f = lambda b: b * np.cos(b) - (1 - bi) * np.sin(b)
    flo = f(lo)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        left = np.sign(fm) == np.sign(flo)
        lo, flo = np.where(left, mid, lo), np.where(left, fm, flo)
        hi = np.where(left, hi, mid)
    return 0.5 * (lo + hi)


_B = np.array([_roots(b) for b in SIZE_BI])                       # (classes, n)
_C = 6 * SIZE_BI[:, None] ** 2 / (_B**2 * (_B**2 + SIZE_BI[:, None] * (SIZE_BI[:, None] - 1)))


def _arr(T_c, E):
    return np.exp(-E / R_GAS * (1.0 / (T_c + 273.15) - 1.0 / (T_REF_C + 273.15)))


def _temperature(t, T0, tau):
    if np.isinf(tau):
        return T0 + 0 * t
    return T_AMBIENT_C + (T0 - T_AMBIENT_C) * np.exp(-t / tau)


def _tau_median(temp, time, tau_cool, n=24):
    """integral_0^t D(T)/R_med^2 dt (Gauss-Legendre in time)."""
    x, w = np.polynomial.legendre.leggauss(n)
    s = 0.5 * time[..., None] * (x + 1)
    T = _temperature(s, temp[..., None], tau_cool)
    return DR2_REF * np.sum(0.5 * time[..., None] * w * _arr(T, E_D), axis=-1)


def fraction_released(tau_med):
    """Volume-weighted fraction released from the particle-size mixture."""
    tau = np.asarray(tau_med)[..., None, None] / SIZE_R[:, None] ** 2
    F = 1 - np.sum(_C * np.exp(-_B**2 * tau), axis=-1)               # (..., classes)
    return np.sum(SIZE_W * np.clip(F, 0, 1), axis=-1)


def _series(ratio, temp, time, tau_cool):
    r = ratio / 1000.0
    c_inf = X_REF * _arr(temp, E_X) * r / (1 + ALPHA_ML_PER_G * r)
    return c_inf * fraction_released(_tau_median(temp, time, tau_cool))


def _thomas(a, b, c, d):
    """Batched tridiagonal solve along the last axis (a: sub, b: diag, c: super)."""
    n = b.shape[-1]
    cp = np.empty_like(b); dp = np.empty_like(b)
    cp[..., 0] = c[..., 0] / b[..., 0]
    dp[..., 0] = d[..., 0] / b[..., 0]
    for i in range(1, n):
        m = b[..., i] - a[..., i] * cp[..., i - 1]
        cp[..., i] = c[..., i] / m
        dp[..., i] = (d[..., i] - a[..., i] * dp[..., i - 1]) / m
    x = np.empty_like(d)
    x[..., -1] = dp[..., -1]
    for i in range(n - 2, -1, -1):
        x[..., i] = dp[..., i] - cp[..., i] * x[..., i + 1]
    return x


def _fd(ratio, temp, time, tau_cool, n_r=24, n_t=200):
    """Finite-volume radial grid per size class, backward Euler, finite cup."""
    shape = ratio.shape
    ratio, temp, time = ratio.ravel(), temp.ravel(), time.ravel()
    m, k = ratio.size, SIZE_R.size
    r = ratio / 1000.0

    faces = np.linspace(0, 1, n_r + 1)                 # radius / particle radius
    centres = 0.5 * (faces[1:] + faces[:-1])
    vol = (faces[1:] ** 3 - faces[:-1] ** 3)           # / 3 dropped, consistent
    dr = faces[1] - faces[0]
    area_in = faces[:-1] ** 2                          # inner face of each cell
    area_out = faces[1:] ** 2
    G_in = area_in / dr                                # conductance between cells
    G_surf = 1.0 / (0.5 * dr + 1.0 / SIZE_BI)          # half cell + film, per class

    u = np.ones((m, k, n_r))
    t_grid = time[:, None] * (np.arange(n_t + 1) / n_t) ** 2   # fine steps early
    for j in range(n_t):
        t0, t1 = t_grid[:, j], t_grid[:, j + 1]
        T = _temperature(0.5 * (t0 + t1), temp, tau_cool)
        # dimensionless step for each class: D dt / R^2
        dtau = (DR2_REF * _arr(T, E_D) * (t1 - t0))[:, None] / SIZE_R[None, :] ** 2   # (m, k)

        # bulk concentration from mass conservation (lagged one step)
        mean_u = np.sum(u * vol, axis=-1) / vol.sum()                 # (m, k)
        left_in_leaf = np.sum(SIZE_W * mean_u, axis=-1)               # (m,)
        u_ext = ALPHA_ML_PER_G * r * (1 - left_in_leaf)               # alpha c_b / x_eq

        # vol_i du_i/dtau = 3 [G_in_(i+1) (u_(i+1)-u_i) - G_in_i (u_i - u_(i-1))]
        # (factor 3 from the 1/3 dropped in vol); surface cell loses 3 G_surf (u - u_ext)
        g = 3 * dtau[..., None]                                        # (m, k, 1)
        lower = np.zeros((m, k, n_r)); upper = np.zeros((m, k, n_r))
        lower[..., 1:] = -g * G_in[1:]
        upper[..., :-1] = -g * G_in[1:]
        diag = vol + g * np.concatenate([G_in[1:], [0.0]])
        diag = diag + g * np.concatenate([[0.0], G_in[1:]])
        diag[..., -1] += g[..., 0] * G_surf[None, :]
        rhs = u * vol
        rhs[..., -1] += g[..., 0] * G_surf[None, :] * u_ext[:, None]
        u = _thomas(lower, diag, upper, rhs)

    mean_u = np.sum(u * vol, axis=-1) / vol.sum()
    released = 1 - np.sum(SIZE_W * mean_u, axis=-1)
    c = X_REF * _arr(temp, E_X) * r * released     # mg released per mL of water
    return c.reshape(shape)


def simulate(ratio, temp, time, cooling=False, method="fd"):
    """
    Strength (mg GAE/mL) of loose black tea after `time` minutes.

    cooling : False = water held at `temp` (the calibrated case);
              True = mug cooling (tau 20 min); a number = cooling tau in min.
    method  : "fd" (finite-difference PDE solve, default) or "series"
              (fast analytic large-cup approximation).
    """
    ratio, temp, time = np.broadcast_arrays(
        np.asarray(ratio, float), np.asarray(temp, float), np.asarray(time, float))
    tau_cool = np.inf if cooling is False or cooling is None else (
        TAU_MUG_MIN if cooling is True else float(cooling))
    if method == "series":
        return _series(ratio, temp, time, tau_cool)
    if method == "fd":
        return _fd(ratio.copy(), temp.copy(), time.copy(), tau_cool)
    raise ValueError("method must be 'fd' or 'series'")


if __name__ == "__main__":
    print("10 g/L, 95 C, water held hot:")
    for t in [0.5, 1, 2, 3, 5, 10]:
        f = float(simulate(10, 95, t)); e = float(simulate(10, 95, t, method="series"))
        print(f"  {t:4.1f} min   finite-difference {f:.4f}   series {e:.4f}   mg GAE/mL")
