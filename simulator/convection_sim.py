"""
Tea bag in a mug: convection-diffusion simulator ("CFD-lite")
==============================================================

The most physical (and most expensive) simulator in this repo. It solves the
flow of water in the mug, the temperature field and the tea concentration
field together, with the tea bag as a porous region whose leaves release tea
by the calibrated diffusion model of diffusion_sim.py.

    from convection_sim import simulate_cfd
    s = simulate_cfd(ratio=8, temp=100, time=4)                  # one run, ~5-10 s
    s, info = simulate_cfd(8, 100, 4, return_fields=True)       # + fields for plotting

    from convection_sim import simulate_brew                      # the four inputs directly
    s = simulate_brew(tea_g=2.5, water_ml=250, temp=100, time=4)  # bag size scales with tea_g

Inputs (as the other simulators): ratio (g leaf per L), temp (C when
poured), time (min the bag stays in). Output: strength, mg GAE/mL, of the
tea after the bag is lifted out and the mug is given a stir (= tea released
divided by water volume). info also gives the unstirred strength near the
top (where you would sip), temperatures and the full fields.

Geometry and physics
--------------------
Axisymmetric mug (2D in r, z; the tea bag sits on the centre line), radius
4 cm, depth set by the volume (250 mL -> 5 cm). Finite volumes / finite
differences on a 32 x 40 grid, explicit time stepping (dt = 0.05 s, smaller if NU_EFF is raised).

* Flow: incompressible Navier-Stokes in vorticity-streamfunction form
  (Stokes stream function psi, azimuthal vorticity omega), Boussinesq
  buoyancy from BOTH temperature (hot water rises) and dissolved tea (tea
  solution is denser and sinks, the "streamers" you see from a tea bag).
      d(omega)/dt + u.grad(omega) - u_r omega / r
          = nu (lap(omega) - omega/r^2) + g d(beta_T T - beta_c c)/dr
      E^2 psi = -r omega,   u_r = (1/r) dpsi/dz,  u_z = -(1/r) dpsi/dr
  (omega here is minus the usual du_r/dz - du_z/dr, hence the + sign on
  the buoyancy torque; checked: tea alone sinks down the axis, heat alone
  rises up the axis.)
  No-slip walls and bottom (Thom's wall vorticity), free-slip top surface.
  The bag is a porous (Darcy) region that strongly damps flow through it.
* Heat: advection-diffusion of temperature; heat lost at the open surface
  (convection + radiation + evaporation, as teabag_mug_sim.py) and through
  the side and bottom into a lumped ceramic mug that loses heat to the room.
* Tea: advection-diffusion of polyphenol concentration c, conservative
  finite volumes with exactly divergence-free fluxes (2 pi delta psi), so tea
  mass is conserved to round-off. Source: the leaves in the bag, modelled
  exactly as diffusion_sim.py (Fick's law in 9 particle-size classes, surface
  film, finite-difference radial grid), driven by the bag's mean temperature
  and mean concentration.

What is calibrated vs assumed
-----------------------------
Calibrated: leaf extraction (diffusion_sim.py, 0.5 % on held-out lab data).
Standard physics: Navier-Stokes, Boussinesq, heat transfer correlations.
ASSUMED, and the main uncertainty:
  * EFFECTIVE (eddy) viscosity / diffusivity NU_EFF = 3e-6 m2/s for momentum,
    heat and tea. Real mug convection is weakly turbulent (Rayleigh number
    ~1e8) and molecular tea diffusion (~5e-10 m2/s) cannot be resolved on a
    32 x 40 grid; an enhanced effective value represents the unresolved mixing.
    Results depend on it, so it is a natural input to vary or calibrate
    against your own measurements.
  * tea solution density coefficient BETA_C (dissolved solids ~3x polyphenols)
  * bag size/position and permeability; mug heat-transfer values
  * the water starts still (the stir from pouring is ignored)
Not checked against measured mug data.
"""

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

import diffusion_sim as _d
import teabag_mug_sim as _m

G = 9.81
RHO, CP = 1000.0, 4184.0
BETA_T = 6.0e-4          # 1/K, thermal expansion of hot water (~80 C)
BETA_C = 1.2e-3          # per (mg/mL polyphenol): ~3x as much dissolved solids,
                         # ~0.4 kg/m3 density rise per g/L solids (assumed)
NU_EFF = 3.0e-6          # m2/s effective viscosity = heat = tea diffusivity (ASSUMED)

MUG_RADIUS = 0.04        # m
BAG_RADIUS = 0.015       # m, bag region on the centre line
BAG_TOP_GAP = 0.005      # m below the surface
BAG_HEIGHT = 0.025       # m
BAG_DARCY = 50.0         # 1/s, flow damping in the bag (nu / permeability, capped)
NR, NZ = 32, 40
DT = 0.05                # s
LEAF_EVERY = 10          # update the leaf diffusion model every N flow steps
ADVECTION = "vanleer"   # heat and tea transport: "vanleer" (TVD, 2nd order) or "upwind"


class _Grid:
    def __init__(self, volume_ml, bag_scale=1.0):
        self.R = MUG_RADIUS
        self.H = volume_ml * 1e-6 / (np.pi * self.R**2)
        self.dr, self.dz = self.R / NR, self.H / NZ
        # bag region: volume scales with the tea mass (bag_scale = linear size factor),
        # kept inside the mug (at least 2 cells clear of the wall and the bottom)
        bag_r = min(BAG_RADIUS * bag_scale, self.R - 2 * self.dr)
        bag_h = min(BAG_HEIGHT * bag_scale, self.H - BAG_TOP_GAP - 2 * self.dz)
        self.bag_radius, self.bag_height = bag_r, bag_h
        # cell centres and corner coordinates
        self.rc = (np.arange(NR) + 0.5) * self.dr
        self.zc = (np.arange(NZ) + 0.5) * self.dz
        self.rn = np.arange(NR + 1) * self.dr
        self.zn = np.arange(NZ + 1) * self.dz
        # cell volumes (2 pi r dr dz, exact annulus)
        self.vol = (np.pi * (self.rn[1:] ** 2 - self.rn[:-1] ** 2) * self.dz)[:, None] * np.ones(NZ)
        # face areas
        self.A_r = 2 * np.pi * self.rn[:, None] * self.dz * np.ones(NZ)      # (NR+1, NZ)
        self.A_z = (np.pi * (self.rn[1:] ** 2 - self.rn[:-1] ** 2))[:, None] * np.ones(NZ + 1)
        # bag mask on cells and on corners
        rr, zz = np.meshgrid(self.rc, self.zc, indexing="ij")
        top = self.H - BAG_TOP_GAP
        self.bag = (rr < bag_r) & (zz < top) & (zz > top - bag_h)
        rn, zn = np.meshgrid(self.rn, self.zn, indexing="ij")
        self.bag_n = (rn < bag_r) & (zn < top) & (zn > top - bag_h)
        self._poisson()

    def _poisson(self):
        """E^2 psi = -r omega on interior corners, psi = 0 on the boundary."""
        nr, nz = NR - 1, NZ - 1
        idx = np.arange(nr * nz).reshape(nr, nz)
        rows, cols, vals = [], [], []
        dr2, dz2 = self.dr**2, self.dz**2
        for i in range(nr):
            r = self.rn[i + 1]
            for j in range(nz):
                k = idx[i, j]
                rows.append(k); cols.append(k); vals.append(-2 / dr2 - 2 / dz2)
                for di, coef in ((-1, 1 / dr2 + 1 / (2 * r * self.dr)), (1, 1 / dr2 - 1 / (2 * r * self.dr))):
                    if 0 <= i + di < nr:
                        rows.append(k); cols.append(idx[i + di, j]); vals.append(coef)
                for dj in (-1, 1):
                    if 0 <= j + dj < nz:
                        rows.append(k); cols.append(idx[i, j + dj]); vals.append(1 / dz2)
        A = sp.csc_matrix((vals, (rows, cols)), shape=(nr * nz, nr * nz))
        self.lu = spla.splu(A)

    def solve_psi(self, omega):
        rhs = -(self.rn[1:-1, None] * omega[1:-1, 1:-1]).ravel()
        psi = np.zeros((NR + 1, NZ + 1))
        psi[1:-1, 1:-1] = self.lu.solve(rhs).reshape(NR - 1, NZ - 1)
        return psi


class _Leaves:
    """Leaf diffusion model from diffusion_sim.py, stepped in time."""

    def __init__(self, W, T0):
        self.W = W
        self.x_eq = _d.X_REF * _d._arr(T0, _d.E_X)                 # mg/g
        self.n_r = 24
        f = np.linspace(0, 1, self.n_r + 1)
        self.vol = f[1:] ** 3 - f[:-1] ** 3
        dr = f[1] - f[0]
        self.G_in = f[:-1] ** 2 / dr
        self.G_surf = 1.0 / (0.5 * dr + 1.0 / _d.SIZE_BI)
        self.u = np.ones((_d.SIZE_R.size, self.n_r))

    def content(self):
        mean_u = self.u @ self.vol / self.vol.sum()
        return self.W * self.x_eq * np.sum(_d.SIZE_W * mean_u)    # mg still in the leaf

    def step(self, dt_min, T_c, c_local):
        k = _d.SIZE_R.size
        dtau = _d.DR2_REF * _d._arr(T_c, _d.E_D) * dt_min / _d.SIZE_R**2
        u_ext = _d.ALPHA_ML_PER_G * c_local / self.x_eq
        g = 3 * dtau[:, None]
        lower = np.zeros((k, self.n_r)); upper = np.zeros((k, self.n_r))
        lower[:, 1:] = -g * self.G_in[1:]
        upper[:, :-1] = -g * self.G_in[1:]
        diag = self.vol + g * np.concatenate([self.G_in[1:], [0.0]]) + g * np.concatenate([[0.0], self.G_in[1:]])
        diag[:, -1] += g[:, 0] * self.G_surf
        rhs = self.u * self.vol
        rhs[:, -1] += g[:, 0] * self.G_surf * u_ext
        before = self.content()
        self.u = _d._thomas(lower, diag, upper, rhs)
        return before - self.content()                             # mg released


def _face_values(phi, q, vol, dt, axis):
    """Face values on interior faces along `axis` for flux q (m3/s).

    ADVECTION = "vanleer": second-order TVD (MUSCL with the van Leer limiter and
    the Lax-Wendroff factor 1 - C, C = |q| dt / upwind cell volume), so steep
    fronts stay sharp without new wiggles. "upwind": first order (the original).
    """
    p = np.moveaxis(phi, axis, 0)
    qq = np.moveaxis(q, axis, 0)
    L1, R1 = p[:-1], p[1:]
    if ADVECTION == "upwind":
        face = np.where(qq > 0, L1, R1)
        return np.moveaxis(face, 0, axis)
    v = np.moveaxis(vol, axis, 0)
    pm = np.concatenate([p[:1], p, p[-1:]])           # zero-gradient ghost cells
    n = p.shape[0]
    L2, R2 = pm[0:n - 1], pm[3:n + 2]
    d = R1 - L1
    safe = np.where(np.abs(d) > 1e-30, d, 1e-30)
    lim = lambda r: (r + np.abs(r)) / (1 + np.abs(r))
    C_pos = np.clip(np.abs(qq) * dt / v[:-1], 0, 1)
    C_neg = np.clip(np.abs(qq) * dt / v[1:], 0, 1)
    face = np.where(qq > 0,
                    L1 + 0.5 * (1 - C_pos) * lim((L1 - L2) / safe) * d,
                    R1 - 0.5 * (1 - C_neg) * lim((R2 - R1) / safe) * d)
    return np.moveaxis(face, 0, axis)


def _advect_diffuse(phi, Qr, Qz, g, kappa, dt):
    """Conservative advection (van Leer TVD by default) + diffusion of a cell
    field, no-flux walls. Returns d(phi * vol)/dt."""
    F = np.zeros_like(phi)
    # radial faces 1..NR-1 (axis and wall faces carry no flux)
    q = Qr[1:-1, :]
    face = _face_values(phi, q, g.vol, dt, 0)
    flux = q * face - kappa * g.A_r[1:-1, :] * (phi[1:, :] - phi[:-1, :]) / g.dr
    F[:-1, :] -= flux
    F[1:, :] += flux
    # axial faces 1..NZ-1
    q = Qz[:, 1:-1]
    face = _face_values(phi, q, g.vol, dt, 1)
    flux = q * face - kappa * g.A_z[:, 1:-1] * (phi[:, 1:] - phi[:, :-1]) / g.dz
    F[:, :-1] -= flux
    F[:, 1:] += flux
    return F


def simulate_cfd(ratio, temp, time, volume_ml=250.0, mug_mass_g=300.0,
                 room_temp=20.0, humidity=0.5, nu_eff=None, return_fields=False,
                 snapshot_every_s=None, _bag_scale=None):
    """One convection-diffusion run. Scalars only (each run is expensive)."""
    nu = NU_EFF if nu_eff is None else float(nu_eff)
    W = ratio * volume_ml / 1000.0
    g = _Grid(volume_ml, 1.0 if _bag_scale is None else _bag_scale)
    leaves = _Leaves(W, temp)
    # explicit diffusion stability (axisymmetric Laplacian incl. 1/r^2 term), at most dt
    dt = min(DT, 0.4 / (nu * (3 / g.dr**2 + 2 / g.dz**2)))
    n_steps = int(np.ceil(time * 60 / dt))
    dt = time * 60 / n_steps

    T = np.full((NR, NZ), float(temp))
    c = np.zeros((NR, NZ))
    omega = np.zeros((NR + 1, NZ + 1))
    psi = np.zeros((NR + 1, NZ + 1))
    T_mug = float(room_temp)
    C_m = mug_mass_g * 1e-3 * _m.C_CERAMIC
    heat_cap = RHO * CP * g.vol
    A_top = g.A_z[:, -1]
    A_out = 2 * np.pi * (g.R + _m.MUG_WALL) * (g.H + 0.015) + np.pi * (g.R + _m.MUG_WALL) ** 2
    bag_vol = g.vol[g.bag].sum()
    snaps = []

    rn = g.rn[:, None]
    for step in range(n_steps):
        # --- velocities as face volume fluxes, from psi at corners (exactly divergence-free)
        Qr = 2 * np.pi * (psi[:, 1:] - psi[:, :-1])            # (NR+1, NZ), radial faces
        Qz = -2 * np.pi * (psi[1:, :] - psi[:-1, :])           # (NR, NZ+1), axial faces

        # --- heat
        dH = _advect_diffuse(T, Qr, Qz, g, nu, dt) * RHO * CP
        Ts = T[:, -1]
        evap = (_m.H_TOP / (_m.RHO_AIR * _m.CP_AIR)) * (_m._vapour_density(Ts) - _m._vapour_density(room_temp, humidity))
        dH[:, -1] -= A_top * ((_m.H_TOP + _m.H_TOP_RAD) * (Ts - room_temp) + np.maximum(evap, 0) * _m.LATENT_HEAT)
        q_side = _m.U_INNER * g.A_r[-1, :] * (T[-1, :] - T_mug)
        q_bot = _m.U_INNER * g.A_z[:, 0] * (T[:, 0] - T_mug)
        dH[-1, :] -= q_side
        dH[:, 0] -= q_bot
        T_mug += dt * (q_side.sum() + q_bot.sum() - _m.H_OUTER * A_out * (T_mug - room_temp)) / C_m
        T = T + dt * dH / heat_cap

        # --- tea: transport, then release from the leaves into the bag cells
        c = c + dt * _advect_diffuse(c, Qr, Qz, g, nu, dt) / g.vol
        if step % LEAF_EVERY == 0:
            T_bag = np.sum(T[g.bag] * g.vol[g.bag]) / bag_vol
            c_bag = np.sum(c[g.bag] * g.vol[g.bag]) / (bag_vol * 1e6)          # mg/mL
            released = leaves.step(LEAF_EVERY * dt / 60, T_bag, c_bag)       # mg
            c[g.bag] += released / bag_vol        # c is stored in mg per m3 (SI volumes)

        # --- vorticity at interior corners
        ur = np.zeros_like(psi); uz = np.zeros_like(psi)
        ur[1:-1, 1:-1] = (psi[1:-1, 2:] - psi[1:-1, :-2]) / (2 * g.dz) / rn[1:-1]
        uz[1:-1, 1:-1] = -(psi[2:, 1:-1] - psi[:-2, 1:-1]) / (2 * g.dr) / rn[1:-1]
        w = omega
        dwr_m = (w[1:-1, 1:-1] - w[:-2, 1:-1]) / g.dr
        dwr_p = (w[2:, 1:-1] - w[1:-1, 1:-1]) / g.dr
        dwz_m = (w[1:-1, 1:-1] - w[1:-1, :-2]) / g.dz
        dwz_p = (w[1:-1, 2:] - w[1:-1, 1:-1]) / g.dz
        u_i, v_i = ur[1:-1, 1:-1], uz[1:-1, 1:-1]
        adv = np.where(u_i > 0, u_i * dwr_m, u_i * dwr_p) + np.where(v_i > 0, v_i * dwz_m, v_i * dwz_p)
        r_i = rn[1:-1]
        lap = ((w[2:, 1:-1] - 2 * w[1:-1, 1:-1] + w[:-2, 1:-1]) / g.dr**2
               + (w[2:, 1:-1] - w[:-2, 1:-1]) / (2 * g.dr * r_i)
               + (w[1:-1, 2:] - 2 * w[1:-1, 1:-1] + w[1:-1, :-2]) / g.dz**2
               - w[1:-1, 1:-1] / r_i**2)
        # buoyancy: density anomaly from cells to corners, radial gradient
        b = BETA_T * T - BETA_C * c / 1e6                       # c back to mg/mL
        db_dr = ((b[1:, 1:] + b[1:, :-1]) - (b[:-1, 1:] + b[:-1, :-1])) / (2 * g.dr)
        # With E^2 psi = -r omega (as solved here), omega is minus the usual
        # du_r/dz - du_z/dr, so the buoyancy torque -g d(b)/dr enters with a plus sign.
        src = G * db_dr
        w_new = w.copy()
        w_new[1:-1, 1:-1] = w[1:-1, 1:-1] + dt * (-adv + u_i * w[1:-1, 1:-1] / r_i + nu * lap + src)
        w_new[g.bag_n] /= (1 + BAG_DARCY * dt)                  # porous bag damps flow
        psi = g.solve_psi(w_new)
        # boundary vorticity: no-slip wall and bottom (Thom), free-slip top, axis
        w_new[-1, 1:-1] = -2 * psi[-2, 1:-1] / (g.R * g.dr**2)
        w_new[1:-1, 0] = -2 * psi[1:-1, 1] / (rn[1:-1, 0] * g.dz**2)
        w_new[:, -1] = 0.0
        w_new[0, :] = 0.0
        omega = w_new

        if snapshot_every_s and step % int(snapshot_every_s / dt) == 0:
            snaps.append(dict(t_min=step * dt / 60, T=T.copy(), c=c.copy() / 1e6, psi=psi.copy()))

    V_ml = g.vol.sum() * 1e6
    c_ml = c / 1e6                                              # mg/mL
    total_mg = np.sum(c_ml * g.vol * 1e6)
    strength = total_mg / V_ml
    top = slice(NZ - 4, NZ)                                     # top ~5 mm, away from the bag
    sip = np.sum((c_ml * g.vol)[NR // 2:, top]) / np.sum(g.vol[NR // 2:, top])
    info = dict(strength_stirred=strength, strength_top_unstirred=sip,
                T_mean=float(np.sum(T * g.vol) / g.vol.sum()), T_mug=T_mug,
                released_mg=W * leaves.x_eq - leaves.content(), tea_in_water_mg=total_mg,
                max_speed_mm_s=float(1e3 * np.max(np.abs(np.r_[Qr.ravel() / np.maximum(g.A_r.ravel(), 1e-12)]))))
    if return_fields:
        info.update(grid=g, T=T, c=c_ml, psi=psi, omega=omega, snapshots=snaps)
        return strength, info
    return strength


REF_TEA_G = 2.0     # g of leaf the default bag region (r 15 mm, h 25 mm) was sized for

BREW_BOUNDS = {"tea_g": (1.0, 6.0), "water_ml": (150.0, 400.0),
               "temp": (60.0, 100.0), "time": (0.5, 10.0)}


def simulate_brew(tea_g, water_ml, temp, time, **kwargs):
    """Convection-diffusion run with the four inputs set directly.

    tea_g     grams of leaf (one bag ~2-3 g; two bags ~5 g)        1-6
    water_ml  water poured into the mug, mL                       150-400
    temp      water temperature when poured, C                    60-100
    time      minutes the bag stays in                            0.5-10

    The bag region's volume scales with the tea mass (linear size ~ mass^1/3),
    the water depth with the volume (mug radius fixed at 4 cm). Returns the
    stirred strength in mg GAE/mL, like simulate_cfd; extra keyword arguments
    (room_temp, mug_mass_g, nu_eff, return_fields, ...) are passed through.
    """
    ratio = 1000.0 * tea_g / water_ml
    return simulate_cfd(ratio, temp, time, volume_ml=water_ml,
                        _bag_scale=(tea_g / REF_TEA_G) ** (1 / 3), **kwargs)


if __name__ == "__main__":
    import time as _time
    t0 = _time.perf_counter()
    s, info = simulate_cfd(8, 100, 4, return_fields=True)
    print(f"2 g bag in 250 mL, 100 C, 4 min: stirred {s:.3f} mg/mL, "
          f"unstirred top {info['strength_top_unstirred']:.3f} mg/mL, "
          f"mean water {info['T_mean']:.1f} C   ({_time.perf_counter() - t0:.1f} s)")
