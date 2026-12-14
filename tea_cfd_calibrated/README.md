# Calibrated tea CFD

Axisymmetric convection-diffusion CFD of one Yorkshire Tea bag brewing in a cooling mug,
calibrated to our 14-brew log (14 Dec 2026). The main output is **tea strength as absorbance
per cm at 445 nm** (`A_per_cm`).

## 1. Setup (once)
```bash
cd tea_cfd_calibrated
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # numpy, scipy, matplotlib
```

## 2. Run one brew
Edit the four inputs at the top of `run_cfd.py`, then:
```bash
python run_cfd.py
```
```
strength      0.612 A/cm   (0.397 mg/mL)
camera, 7 cm  0.478 A/cm  (what our phone method would read)
tea temp end  69.5 C
```
From your own code:
```python
from tea_cfd import brew
r = brew(tea_g=3.125, water_ml=250, temp=85, time=4)
r["A_per_cm"], r["mg_per_mL"], r["T_end_C"]
brew(3.125, 250, 85, 10, history=True)   # adds t_min, A_per_cm_t, T_C_t every 15 s
```
Valid inputs: water 150-400 mL, pour temperature 60-100 C, time 0.5-10 min.
One run takes about 2-20 s (longer for long brew times).

## 3. Generate samples (e.g. GP training data)
```bash
python sample_outputs.py                                         # 100 samples, seed 0 -> temp file
python sample_outputs.py --out outputs/my_samples.csv            # save in the project
python sample_outputs.py -n 200 --seed 3 --out outputs/gp_train.csv
```
| flag | meaning | default |
|---|---|---|
| `-n` | number of samples | 100 |
| `--seed` | random seed (same seed = same inputs) | 0 |
| `--out` | CSV path | a new temporary file (path is printed) |
| `--workers` | parallel runs | all CPU cores |

- **Tea is fixed at one bag, 3.125 g** (`TEA_G` in `sample_outputs.py`). We only ever use one bag.
- Water, temperature and time are drawn **uniformly at random** from `RANGES` at the top of
  `sample_outputs.py` (default water 150-300 mL, 70-100 C, 1-8 min, matching our brew log).
- It prints each run as it finishes and writes the CSV row by row.
- 100 samples take about 3-4 minutes on 4 cores.

CSV columns:
| column | meaning |
|---|---|
| `tea_g`, `water_ml`, `temp_C`, `time_min` | inputs |
| `A_per_cm` | **strength, absorbance per cm - model this one** |
| `strength_mg_per_mL` | same strength as polyphenol concentration (A_per_cm = 1.543 x this) |
| `A_per_cm_camera_7cm` | what the phone-camera method would read through 7 cm (saturates) |
| `T_end_C` | mean tea temperature at the end |
| `run_s` | seconds the run took |

`outputs/cfd_samples_100_seed0.csv` is an example set (100 samples, seed 0).

## Layout
- `run_cfd.py`, `sample_outputs.py` - the two scripts you run
- `tea_cfd/` - the model. `__init__.py` holds the calibration constants and `brew()`;
  `convection_sim.py` is the CFD solver (stream function-vorticity, van Leer transport),
  using `diffusion_sim.py` (leaf extraction), `teabag_mug_sim.py` (mug heat loss), `tea_sim.py` (chemistry)
- `calibration/` - brew log as Python (`brew_data.py`), `fit_calibration.py` (refits K),
  `run_brew.py` (CFD for one logged brew), `sweep.py` + `make_plots.py` (figures); stored runs in `calibration/data/`
- `figures/` - main-effect slices, 3D response surfaces, contour plots
- `data/Tea_brew_log.xlsx` - the raw measurements

## Calibration
| | value | fitted brews | held out (B10-B12) |
|---|---|---|---|
| mug heat-loss scale | 0.75 | end temp RMS 2.3 C | 1.6 C |
| K (A/cm per mg/mL) | 1.543 | RMS 0.106 A/cm | 0.105 A/cm |

Our camera readings saturate near A = 3.40 (undiluted tea, 4-9 cm path), so K was fitted with
`A = -log10(10^(-K C L) + 10^(-3.40))`. Leave-one-out over all 14 brews: 0.135 A/cm (15% median);
repeat brews scatter by 0.09 A/cm, so the model is close to the measurement noise.
Bag mass was not weighed; 3.125 g assumed.
