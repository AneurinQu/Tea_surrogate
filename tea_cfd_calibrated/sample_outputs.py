"""Run the calibrated CFD at random input settings and save the results to a CSV.

    python sample_outputs.py                                   # 100 samples, seed 0 -> temp file
    python sample_outputs.py -n 200 --seed 3 --out outputs/gp_train.csv

Tea is fixed at one bag (TEA_G = 3.125 g, the calibrated value). Water, temperature and
time are drawn uniformly from RANGES (edit below). Runs in parallel on all cores.
"""
import argparse, csv, os, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np

TEA_G = 3.125              # one Yorkshire Tea bag, never varied
RANGES = {                 # (low, high), sampled uniformly
    "water_ml": (150, 300),
    "temp_C": (70, 100),
    "time_min": (1, 8),
}
COLS = ["tea_g", "water_ml", "temp_C", "time_min", "strength_mg_per_mL",
        "A_per_cm", "A_per_cm_camera_7cm", "T_end_C", "run_s"]


def run(x):
    from tea_cfd import brew, camera_A
    t0 = time.perf_counter()
    r = brew(TEA_G, *x)
    return [TEA_G] + list(x) + [r["mg_per_mL"], r["A_per_cm"], camera_A(r["A_per_cm"], 7.0) / 7.0,
                      r["T_end_C"], time.perf_counter() - t0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-n", type=int, default=100, help="number of samples (default 100)")
    ap.add_argument("--seed", type=int, default=0, help="random seed (default 0)")
    ap.add_argument("--out", help="CSV path (default: a new temporary file)")
    ap.add_argument("--workers", type=int, default=None, help="parallel runs (default: all cores)")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    lo = np.array([v[0] for v in RANGES.values()], float); hi = np.array([v[1] for v in RANGES.values()], float)
    X = lo + (hi - lo) * rng.random((a.n, len(RANGES)))
    out = a.out or tempfile.NamedTemporaryFile(prefix="tea_cfd_samples_", suffix=".csv", delete=False).name
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    t0 = time.perf_counter()
    print(f"{'#':>4} {'tea_g':>6} {'water':>6} {'temp':>6} {'time':>5} {'mg/mL':>7} {'A/cm':>6} {'T_end':>6}")
    with open(out, "w", newline="") as f, ProcessPoolExecutor(a.workers) as ex:
        w = csv.writer(f); w.writerow(COLS)
        for i, row in enumerate(ex.map(run, map(tuple, X)), 1):
            w.writerow([f"{v:.6g}" for v in row]); f.flush()
            print(f"{i:4d} {row[0]:6.2f} {row[1]:6.0f} {row[2]:6.1f} {row[3]:5.2f} {row[4]:7.3f} {row[5]:6.3f} {row[7]:6.1f}")
    print(f"\n{a.n} samples in {time.perf_counter() - t0:.0f} s -> {out}")


if __name__ == "__main__":
    main()
