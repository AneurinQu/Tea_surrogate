"""Regenerate sweep.jsonl (54 runs, ~5 min on 4 cores):  python calibration/sweep.py"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
d = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(d, ".."))


def one(a):
    from tea_cfd import brew, K
    T, W = a
    r = brew(3.125, W, T, 10.0, history=True)
    return dict(T0=T, water=W, tea=3.125, t=r["t_min"].tolist(), C=(r["A_per_cm_t"] / K).tolist(),
                Tmean=r["T_C_t"].tolist(), C_end=r["mg_per_mL"])


if __name__ == "__main__":
    grid = [(T, W) for T in range(60, 101, 5) for W in range(150, 401, 50)]
    with ProcessPoolExecutor() as ex, open(os.path.join(d, "data", "sweep.jsonl"), "w") as f:
        for r in ex.map(one, grid):
            f.write(json.dumps(r) + "\n")
