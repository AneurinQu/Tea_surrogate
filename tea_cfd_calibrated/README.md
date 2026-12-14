# Calibrated tea CFD

Axisymmetric convection-diffusion CFD of a tea bag in a cooling mug, calibrated to our
14-brew Yorkshire Tea log (14 Dec 2026). Output is **absorbance per cm at 445 nm**.

## Setup
```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Use
```python
from calibrated_cfd import brew
r = brew(tea_g=3.125, water_ml=250, temp=85, time=4)   # ~5-15 s
r["A_per_cm"], r["mg_per_mL"], r["T_end_C"]
brew(..., history=True)   # also strength and temperature every 15 s
```
Or edit and run `python run_example.py`.
Inputs: tea 1-6 g, water 150-400 mL, pour temp 60-100 C, time 0.5-10 min.

## Layout
- `calibrated_cfd.py` - the model you call (calibration constants at the top)
- `cfd/` - solver: `convection_sim.py` (CFD), plus `diffusion_sim.py` (leaf source),
  `teabag_mug_sim.py` (mug heat loss), `tea_sim.py` (leaf chemistry)
- `calibration/` - brew log, `fit_calibration.py` (refits K), `run_brew.py`
- `plots/` - main-effect slices, 3D response surfaces, contours; `sweep.py` reruns the grid,
  `make_plots.py` redraws; `response_grid.npz` is the 9 temps x 6 volumes x 39 times grid

## Calibration
| | value | fit | held out (B10-B12) |
|---|---|---|---|
| heat-loss scale | 0.75 | end temp RMS 2.3 C | 1.6 C |
| K (A/cm per mg/mL) | 1.543 | RMS 0.106 A/cm | 0.105 A/cm |

Camera readings saturate near A = 3.40 (undiluted tea, 4-9 cm path), so K was fitted with
`A = -log10(10^(-K C L) + 10^(-3.40))`; `calibrated_cfd.camera_A()` gives that reading.
Leave-one-out over all 14 brews: 0.135 A/cm (15% median). Repeat brews scatter 0.09 A/cm.
Bag mass assumed 3.125 g (not weighed).
