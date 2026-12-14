"""Main-effect slices and response surfaces of the calibrated mug CFD.
Strength = absorbance per cm at 445 nm = K * C (K = 1.543, fitted to the 14 Dec brew log;
no camera ceiling). Bag 3.125 g, heat loss x0.75. Data: sweep.jsonl (run calibration/sweep.py)."""
import json, os, numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import cm
from matplotlib.colors import LinearSegmentedColormap
d = os.path.dirname(os.path.abspath(__file__)); K = 1.543
R = [json.loads(l) for l in open(os.path.join(d, 'data', 'sweep.jsonl'))]
Ts = sorted({r['T0'] for r in R}); Ws = sorted({r['water'] for r in R}); tg = np.linspace(0.5, 10, 39)
A = np.zeros((len(Ts), len(Ws), len(tg)))
for r in R: A[Ts.index(r['T0']), Ws.index(r['water'])] = K * np.interp(tg, r['t'], r['C'])
np.savez(os.path.join(d, 'data', 'response_grid.npz'), T=Ts, water=Ws, time=tg, A_per_cm=A)
RAMP = ['#b6d5f8', '#84b9f3', '#519ced', '#257de0', '#1b64be', '#0e3d7e']
BL = LinearSegmentedColormap.from_list('b', ['#cce3fd'] + RAMP)
plt.rcParams.update({'font.size': 10, 'axes.edgecolor': '#999', 'axes.labelcolor': '#191919',
                     'xtick.color': '#666', 'ytick.color': '#666', 'axes.spines.top': False, 'axes.spines.right': False})
iW, it4, iT = Ws.index(250), int(np.argmin(abs(tg - 4))), Ts.index(85)
YL = 'Strength (absorbance per cm, 445 nm)'
def shades(n): return [RAMP[int(round(i * (len(RAMP) - 1) / max(n - 1, 1)))] for i in range(n)]
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6), sharey=True)
# 1 temperature, lines = times
for c, t in zip(shades(4), (1, 2, 4, 8)):
    j = int(np.argmin(abs(tg - t))); ax[0].plot(Ts, A[:, iW, j], color=c, lw=2, marker='o', ms=4); ax[0].annotate(f'{t} min', (Ts[-1], A[-1, iW, j]), xytext=(4, 0), textcoords='offset points', va='center', color='#191919')
ax[0].set(xlabel='Pour temperature (°C)', ylabel=YL, title='Temperature (250 mL water)')
# 2 time, lines = temperatures
for c, T in zip(shades(5), (60, 70, 80, 90, 100)):
    i = Ts.index(T); ax[1].plot(tg, A[i, iW], color=c, lw=2); ax[1].annotate(f'{T} °C', (tg[-1], A[i, iW, -1]), xytext=(4, 0), textcoords='offset points', va='center', color='#191919')
ax[1].set(xlabel='Steep time (min)', title='Time (250 mL water)')
# 3 water, lines = times
for c, t in zip(shades(4), (1, 2, 4, 8)):
    j = int(np.argmin(abs(tg - t))); ax[2].plot(Ws, A[iT, :, j], color=c, lw=2, marker='o', ms=4); ax[2].annotate(f'{t} min', (Ws[-1], A[iT, -1, j]), xytext=(4, 0), textcoords='offset points', va='center', color='#191919')
ax[2].set(xlabel='Water volume (mL)', title='Water volume (85 °C pour)')
for a in ax: a.grid(color='#eee'); a.margins(x=0.12)
fig.suptitle('Calibrated mug CFD: main-effect slices (one 3.125 g bag, other inputs fixed)', x=0.01, ha='left', color='#191919')
fig.tight_layout(); fig.savefig(os.path.join(d, '..', 'figures', 'main_effects.png'), dpi=200)
# 3D response surfaces
fig = plt.figure(figsize=(16, 5.2))
TT, tt = np.meshgrid(Ts, tg, indexing='ij'); WW, tt2 = np.meshgrid(Ws, tg, indexing='ij'); TT3, WW3 = np.meshgrid(Ts, Ws, indexing='ij')
spec = [(TT, tt, A[:, iW, :], 'Pour temperature (°C)', 'Steep time (min)', 'Temperature × time (250 mL)'),
        (WW, tt2, A[iT], 'Water volume (mL)', 'Steep time (min)', 'Water × time (85 °C)'),
        (TT3, WW3, A[:, :, it4], 'Pour temperature (°C)', 'Water volume (mL)', 'Temperature × water (4 min)')]
vmax = A.max()
for k, (X, Y, Z, xl, yl, ti) in enumerate(spec):
    a = fig.add_subplot(1, 3, k + 1, projection='3d')
    a.plot_surface(X, Y, Z, cmap=BL, vmin=0, vmax=vmax, edgecolor='#ffffff', lw=0.3, antialiased=True)
    a.set(xlabel=xl, ylabel=yl, zlabel='A per cm', title=ti); a.view_init(25, -130)
fig.suptitle('Calibrated mug CFD: response surfaces', x=0.01, ha='left', color='#191919')
fig.tight_layout(); fig.savefig(os.path.join(d, '..', 'figures', 'response_surfaces_3d.png'), dpi=200)
# contour versions (easier to read values off)
fig, ax = plt.subplots(1, 3, figsize=(15, 4.4))
for a, (X, Y, Z, xl, yl, ti) in zip(ax, spec):
    cs_ = a.contourf(X, Y, Z, levels=12, cmap=BL, vmin=0, vmax=vmax); a.contour(X, Y, Z, levels=12, colors='#ffffff', linewidths=0.4)
    a.set(xlabel=xl, ylabel=yl, title=ti); fig.colorbar(cs_, ax=a, label='A per cm')
fig.tight_layout(); fig.savefig(os.path.join(d, '..', 'figures', 'response_contours.png'), dpi=200)
print('range A/cm %.3f-%.3f' % (A.min(), A.max()), 'at 85C/250mL/4min %.3f' % A[iT, iW, it4])
