"""
lian_astill_cfd.py  --  remake of the Lian & Astill (2002) tea-bag CFD
=======================================================================

Lian, G. and Astill, J. (2002) "Computer simulation of the hydrodynamics of
teabag infusion", Trans IChemE Part C, 80, 155-162 (Unilever).

The original was run in the commercial finite-element package FIDAP and no code
was published, so this is a rebuild from the equations and numbers in the
paper, written in the same style as convection_sim.py (finite volume /
finite difference, stream function + vorticity, numpy + scipy only).

What the paper's model is (and so what this file solves)
--------------------------------------------------------
* 2D axisymmetric: a round 50 mm teabag held flat just under the surface of
  200 mL water in a 56 mm glass beaker (water depth about 81 mm).
* Isothermal (no heat loss, no thermal buoyancy).
* Buoyancy only from dissolved tea solids: rho = rho0 (1 + 0.375 c), c the mass
  fraction of solids (tea solids density 1600 kg/m3). Beer's law A = 6.715 c[%]
  so the density rise is 5.58e-4 per absorbance unit. Dense tea sinks.
* Navier-Stokes outside the bag, Darcy-Brinkman inside the bag (packed bed of
  leaf), viscosity 0.32e-3 Pa s, effective viscosity 0.64e-3 in the bed.
* Tea solute diffusivity 2e-9 m2/s in water, 1e-9 in the bed (molecular, no
  turbulence model).
* Leaf release: first order, S = A_i k (c_leaf - c_pore) with the rate taken
  from loose-leaf tests: k_e = 0.028 1/s, equilibrium absorbance c_e = 3.52.
  Here that becomes dm/dt = -k_e (m - V_leaf c) per bag cell.
* Everything is reported in absorbance units at 445 nm, as in the paper.

Things the paper does not give (assumed here, see BAG_THICKNESS, POROSITY)
--------------------------------------------------------------------------
* Bag thickness: about 7 mm, read off their Figure 5.
* Bed porosity phi: never stated. Permeability is k = ka phi^3/(1-phi)^2 with
  ka = 3.66e-6 "m2/s" as printed, which is dimensionally odd. So permeability
  is an input (`permeability`, m2), fitted to their static curve: 2.2e-11 m2.
* Bag paper resistance: not modelled by them, not modelled here.
* Dunking (their moving-mesh case) is not rebuilt here, only the static case.

Numerics
--------
Primitive variables on a staggered (MAC) axisymmetric grid: radial velocity on
radial faces, axial velocity on axial faces, pressure at cell centres. Each
step: explicit upwind advection + viscous terms + buoyancy, implicit Darcy drag
in the bag (u* /= 1 + nu dt/k), then a pressure projection with the matching
variable coefficient, so the bag drag is exact for any permeability and the
flow is divergence free to round-off. The pressure matrix is constant, so it
is LU-factorised once. Solute uses conservative finite volumes with a van Leer
limited (TVD) advection scheme so the low molecular diffusivity is not swamped
by numerical smearing. Time step is adaptive (diffusion and CFL limits).

Use
---
    from lian_astill_cfd import simulate_static
    t_s, A, info = simulate_static(time_s=240)
"""

import time as _time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

G = 9.81
RHO = 965.0                     # kg/m3, water at 90 C
MU = 0.32e-3                    # Pa s (paper)
MU_BED = 0.64e-3                # Pa s, effective viscosity in the bed (paper)
D_BULK, D_BED = 2.0e-9, 1.0e-9  # m2/s (paper)
BETA_A = 0.375 / 671.5          # density rise per absorbance unit (paper eq 11-14)
KE = 0.028                      # 1/s, loose-leaf first-order rate (paper)
CE = 3.52                       # equilibrium absorbance, loose leaf (paper)

BEAKER_RADIUS = 0.028           # m (56 mm beaker, paper)
WATER_ML = 200.0                # paper
LEAF_G = 2.67                   # paper
BAG_RADIUS = 0.025              # m (50 mm round bag, paper)
BAG_TOP_GAP = 0.002             # m, "just below the water level"
BAG_THICKNESS = 0.007           # m, ASSUMED from their Fig 5
PERMEABILITY = 2.2e-11          # m2, FITTED to their static curve (paper gives no usable value)


class _Grid:
    def __init__(self, nr, nz):
        self.NR, self.NZ = nr, nz
        self.R = BEAKER_RADIUS
        self.H = WATER_ML * 1e-6 / (np.pi * self.R**2)
        self.dr, self.dz = self.R / nr, self.H / nz
        self.rc = (np.arange(nr) + 0.5) * self.dr
        self.zc = (np.arange(nz) + 0.5) * self.dz
        self.rn = np.arange(nr + 1) * self.dr
        self.zn = np.arange(nz + 1) * self.dz
        self.vol = (np.pi * (self.rn[1:] ** 2 - self.rn[:-1] ** 2) * self.dz)[:, None] * np.ones(nz)
        self.A_r = 2 * np.pi * self.rn[:, None] * self.dz * np.ones(nz)          # (NR+1, NZ)
        self.A_z = (np.pi * (self.rn[1:] ** 2 - self.rn[:-1] ** 2))[:, None] * np.ones(nz + 1)
        top = self.H - BAG_TOP_GAP
        bot = top - BAG_THICKNESS
        rr, zz = np.meshgrid(self.rc, self.zc, indexing="ij")
        self.bag = (rr < BAG_RADIUS) & (zz < top) & (zz > bot)
        # faces that touch a bag cell
        self.bag_r = np.zeros((nr + 1, nz), bool)
        self.bag_r[1:, :] |= self.bag; self.bag_r[:-1, :] |= self.bag
        self.bag_z = np.zeros((nr, nz + 1), bool)
        self.bag_z[:, 1:] |= self.bag; self.bag_z[:, :-1] |= self.bag
        self.D_r = np.where(self.bag_r, D_BED, D_BULK)
        self.D_z = np.where(self.bag_z, D_BED, D_BULK)

    def pressure_matrix(self, beta_r, beta_z):
        """div(beta grad p) on cells, Neumann walls, one cell pinned."""
        nr, nz = self.NR, self.NZ
        idx = np.arange(nr * nz).reshape(nr, nz)
        rows, cols, vals = [], [], []
        # radial faces 1..nr-1
        cr = (self.rn[1:-1, None] * beta_r[1:-1, :]) / self.dr**2         # (nr-1, nz)
        a, b = idx[:-1, :].ravel(), idx[1:, :].ravel()
        wl = (cr / self.rc[:-1, None]).ravel()                             # for cell i (left)
        wr = (cr / self.rc[1:, None]).ravel()                              # for cell i+1
        rows += [a, a, b, b]; cols += [a, b, b, a]; vals += [-wl, wl, -wr, wr]
        cz = beta_z[:, 1:-1] / self.dz**2
        a, b = idx[:, :-1].ravel(), idx[:, 1:].ravel()
        w = cz.ravel()
        rows += [a, a, b, b]; cols += [a, b, b, a]; vals += [-w, w, -w, w]
        A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                          shape=(nr * nz, nr * nz)).tolil()
        A[0, :] = 0; A[0, 0] = 1.0
        return spla.splu(A.tocsc())


def _vanleer(r):
    return (r + np.abs(r)) / (1 + np.abs(r))


def _tvd_face(phi, q, axis):
    """Face values of phi on interior faces along `axis`, van Leer limited upwind."""
    p = np.moveaxis(phi, axis, 0)
    qq = np.moveaxis(q, axis, 0)
    n = p.shape[0]
    pm = np.concatenate([p[:1], p, p[-1:]])           # zero-gradient ghost cells
    L2, L1, R1, R2 = pm[0:n - 1], pm[1:n], pm[2:n + 1], pm[3:n + 2]
    eps = 1e-30
    dlt = R1 - L1
    safe = np.where(np.abs(dlt) > eps, dlt, eps)
    face = np.where(qq > 0, L1 + 0.5 * _vanleer((L1 - L2) / safe) * dlt,
                    R1 - 0.5 * _vanleer((R2 - R1) / safe) * dlt)
    return np.moveaxis(face, 0, axis)


def _transport(c, Qr, Qz, g):
    """d(c vol)/dt from TVD advection + diffusion, no-flux walls."""
    F = np.zeros_like(c)
    q = Qr[1:-1, :]
    flux = q * _tvd_face(c, q, 0) - g.D_r[1:-1, :] * g.A_r[1:-1, :] * (c[1:, :] - c[:-1, :]) / g.dr
    F[:-1, :] -= flux; F[1:, :] += flux
    q = Qz[:, 1:-1]
    flux = q * _tvd_face(c, q, 1) - g.D_z[:, 1:-1] * g.A_z[:, 1:-1] * (c[:, 1:] - c[:, :-1]) / g.dz
    F[:, :-1] -= flux; F[:, 1:] += flux
    return F


def _upwind_grad(f, vel, axis, h):
    """vel * df/dx with first-order upwinding along axis (edge values copied)."""
    fp = np.moveaxis(f, axis, 0)
    pad = np.concatenate([fp[:1], fp, fp[-1:]])
    back = (pad[1:-1] - pad[:-2]) / h
    fwd = (pad[2:] - pad[1:-1]) / h
    v = np.moveaxis(vel, axis, 0)
    return np.moveaxis(np.where(v > 0, v * back, v * fwd), 0, axis)


def simulate_static(time_s=240.0, permeability=None, nr=42, nz=120, dt_max=0.05,
                    record_every_s=5.0, snapshots_s=(), verbose=False):
    """Static (held still) round teabag, isothermal, as in Lian & Astill (2002).

    Returns (t_s, A, info): times and the mean absorbance of the liquid outside
    the bag (what a stirred cup / their flow cell reads), plus a dict with the
    absorbance of the bottom 10 mm, the max speed history, the final fields and
    the wall-clock time.
    """
    k_perm = PERMEABILITY if permeability is None else float(permeability)
    g = _Grid(nr, nz)
    nu, nu_bed = MU / RHO, MU_BED / RHO
    lam = nu / k_perm
    nu_r = np.where(g.bag_r, nu_bed, nu)
    nu_z = np.where(g.bag_z, nu_bed, nu)
    lam_r = np.where(g.bag_r, lam, 0.0)
    lam_z = np.where(g.bag_z, lam, 0.0)
    dt_diff = 0.2 / (nu_bed * (1 / g.dr**2 + 1 / g.dz**2))
    dt_lu = None
    lu = None

    V_water = g.vol.sum()
    V_bag = g.vol[g.bag].sum()
    V_out = V_water - V_bag
    leaf_frac = LEAF_G * 1e-6 / V_bag                     # leaf volume (1 g ~ 1 mL) per bag volume
    m = np.where(g.bag, CE * V_water * g.vol / V_bag, 0.0)   # extractable solute, absorbance*m3
    c = np.zeros((nr, nz))
    u = np.zeros((nr + 1, nz))                            # radial velocity on radial faces
    w = np.zeros((nr, nz + 1))                            # axial velocity on axial faces
    rn, rc = g.rn[:, None], g.rc[:, None]

    t, next_rec, steps = 0.0, 0.0, 0
    ts, A_out, A_bot, umax_hist = [], [], [], []
    bottom = g.zc < 0.010
    t0 = _time.perf_counter()

    snaps, snap_todo = {}, sorted(snapshots_s)

    def record(umax):
        ts.append(t)
        A_out.append((c * g.vol)[~g.bag].sum() / V_out)
        A_bot.append((c[:, bottom] * g.vol[:, bottom]).sum() / g.vol[:, bottom].sum())
        umax_hist.append(umax)

    while t < time_s - 1e-12:
        umax = max(np.abs(u).max(), np.abs(w).max(), 1e-6)
        dt = min(dt_max, dt_diff, 0.4 * min(g.dr, g.dz) / umax, time_s - t)
        if dt < time_s - t:                               # snap to dt_max/2^n so the LU is reused
            dt = dt_max / 2.0 ** np.ceil(np.log2(dt_max / dt))
        if snap_todo and t >= snap_todo[0] - 1e-9:
            snaps[snap_todo.pop(0)] = c.copy()
        if t >= next_rec - 1e-9:
            record(umax)
            next_rec += record_every_s
        if dt != dt_lu:                                   # projection matrix depends on dt via the drag
            br, bz = 1.0 / (1.0 + lam_r * dt), 1.0 / (1.0 + lam_z * dt)
            lu = g.pressure_matrix(br, bz)
            dt_lu = dt

        # --- solute: transport, then first-order release in the bag (exact over dt)
        Qr, Qz = g.A_r * u, g.A_z * w
        c = c + dt * _transport(c, Qr, Qz, g) / g.vol
        rel = np.where(g.bag, (m - leaf_frac * g.vol * c) * (1 - np.exp(-KE * dt)), 0.0)
        m -= rel
        c += rel / g.vol

        # --- radial momentum on interior radial faces i = 1..NR-1
        wf = np.zeros((nr + 1, nz))                       # w averaged to radial faces
        wc = 0.5 * (w[:, 1:] + w[:, :-1])
        wf[1:-1] = 0.5 * (wc[1:] + wc[:-1])
        adv_u = _upwind_grad(u, u, 0, g.dr) + _upwind_grad(u, wf, 1, g.dz)
        Dc = (g.rn[1:, None] * u[1:] - g.rn[:-1, None] * u[:-1]) / (rc * g.dr)   # (1/r) d(ru)/dr at centres
        lap_u = np.zeros_like(u)
        lap_u[1:-1] = (Dc[1:] - Dc[:-1]) / g.dr
        upad = np.concatenate([-u[:, :1], u, u[:, -1:]], axis=1)                # no-slip bottom, free-slip top
        lap_u += (upad[:, 2:] - 2 * u + upad[:, :-2]) / g.dz**2
        us = u + dt * (-adv_u + nu_r * lap_u)
        us /= (1.0 + lam_r * dt)
        us[0] = 0.0; us[-1] = 0.0

        # --- axial momentum on interior axial faces j = 1..NZ-1
        uf = np.zeros((nr, nz + 1))
        uc = 0.5 * (u[1:] + u[:-1])
        uf[:, 1:-1] = 0.5 * (uc[:, 1:] + uc[:, :-1])
        adv_w = _upwind_grad(w, uf, 0, g.dr) + _upwind_grad(w, w, 1, g.dz)
        wpad = np.concatenate([w, -w[-1:]], axis=0)                                # no-slip side wall
        flux_r = g.rn[1:, None] * (wpad[1:] - wpad[:-1]) / g.dr                   # at radial faces 1..NR
        flux_r = np.concatenate([np.zeros((1, nz + 1)), flux_r], axis=0)
        lap_w = (flux_r[1:] - flux_r[:-1]) / (rc * g.dr)
        lap_w[:, 1:-1] += (w[:, 2:] - 2 * w[:, 1:-1] + w[:, :-2]) / g.dz**2
        buoy = np.zeros_like(w)
        buoy[:, 1:-1] = -G * BETA_A * 0.5 * (c[:, 1:] + c[:, :-1])              # dense tea sinks
        ws = w + dt * (-adv_w + nu_z * lap_w + buoy)
        ws /= (1.0 + lam_z * dt)
        ws[:, 0] = 0.0; ws[:, -1] = 0.0

        # --- projection: div(beta grad phi) = div(u*)/dt, u = u* - dt beta grad phi
        div = ((g.rn[1:, None] * us[1:] - g.rn[:-1, None] * us[:-1]) / (rc * g.dr)
               + (ws[:, 1:] - ws[:, :-1]) / g.dz)
        rhs = (div / dt).ravel(); rhs[0] = 0.0
        phi = lu.solve(rhs).reshape(nr, nz)
        u = us.copy(); w = ws.copy()
        u[1:-1] -= dt * br[1:-1] * (phi[1:] - phi[:-1]) / g.dr
        w[:, 1:-1] -= dt * bz[:, 1:-1] * (phi[:, 1:] - phi[:, :-1]) / g.dz

        t += dt
        steps += 1
        if verbose and steps % 2000 == 0:
            print(f"  t={t:6.1f} s  A={A_out[-1]:.3f}  umax={umax*1e3:.2f} mm/s  dt={dt:.4f}")

    record(max(np.abs(u).max(), np.abs(w).max()))
    div = ((g.rn[1:, None] * u[1:] - g.rn[:-1, None] * u[:-1]) / (rc * g.dr) + (w[:, 1:] - w[:, :-1]) / g.dz)
    info = dict(A_bottom=np.array(A_bot), umax=np.array(umax_hist), wall_s=_time.perf_counter() - t0,
                steps=steps, cells=nr * nz, grid=g, c=c, u=u, w=w, snapshots=snaps,
                max_divergence=float(np.abs(div).max()),
                mass_error=float(((c * g.vol).sum() + m.sum()) / (CE * V_water) - 1))
    return np.array(ts), np.array(A_out), info


# Lian & Astill (2002) Fig 9, read off the plot (absorbance at 445 nm vs s)
EXP_STATIC = np.array([
    [20, 0.12], [30, 0.17], [40, 0.24], [50, 0.31], [70, 0.47], [100, 0.62],
    [110, 0.69], [120, 0.72], [130, 0.78], [140, 0.83], [160, 0.89], [170, 0.90],
    [180, 0.94], [190, 0.98], [200, 0.99], [210, 1.00], [220, 1.03], [230, 1.05],
    [240, 1.07]])
EXP_DUNKED = np.array([
    [3.6, 0.15], [5.8, 0.23], [8, 0.35], [11.6, 0.53], [15.6, 0.72], [18, 0.87],
    [21.7, 1.07], [25.7, 1.23], [29.7, 1.39], [33.6, 1.53], [37.6, 1.67],
    [41.6, 1.80], [45.6, 1.93], [49.5, 2.03], [62, 2.06]])


def error_vs_experiment(ts, A):
    pred = np.interp(EXP_STATIC[:, 0], ts, A)
    return float(np.sqrt(np.mean((pred - EXP_STATIC[:, 1]) ** 2))), pred


if __name__ == "__main__":
    ts, A, info = simulate_static(240, verbose=True)
    rms, _ = error_vs_experiment(ts, A)
    print(f"static bag, 240 s: A = {A[-1]:.3f} (exp 1.07), RMS error {rms:.3f} absorbance, "
          f"max speed {info['umax'].max()*1e3:.1f} mm/s, {info['cells']} cells, "
          f"{info['steps']} steps, {info['wall_s']:.1f} s wall clock")
