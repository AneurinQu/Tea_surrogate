"""One calibrated CFD run (heat loss x0.75), 10 min, strength every 15 s -> JSON line."""
import sys, os, json, numpy as np
d = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(d, '..', 'simulator'))
import convection_sim as cs, teabag_mug_sim as m
for k in ('U_INNER', 'H_TOP', 'H_TOP_RAD', 'H_OUTER'): setattr(m, k, getattr(m, k) * 0.75)
T, W = float(sys.argv[1]), float(sys.argv[2]); TEA = float(sys.argv[3]) if len(sys.argv) > 3 else 3.125
s, info = cs.simulate_brew(TEA, W, T, 10.0, return_fields=True, snapshot_every_s=15)
vol = info['grid'].vol
t = [sn['t_min'] for sn in info['snapshots']]; C = [float(np.sum(sn['c'] * vol) / vol.sum()) for sn in info['snapshots']]
Tm = [float(np.sum(sn['T'] * vol) / vol.sum()) for sn in info['snapshots']]
print(json.dumps(dict(T0=T, water=W, tea=TEA, t=t, C=C, Tmean=Tm, C_end=s)), flush=True)
