"""
Log one tea brew from the Arduino tea spectrometer.

Usage
-----
  pip install pyserial numpy
  python log_brew.py --list                         # find the Arduino's port
  python log_brew.py --port /dev/tty.usbmodem14101 --brew B01 \
                     --volume 250 --temp 100 --minutes 10

What it does
------------
1. REFERENCE: with plain hot water in the mug (no tea bag), it records
   ~15 s and averages it. This is "100 % light" for every band.
2. You drop the bag in and press Enter at the same moment: t = 0.
3. BREW: logs every sample for --minutes, then stops (Ctrl-C stops early).

Each sample: LED-on minus LED-off (removes room light), divided by the
reference, gives transmittance T and absorbance A = -log10(T) per band.
Output: data/<brew>.csv with time_min, A_415 ... A_680, raw counts, and a
data/<brew>_meta.json with volume, temperature, gain etc.

Saturation: if any LED-on reading in the reference is above 32,000 the gain
is too high; if the brightest band is below ~3,000 it is too low. The script
warns you; change the gain with --gain-steps (e.g. -1) and redo the reference.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    sys.exit("Install pyserial first:  pip install pyserial")

BANDS = [415, 445, 480, 515, 555, 590, 630, 680]
NAMES = [f"F{i}_{b}" for i, b in enumerate(BANDS, 1)] + ["clear", "nir"]
SATURATED = 32000              # full scale is (ATIME+1)*(ASTEP+1) = 36000 counts in the sketch


def parse_line(line):
    """Return (ms, on[10], off[10]) or None for comments / bad lines."""
    line = line.strip()
    if not line or line.startswith("#"):
        if line:
            print("  arduino:", line)
        return None
    parts = line.split(",")
    if len(parts) != 21:
        return None
    try:
        vals = [int(p) for p in parts]
    except ValueError:
        return None
    return vals[0], np.array(vals[1:11], float), np.array(vals[11:21], float)


def read_samples(ser, seconds, on_sample=None):
    out = []
    t_end = time.time() + seconds
    while time.time() < t_end:
        s = parse_line(ser.readline().decode(errors="ignore"))
        if s is None:
            continue
        out.append(s)
        if on_sample:
            on_sample(s)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list serial ports and exit")
    ap.add_argument("--port")
    ap.add_argument("--brew", help="brew id, e.g. B01 (matches brew_plan_and_readings.csv)")
    ap.add_argument("--volume", type=float, help="water volume, mL")
    ap.add_argument("--temp", type=float, help="water temperature when poured, C")
    ap.add_argument("--minutes", type=float, default=10.0)
    ap.add_argument("--mug-diameter-cm", type=float, default=8.0)
    ap.add_argument("--gain-steps", type=int, default=0,
                    help="change Arduino gain by this many steps before starting (e.g. -2)")
    ap.add_argument("--notes", default="")
    ap.add_argument("--out", default="data")
    a = ap.parse_args()

    if a.list:
        for p in serial.tools.list_ports.comports():
            print(p.device, "-", p.description)
        return
    if not (a.port and a.brew and a.volume and a.temp):
        ap.error("--port, --brew, --volume and --temp are needed")

    out = Path(a.out); out.mkdir(exist_ok=True)
    ser = serial.Serial(a.port, 115200, timeout=2)
    time.sleep(2.5)                       # Arduino resets when the port opens
    ser.reset_input_buffer()
    ser.write(b"O"); time.sleep(0.2)      # mug mode uses the sensor's onboard white LED
    for _ in range(abs(a.gain_steps)):
        ser.write(b"+" if a.gain_steps > 0 else b"-"); time.sleep(0.2)

    # ---- 1. reference ----
    input("\nPour the hot water into the mug (NO tea bag yet), place it under the sensor,\n"
          "then press Enter to record the reference...")
    ser.reset_input_buffer()              # drop readings taken while waiting
    ref = read_samples(ser, 15)
    if len(ref) < 5:
        sys.exit("Too few readings. Is the sketch running and the port right?")
    ref_on = np.mean([s[1] for s in ref], axis=0)
    ref_off = np.mean([s[2] for s in ref], axis=0)
    ref_net = ref_on - ref_off
    print("reference (LED on - off):", dict(zip(NAMES, ref_net.round().astype(int))))
    if ref_on.max() > SATURATED:
        print("WARNING: reference is saturated. Re-run with --gain-steps -1 (or lower).")
    if ref_net[:8].max() < 3000:
        print("WARNING: reference is weak. Re-run with --gain-steps 1, or raise the LED current.")

    # ---- 2. brew ----
    input("\nNow drop the tea bag in and press Enter at the same moment (t = 0)...")
    ser.reset_input_buffer()
    t0 = None
    rows = []

    def show(s):
        nonlocal t0
        ms, on, off = s
        t0 = ms if t0 is None else t0
        net = np.clip(on - off, 1, None)
        A = -np.log10(net / np.clip(ref_net, 1, None))
        tmin = (ms - t0) / 60000
        rows.append([tmin, *A, *on, *off])
        flag = "  SATURATED" if on.max() > SATURATED else ""
        print(f"\r t = {tmin:5.2f} min   A(555) = {A[4]:.3f}   A(630) = {A[6]:.3f}{flag}   ", end="")

    try:
        read_samples(ser, a.minutes * 60, show)
    except KeyboardInterrupt:
        print("\nstopped early")
    ser.close()
    print()

    # ---- 3. save ----
    header = (["time_min"] + [f"A_{n}" for n in NAMES]
              + [f"on_{n}" for n in NAMES] + [f"off_{n}" for n in NAMES])
    csv_path = out / f"{a.brew}.csv"
    np.savetxt(csv_path, np.array(rows), delimiter=",", header=",".join(header),
               comments="", fmt="%.5g")
    meta = dict(brew=a.brew, volume_ml=a.volume, start_temp_C=a.temp,
                mug_diameter_cm=a.mug_diameter_cm, minutes=a.minutes,
                reference_net=dict(zip(NAMES, ref_net.tolist())),
                gain_steps=a.gain_steps, notes=a.notes,
                recorded=time.strftime("%Y-%m-%d %H:%M:%S"))
    (out / f"{a.brew}_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"saved {len(rows)} samples to {csv_path}")


if __name__ == "__main__":
    main()
