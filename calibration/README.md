# CFD calibration to brew log (14 Dec 2026)

All colour comparisons use **absorbance per cm** (A / path_cm).

Model: `convection_sim.simulate_brew(3.125 g, water_ml, start_T, time_min)`, heat-loss coefficients x 0.75.
Calibration brews: B01-B09, B13, B14. Held out: B10-B12.

| Colour model | Constants | Cal RMS (A/cm) | Held-out RMS (A/cm) |
|---|---|---|---|
| Linear: A/cm = k*C | k = 1.045 | 0.152 | 0.288 |
| Camera ceiling: A = -log10(10^(-k*C*L) + 10^(-Amax)), reported per cm | k = 1.543, Amax = 3.40 | 0.106 | 0.105 |

Held-out (ceiling model): B10 +13%, B11 -3%, B12 +75%.
End temperature: heat-loss x 0.75 gives RMS 2.3 C (cal), 1.6 C (held out).

Caveats: most readings have A > 3 (camera ceiling), bag mass not logged (3.125 g assumed),
blank = cup of water (A = 0); the empty cup (A = 2.17) is an extra sample, not the blank, samples were undiluted tea photographed in cups (no x4 dilution), which is why A saturates. B04 and B12 are outliers.

Run: `python run_cfd_heatscan.py B01 0.75` (one brew), `python fit_absorbance_per_cm.py`.
