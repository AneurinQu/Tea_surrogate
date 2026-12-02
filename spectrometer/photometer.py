"""
Cuvette photometer for tea: Arduino + AS7341 + blue LED + 1 cm cuvette.

Usage
-----
  pip install pyserial numpy            (matplotlib optional, for the plot)
  python log_brew.py --list             # find the Arduino's port

  python photometer.py --port PORT live
      Live counts, for lining up the LED and sensor and choosing the gain.
      With a water cuvette in, aim for 10,000-30,000 counts on F2 (445 nm).

  python photometer.py --port PORT linearity
      Dilution series of one strong brew. Checks Beer-Lambert is straight
      and tells you how far to dilute your samples.

  python photometer.py --port PORT measure --brew B01
      Reads the cuvettes from one brew, one per planned time point, and
      writes the results straight into ../experiment/brew_plan_and_readings.csv.

Add --gain-steps N (e.g. -1 or 2) to any command if `live` showed you need a
different gain. Use the same value every session.

How the numbers are made
------------------------
Each sample the sketch reads the sensor with the LED on and off; on - off
removes room light. A blank cuvette (dilution water only) gives I0, each tea
cuvette gives I, and per colour band

    A = log10(I0 / I)                       (absorbance of the cuvette, 1 cm)
    colour_reading = A_445 / tea_fraction   (absorbance of the undiluted tea, per cm)

tea_fraction is the share of tea in the cuvette, e.g. 1 mL tea + 3 mL water
= 0.25. By Beer-Lambert, colour_reading = k * C_TP, where C_TP is the total
polyphenol concentration the simulators output and k is fitted later.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

from log_brew import BANDS, SATURATED, parse_line, read_samples, serial

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "experiment" / "brew_plan_and_readings.csv"
MAIN = 1                     # index of F2 = 445 nm, the main band
REPORT = [0, 1, 2]           # 415, 445, 480 nm: the bands a blue LED lights up
MIN_COUNTS = 200             # bands dimmer than this in the blank are not reported
PLAN_COLS = ["tea_fraction", "A415", "A445", "A480"]


# ---------------------------------------------------------------- serial
def connect(port, gain_steps):
    ser = serial.Serial(port, 115200, timeout=2)
    time.sleep(2.5)                          # the Arduino resets when the port opens
    ser.reset_input_buffer()
    ser.write(b"X"); time.sleep(0.2)         # external LED on D3
    for _ in range(abs(gain_steps)):
        ser.write(b"+" if gain_steps > 0 else b"-"); time.sleep(0.2)
    time.sleep(0.5)
    ser.reset_input_buffer()
    return ser


def read_cuvette(ser, seconds=3.0, settle=1.0):
    """Average LED-on minus LED-off over `seconds`, after `settle` s."""
    read_samples(ser, settle)                # let the cuvette and LED settle
    ser.reset_input_buffer()
    s = read_samples(ser, seconds)
    if len(s) < 3:
        sys.exit("Too few readings. Is the sketch running and the port right?")
    on = np.array([x[1] for x in s])[:, :8]
    off = np.array([x[2] for x in s])[:, :8]
    return dict(net=(on - off).mean(0), net_each=on - off,
                saturated=bool(on.max() > SATURATED), n=len(s))


def absorbance(reading, blank):
    i0 = np.clip(blank["net"], 1, None)
    a = -np.log10(np.clip(reading["net"], 1, None) / i0)
    a_each = -np.log10(np.clip(reading["net_each"], 1, None) / i0)
    a[blank["net"] < MIN_COUNTS] = np.nan
    return a, a_each.std(0)


def take_blank(ser, what="BLANK: a cuvette of the dilution water only"):
    input(f"\nInsert the {what}, close the lid, press Enter...")
    b = read_cuvette(ser, seconds=4)
    print("  blank counts:", ", ".join(f"{BANDS[i]} nm {b['net'][i]:.0f}" for i in REPORT))
    if b["saturated"]:
        print("  WARNING: saturated. Restart with one lower --gain-steps (e.g. -1).")
    elif b["net"][MAIN] < 3000:
        print("  WARNING: weak signal at 445 nm. Check alignment, or restart with --gain-steps 1.")
    return b


def show(a, sd):
    return "  ".join(f"A{BANDS[i]}={a[i]:.3f}" for i in REPORT if np.isfinite(a[i])) + \
        f"   (noise {sd[MAIN]:.4f})"


def log_raw(out, row):
    path = out / "cuvettes.csv"
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def raw_row(kind, label, tea_fraction, a, sd, r, blank):
    row = dict(recorded=time.strftime("%Y-%m-%d %H:%M:%S"), kind=kind, label=label,
               tea_fraction=tea_fraction)
    row.update({f"A{b}": f"{a[i]:.5f}" for i, b in enumerate(BANDS)})
    row["sdA445"] = f"{sd[MAIN]:.5f}"
    row.update({f"net{b}": f"{r['net'][i]:.1f}" for i, b in enumerate(BANDS)})
    row.update({f"blank{b}": f"{blank['net'][i]:.1f}" for i, b in enumerate(BANDS)})
    return row


# ---------------------------------------------------------------- commands
def cmd_live(ser, a):
    print("Live LED-on minus LED-off counts (Ctrl-C to stop). Aim for 10,000-30,000 on 445 nm with water.")
    try:
        while True:
            s = parse_line(ser.readline().decode(errors="ignore"))
            if s is None:
                continue
            _, on, off = s
            net = on - off
            flag = "  SATURATED" if on[:8].max() > SATURATED else ""
            print("\r" + "   ".join(f"{BANDS[i]} nm {net[i]:7.0f}" for i in REPORT)
                  + f"   room light {off[MAIN]:5.0f}{flag}     ", end="")
    except KeyboardInterrupt:
        print()


def cmd_linearity(ser, a):
    fr = [float(x) for x in a.fractions.split(",")]
    print("\nDILUTION SERIES. Make one strong brew (the strongest in your plan: 1 bag,\n"
          "150 mL, just-boiled water, 10 min), let it cool, then fill cuvettes with\n"
          "tea + water in these proportions (4 mL total):")
    for f in fr:
        print(f"  tea fraction {f:<7g} = {4*f:.2f} mL tea + {4*(1-f):.2f} mL water")
    blank = take_blank(ser)
    rows = []
    for f in fr:
        input(f"\nInsert the cuvette with tea fraction {f:g}, press Enter...")
        r = read_cuvette(ser)
        A, sd = absorbance(r, blank)
        print("  " + show(A, sd) + ("  SATURATED" if r["saturated"] else ""))
        rows.append((f, A[MAIN]))
        log_raw(a.out, raw_row("linearity", "", f, A, sd, r, blank))
    f, A = np.array(rows).T
    ok = np.isfinite(A)
    f, A = f[ok], A[ok]
    order = np.argsort(f)
    f, A = f[order], A[order]
    low = f <= np.sort(f)[min(2, len(f) - 1)]          # three weakest samples: surely linear
    slope = (f[low] @ A[low]) / (f[low] @ f[low])      # straight line through the origin
    dev = (A - slope * f) / (slope * f)
    print(f"\nSlope from the weakest samples: A445 = {slope:.3f} x tea_fraction")
    print("  fraction   A445    straight-line   deviation")
    for fi, ai, di in zip(f, A, dev):
        print(f"  {fi:8.4g}  {ai:6.3f}   {slope*fi:6.3f}        {100*di:+5.1f} %")
    good = A[np.abs(dev) < 0.05]
    a_max = good.max() if len(good) else float("nan")
    print(f"\nStays within 5 % of a straight line up to A445 = {a_max:.2f}.")
    if np.isfinite(a_max) and slope > 0:
        f_max = 0.8 * a_max / slope              # keep a 20 % safety margin
        choices = [x for x in (1.0, 0.5, 0.25, 0.2, 0.125, 0.1) if x <= f_max]
        pick = choices[0] if choices else f_max
        print(f"With a 20 % margin, your strongest brew stays in range up to tea fraction {f_max:.2f}.\n"
              f"Use tea_fraction = {pick:g} for every sample "
              f"({4*pick:g} mL tea + {4*(1-pick):g} mL water).\n"
              f"Measure with:  measure --brew Bxx --tea-fraction {pick:g} --a-max {a_max:.2f}")
    (a.out / "linearity.json").write_text(json.dumps(dict(
        fractions=f.tolist(), A445=A.tolist(), slope=slope, A_max_linear=float(a_max),
        recorded=time.strftime("%Y-%m-%d %H:%M:%S")), indent=2))
    try:
        import matplotlib.pyplot as plt
        x = np.linspace(0, f.max(), 50)
        plt.plot(f, A, "o", label="measured")
        plt.plot(x, slope * x, "--", label="Beer-Lambert straight line")
        plt.xlabel("tea fraction in cuvette"); plt.ylabel("A at 445 nm (1 cm)")
        plt.legend(); plt.tight_layout(); plt.savefig(a.out / "linearity.png", dpi=150)
        print(f"plot saved to {a.out / 'linearity.png'}")
    except ImportError:
        pass


def load_plan():
    with open(PLAN, newline="") as fh:
        rd = csv.DictReader(fh)
        cols = list(rd.fieldnames)
        rows = list(rd)
    for c in PLAN_COLS:
        if c not in cols:
            cols.insert(cols.index("colour_reading"), c)
    return cols, rows


def save_plan(cols, rows):
    tmp = PLAN.with_suffix(".tmp")
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    tmp.replace(PLAN)


def cmd_measure(ser, a):
    cols, rows = load_plan()
    mine = [r for r in rows if r["brew_id"] == a.brew]
    if not mine:
        print(f"{a.brew} is not in the plan; readings go to data/cuvettes.csv only.")
    blank = take_blank(ser)
    fmt = lambda x: f"{x:.4f}" if np.isfinite(x) else ""
    queue = [(r, r["time_min"]) for r in mine]
    i = 0
    while True:
        if i < len(queue):
            row, label = queue[i]
            k = input(f"\nInsert {a.brew} t = {label} min, press Enter (s = skip, q = quit)... ").strip()
            if k == "q":
                break
            if k == "s":
                i += 1
                continue
        else:
            label = input("\nExtra cuvette? Insert it, type a label (e.g. 10-stirred) and press Enter,\n"
                          "or just press Enter to finish: ").strip()
            if not label:
                break
            row = None
        r = read_cuvette(ser)
        A, sd = absorbance(r, blank)
        strength = A[MAIN] / a.tea_fraction
        print("  " + show(A, sd) + f"   undiluted A445 = {strength:.3f}"
              + ("   SATURATED" if r["saturated"] else ""))
        if A[MAIN] > a.a_max:
            print(f"  WARNING: A445 above {a.a_max}, outside the straight-line range. "
                  "Remake this one more dilute and record the fraction in notes.")
        log_raw(a.out, raw_row("sample", f"{a.brew} t={label}", a.tea_fraction, A, sd, r, blank))
        if row is not None:
            row.update(tea_fraction=f"{a.tea_fraction:g}", A415=fmt(A[0]), A445=fmt(A[1]),
                       A480=fmt(A[2]), colour_reading=fmt(strength))
            save_plan(cols, rows)
            i += 1
    end = read_blank_check(ser, blank, a)
    print(f"\nSaved to {PLAN.name} and {a.out / 'cuvettes.csv'}." + end)


def read_blank_check(ser, blank, a):
    input("\nDrift check: put the BLANK back in, press Enter...")
    r = read_cuvette(ser)
    A, sd = absorbance(r, blank)
    log_raw(a.out, raw_row("blank_check", a.brew, 0, A, sd, r, blank))
    msg = f" Blank drift A445 = {A[MAIN]:+.4f}"
    if abs(A[MAIN]) > 0.01:
        msg += " (more than 0.01: check the LED and lid, and note it)"
    return msg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True)
    ap.add_argument("--gain-steps", type=int, default=0)
    ap.add_argument("--out", default=str(HERE / "data"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("live")
    p = sub.add_parser("linearity")
    p.add_argument("--fractions", default="0.0625,0.125,0.25,0.5,0.75,1")
    p = sub.add_parser("measure")
    p.add_argument("--brew", required=True)
    p.add_argument("--tea-fraction", type=float, default=0.25,
                   help="share of tea in the cuvette (1 mL tea + 3 mL water = 0.25)")
    p.add_argument("--a-max", type=float, default=1.0,
                   help="warn above this cuvette absorbance (from the linearity run)")
    a = ap.parse_args()
    a.out = Path(a.out); a.out.mkdir(exist_ok=True)
    ser = connect(a.port, a.gain_steps)
    try:
        {"live": cmd_live, "linearity": cmd_linearity, "measure": cmd_measure}[a.cmd](ser, a)
    finally:
        ser.close()


if __name__ == "__main__":
    main()
