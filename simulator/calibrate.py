"""
Calibration of tea_sim.py against Muzolf-Panek et al. (2021), black tea.

Target: the paper's Arrhenius-Peleg model of measured total polyphenols
(TPC, mg GAE/g leaf), 2 g leaf in 100 mL, stirred, loose leaf:
    TPC(t) = t / (K1 + K2 t),  t in seconds
    K1 = 1 / (153.659 exp(-17916 / RT)),  K2 = 1 / (3813.568 exp(-12891 / RT))
Training temperatures 60, 70, 90, 100 C; 80 C held out (as in the paper).
Times: 0.25, 0.5, 1, 3, 5, 8, 10, 12, 15, 30, 60 min (the paper's sampling).
Compares single first-order, sphere diffusion and two-compartment models.
Needs numpy + scipy.
"""
import numpy as np
from scipy.optimize import least_squares

R = 8.314
T_REF = 363.15
TIMES = np.array([0.25, 0.5, 1, 3, 5, 8, 10, 12, 15, 30, 60.])


def peleg(Tc, tmin):
    T = Tc + 273.15
    K1 = 1 / (153.659 * np.exp(-17916 / (R * T)))
    K2 = 1 / (3813.568 * np.exp(-12891 / (R * T)))
    return tmin * 60 / (K1 + K2 * tmin * 60)


def grid(Ts):
    TT, tt = np.meshgrid(Ts, TIMES, indexing="ij")
    return TT.ravel(), tt.ravel()


def arr(T, E_kJ):
    return np.exp(-E_kJ * 1e3 / R * (1 / (T + 273.15) - 1 / T_REF))


def sphere(tau, N=40):
    n = np.arange(1, N + 1)
    return 1 - 6 / np.pi**2 * np.sum(np.exp(-n**2 * np.pi**2 * np.asarray(tau)[..., None]) / n**2, -1)


MODELS = {
    "single first-order": (lambda p, T, t: p[0] * arr(T, p[1]) * (1 - np.exp(-p[2] * arr(T, p[3]) * t)),
                           [60, 15, 0.3, 18]),
    "sphere diffusion": (lambda p, T, t: p[0] * arr(T, p[1]) * sphere(p[2] * arr(T, p[3]) * t),
                         [60, 15, 0.02, 18]),
    "two-compartment": (lambda p, T, t: p[0] * arr(T, p[1]) * (
        p[4] * (1 - np.exp(-p[5] * arr(T, p[3]) * t)) + (1 - p[4]) * (1 - np.exp(-p[2] * arr(T, p[3]) * t))),
                        [60, 15, 0.1, 18, 0.4, 2.0]),
}

if __name__ == "__main__":
    Ttr, ttr = grid([60, 70, 90, 100]); ytr = peleg(Ttr, ttr)
    Tv, tv = grid([80]); yv = peleg(Tv, tv)
    for name, (f, p0) in MODELS.items():
        fit = least_squares(lambda p: f(p, Ttr, ttr) - ytr, p0, bounds=(0, np.inf))
        ev = f(fit.x, Tv, tv) - yv
        print(f"{name:20s} train RMSE {np.sqrt(np.mean(fit.fun**2)):.2f}  "
              f"held-out 80C RMSE {np.sqrt(np.mean(ev**2)):.2f} mg/g "
              f"({100 * np.sqrt(np.mean(ev**2)) / yv.mean():.1f}%)  params {np.round(fit.x, 4)}")
    # check the shipped simulator: yield (mg/g) = strength (mg/mL) / r (g/mL)
    from tea_sim import simulate
    sim = simulate(20, Tv, tv) / 0.02
    print(f"tea_sim.py vs target at 80C: RMSE {np.sqrt(np.mean((sim - yv)**2)):.2f} mg/g")
    print(f"tea_sim.py at 100C, 60 min: {float(simulate(20, 100, 60)) / 0.02:.1f} mg/g (measured 55.6)")
