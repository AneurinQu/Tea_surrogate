# Papers for a tea-strength simulator (ranked shortlist)

Searched 2026-12-01. "Strength" in this literature = concentration of extracted solutes (total polyphenols as gallic acid equivalents, theaflavins, caffeine) or UV absorbance.

| # | Paper | What it models | Inputs → outputs | Access | Ease in Python |
|---|---|---|---|---|---|
| 1 | Farakte, Yadav, Joshi, Patwardhan, Singh (2016) "Role of particle size in tea infusion process", Int J Food Eng 12(1):1–16. [doi:10.1515/ijfe-2015-0213](https://doi.org/10.1515/ijfe-2015-0213) | First-order kinetics plus a spherical-granule diffusion–dissolution model (analytic sinh solution). Arrhenius fits. | particle size (0.33–1.99 mm), T (60/80 °C), time, 2 g/100 mL → polyphenol conc. (GAE%), k_obs, E_a, D_e | Paywalled (abstract free) | Easy. k = 0.24–0.69 min⁻¹, E_a 3–24 kJ/mol, D_e = 2.2e-10 (60 °C) / 4.3e-10 (80 °C) m²/s |
| 2 | Farakte et al. (2017) "Modeling of tea infusion kinetics incorporating swelling kinetics", Int J Food Eng. [doi:10.1515/ijfe-2016-0206](https://doi.org/10.1515/ijfe-2016-0206) | Transient Fick diffusion in a swelling sphere, Crank–Nicolson | granule size, swelling (λ, φ), K, c_s0 → conc. vs time | Paywalled | Medium. D = 3.33e-10 m²/s. Natural high-fidelity model |
| 3 | Spiro & Siddique (1981) J Sci Food Agric; Spiro & Jago (1982) [J Chem Soc Faraday Trans 1, 78:295](https://pubs.rsc.org/en/content/articlelanding/1982/f1/f19827800295); Siddique (1980) [Imperial MPhil thesis, free](https://core.ac.uk/download/77014725.pdf) | The foundational mechanism: equilibrium partition plus first-order release, ln[c∞/(c∞−c)] = k t, with c∞ = K·x0·W/(W + K·V) | T, leaf mass W, water volume V, tea grade → theaflavins, thearubigins, caffeine | Thesis free (OCR scan) | Very easy. Gives the leaf/water ratio dependence. Some values (k ≈ 0.10–0.15 min⁻¹ for theaflavins at 80–94 °C) |
| 4 | Muzolf-Panek, Kaczmarek, Gliszczyńska-Świgło (2021) "A predictive approach to the antioxidant capacity assessment of green and black tea infusions", J Food Meas Charact 15:1422. [doi:10.1007/s11694-020-00727-3](https://link.springer.com/article/10.1007/s11694-020-00727-3) | First-order (Spiro) and Peleg models with Arrhenius k(T); also MARS/ANN | T (60–100 °C), time (0.25–60 min), green vs black → total polyphenols, antioxidant activity | Open access | Very easy. E_a ≈ 14 (green) / 18.5 (black) kJ/mol; TPC at 60 min, 100 °C: 78 / 56 mg GAE/g. Good for calibrating T-dependence |
| 5 | Yadav, Joshi, Patwardhan, Singh (2017) "Swelling and infusion of tea in tea bags", J Food Sci Technol 54:2474. [PMC5502043](https://pmc.ncbi.nlm.nih.gov/articles/PMC5502043) | First-order infusion + Weibull swelling; tea bag vs loose; dipping rate | bag shape, loading, dipping rate, size, T → k_obs, swelling | Open access | Easy. Adds a "tea bag vs loose" input (bag k ≈ 0.18–0.33 vs loose 0.24–0.45 min⁻¹) |
| 6 | Jaganyi & Price (1999) Food Chem; Jaganyi & Mdletshe (2000) "Kinetics of tea infusion Part 2: effect of tea-bag material" ; Jaganyi & Ndlovu (2001) Part 3: bag size and shape | Caffeine first-order kinetics, Arrhenius, bag material/shape | T, bag type → caffeine | Paywalled, not read | Easy, if you can get the PDFs via your library |
| 7 | Wheeler (1998) rooibos MSc thesis, [UKZN, free](https://researchspace.ukzn.ac.za/bitstreams/fec2f96e-0f1c-4126-8dff-b3af1d8a6bf8/download) | Series-resistance model: intra-leaf diffusion, interface, Nernst layer. Limit k ≈ 2D/d² for leaf half-thickness d; Stokes–Einstein D(T) | leaf thickness, T, stirring → k_obs | Free | Good physics for linking k to leaf size, viscosity and stirring. Rooibos, not black tea |

Skipped: Cogent Food & Agric 2016 (doi:10.1080/23311932.2015.1137157), purely empirical curve fits.

## Suggested simulator (built from 1, 3, 4, 5)
- Inputs: water T, steep time, leaf mass / water volume, particle radius, tea type, bag vs loose, (stirring).
- Low fidelity: c(t) = c∞(W,V,K)·(1 − exp(−k t)), with k(T,R) = k_ref·exp(−E_a/R (1/T − 1/T_ref))·(R_ref/R)².
- High fidelity: Fick diffusion in a sphere (optionally swelling) with D(T) via Arrhenius or Stokes–Einstein, coupled to a well-mixed cup, solved by method of lines (scipy solve_ivp).
- Output "strength": polyphenol concentration (mg GAE/mL) or absorbance via Beer–Lambert.

## Gaps
Milk and water hardness were not covered by these papers. They would need a separate search (Spiro & Price studied salts/hardness, not checked here) or a simple assumed term.
