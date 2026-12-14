# Tea surrogate

A physics-based simulator of black tea strength, for building a machine-learning surrogate (emulator) in a "machine learning in the physical world" course. It also includes an Arduino spectrometer and an experiment plan for measuring real tea to refit the simulator.

## What's here

| Folder | Contents |
|---|---|
| `tea_cfd_calibrated/` | **Calibrated mug CFD (start here).** Self-contained: the CFD calibrated to our 14 Dec brew log, output in absorbance per cm. `run_cfd.py` runs one brew; `sample_outputs.py` generates random samples to CSV (one 3.125 g bag; water, temperature, time random). See its README. |
| `simulator/tea_sim.py` | **Lab simulator.** Loose leaf, stirred, water held at temperature. Inputs: tea-to-water ratio (g/L), temperature (°C), steep time (min). Output: polyphenol strength (mg GAE/mL). numpy only; 100,000 runs in ~5 ms. |
| `simulator/teabag_mug_sim.py` | **Tea bag in a mug simulator.** Same inputs and output, but the water cools freely (heats the mug, loses heat through the wall and by evaporation) and the bag slows extraction. 100,000 runs in ~1 s. |
| `simulator/diffusion_sim.py` | **Diffusion simulator.** Fick's law solved by finite differences inside leaf particles (9 size classes, surface film, finite cup). Most accurate on held-out data (0.5 %). `method="series"` gives a 100x faster analytic approximation (about 2.5 % lower), a ready-made low/high-fidelity pair. Same inputs and output as tea_sim.py. |
| `simulator/convection_sim.py` | **Convection–diffusion "CFD-lite" mug simulator.** 2D axisymmetric Navier–Stokes (vorticity–streamfunction, finite differences) with temperature- and tea-driven buoyancy, heat loss, and the tea bag as a porous region releasing tea via the diffusion model. ~3–10 s per run, so a genuinely expensive simulator. Effective mixing coefficient is assumed. |
| `simulator/lian_astill_cfd.py` | **Remake of the Lian & Astill (2002) Unilever tea-bag CFD** (originally run in the commercial FIDAP code; no code was published). Isothermal, 2D axisymmetric Navier–Stokes on a staggered grid with pressure projection, Darcy–Brinkman porous bag, tea-solids buoyancy, molecular diffusion, first-order leaf release; 200 mL in a 56 mm beaker. Bag permeability is fitted to their static-bag experiment (RMS 0.15 absorbance). ~30 s per 4-minute brew. Plots: `docs/lian_astill_remake_*.png`. |
| `simulator/calibrate.py` | How the leaf parameters were fitted, and the held-out test (needs scipy). |
| `simulator/tea_brewing_explained.ipynb` | Explainer: tea chemistry, the polyphenol assay, colour and Beer–Lambert, diffusion maths, temperature, the simulator and its calibration, further reading. |
| `docs/` | PDF version of the explainer and plots (including the convection flow and tea plume). |
| `experiment/brew_plan_and_readings.csv` | Plan for 20 brews (4 temperatures × 4 water volumes + 4 repeats, random order) with a row per reading. **Fill this in** if you take readings by hand. |
| `spectrometer/` | Arduino + AS7341 light sensor, used two ways. **Cuvette photometer** (`photometer.py`, guide in `PHOTOMETER_GUIDE.md`): a blue LED through a 1 cm cuvette of diluted tea, absorbance at 445 nm written straight into the brew plan CSV. **In-mug mode** (`log_brew.py`): records a brew continuously from above the mug. |
| `research/tea-strength-papers.md` | The papers the model is built on. |

## Quick start

```bash
pip install -r requirements.txt
cd simulator
python tea_sim.py            # strength curve for a standard mug
python teabag_mug_sim.py     # tea bag in a cooling mug, with water temperature
python diffusion_sim.py      # Fick's-law diffusion, finite differences vs series
python convection_sim.py     # one convection-diffusion run (~5 s)
python lian_astill_cfd.py    # remake of the 2002 tea-bag CFD, static bag, 4 min (~30 s)
```

```python
from tea_sim import simulate, BOUNDS
from teabag_mug_sim import simulate_mug

simulate(ratio=10, temp=95, time=3)       # lab conditions
simulate_mug(ratio=8, temp=100, time=4)   # one 2 g bag in 250 mL, left in the mug

import diffusion_sim, convection_sim
diffusion_sim.simulate(10, 95, 3)                      # finite-difference diffusion
diffusion_sim.simulate(10, 95, 3, method="series")     # fast approximation
convection_sim.simulate_cfd(8, 100, 4)                 # 2D convection-diffusion, one run
convection_sim.simulate_brew(2.5, 250, 100, 4)         # same, inputs: tea g, water mL, temp C, time min
```

Both accept numpy arrays, so a whole design of experiments runs in one call. Suggested input ranges are in `BOUNDS`.

## Model and accuracy

- **Leaf chemistry:** two pools of polyphenols (fast from broken surface cells, slow from intact tissue), first-order release, Arrhenius temperature dependence of both rate and equilibrium yield, and a leaf–water mass balance for the tea-to-water ratio.
- **Calibrated** to Muzolf-Panek, Kaczmarek & Gliszczyńska-Świgło (2021), *J. Food Meas. Charact.* 15:1422, black tea, 20 g/L, 60–100 °C, 15 s–60 min. The raw tables were not accessible, so the target was the authors' published Arrhenius–Peleg fit of their measurements. Held-out 80 °C error vs that fit: 0.9 %. That fit is about 6 % from their measured data, so expect **about ±6–7 % in lab conditions**.
- **Diffusion simulator:** the same data fitted with Fick's law in leaf particles (size spread + surface film): 0.5 % held-out error, vs 0.9 % for the two-pool model and 5.9 % for plain single-size diffusion.
- **Tea bag barrier:** one number from Yadav et al. (2017), bags extract 0.74× as fast as loose leaf.
- **Convection simulator:** uses the calibrated diffusion leaf model; the flow, heat and mixing are physics with an assumed effective mixing coefficient. Tea mass is conserved exactly and results are grid-converged (finer grid changes strength by <0.1 %). It has no bag-paper barrier, so it extracts faster than teabag_mug_sim.py (0.31 vs 0.25 mg/mL at 4 min).
- **Not validated against measurements:** tea-to-water ratios other than 20 g/L, other teas, and the whole tea-bag-in-a-mug model (mug heat loss uses standard physics with typical mug properties). The experiment and spectrometer in this repo are there to test and refit exactly these.

## Measuring your own tea

1. Build the cuvette photometer (`spectrometer/PHOTOMETER_GUIDE.md`) or measure colour by hand.
2. Run the brews in `experiment/brew_plan_and_readings.csv`.
3. Refit the simulator parameters to your data, keeping a few brews back to test it.
4. Build the emulator on the refitted simulator.
