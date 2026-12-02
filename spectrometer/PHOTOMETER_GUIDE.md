# Tea photometer: checklist and step-by-step guide

You are building a **single-wavelength photometer**: a blue LED shines through a 1 cm cuvette of diluted tea onto your AS7341 sensor. It measures absorbance at about 445 nm, which by the Beer–Lambert law is proportional to the concentration of the brown tea pigments, and so to the total polyphenols the simulators output. It is the same idea as your friend's Raspberry Pi photometer (LED, cuvette, photodiode), with the AS7341 as the detector and a blue LED instead of their 620 nm red one, because tea absorbs blue light and the blue dye in their lab absorbs red.

Cost: about £20 on top of the Arduino and AS7341 you already have.

---

## Master checklist

**Buy**
- [ ] 5 mm blue LED, 450–470 nm (a "royal blue 450 nm" LED is ideal), water-clear lens
- [ ] 220 Ω resistor (and a breadboard and jumper wires if you don't have them)
- [ ] Disposable polystyrene cuvettes, 10 mm path, 4.5 mL, pack of 100
- [ ] Caps for the cuvettes, or a roll of Parafilm
- [ ] Plastic syringes: two 1 mL and two 5 mL (oral or Luer syringes)
- [ ] Black foam board (or thick black card), hot glue, black electrical tape
- [ ] A small cardboard box to cover the holder
- [ ] Optional: a 0.01 g jewellery scale (about £10) to weigh tea bags and check dilutions

**Build (one evening)**
- [ ] Make the cuvette holder with the LED and sensor facing each other through 3 mm holes
- [ ] Wire the sensor (as before) and the LED to pin D3
- [ ] Upload the updated sketch and run `photometer.py live`
- [ ] Set the gain so a water cuvette reads 10,000–30,000 counts at 445 nm

**Linearity check (one session, about 30 minutes)**
- [ ] Brew one strong cup, make 6 dilutions, run `photometer.py linearity`
- [ ] Note the tea fraction and `--a-max` it recommends

**Every brew (about 25 minutes each, 20 brews)**
- [ ] Prefill and label 11 cuvettes with dilution water, plus 1 blank
- [ ] Brew, taking a sample at each planned time into its cuvette
- [ ] Measure all 12 cuvettes with `photometer.py measure --brew Bxx`
- [ ] Write the start temperature, tea mass and any notes into the CSV

**After all brews**
- [ ] Check the 4 repeat brews agree (that is your measurement noise)
- [ ] Fit `colour_reading = k × simulated polyphenols` and refit the simulator

---

## 1. Parts

| Part | Why | Approx. cost |
|---|---|---|
| Arduino Uno/Nano + Adafruit AS7341 | you already have them; the AS7341's 445 nm channel is the detector | £0 |
| 5 mm blue LED, 450–470 nm | light source; tea absorbs strongly here, so it is sensitive | £1–3 |
| 220 Ω resistor | limits the LED to about 9 mA from a 5 V pin | pennies |
| 100 × PS cuvettes, 10 mm, 4.5 mL | fixed 1 cm path length; rinse and reuse them | £6–10 |
| Cuvette caps or Parafilm | so you can invert to mix | £3–5 |
| 1 mL and 5 mL syringes | accurate tea and water volumes | £3–5 |
| Black foam board, hot glue, black tape, small box | holder and light-tight cover | £5 |

You don't need a spectrophotometer. Beer–Lambert needs one wavelength, and the AS7341 still gives you 415, 445 and 480 nm for free, which is a useful check on the pigment mix.

## 2. Build the holder

The holder keeps the LED, cuvette and sensor in a straight line and in the same place every time. That matters more than anything else.

1. **Base:** cut a piece of foam board about 60 × 40 mm.
2. **Walls:** cut two pieces about 40 × 30 mm. Glue them upright on the base, parallel, with a gap that a cuvette slides into snugly. Use a cuvette wrapped in one layer of paper as the spacer while the glue sets, then remove the paper. Glue short end pieces to close the slot on both sides, so the cuvette always sits in the same spot.
3. **Light holes:** 15 mm above the base, push a skewer straight through both walls at once so the holes line up. Open them to about 3 mm. The small hole acts as an aperture and cuts stray light.
4. **LED:** push the LED into the hole on one wall from the outside, pointing straight through, and hot-glue it. Wrap black tape round the back of it so no light leaks round the sides.
5. **Sensor:** on the opposite wall, tape the AS7341 board flat against the outside, with the small sensor chip centred over the hole. The board's own white LED is not used in this mode.
6. **Cover:** a small box, painted or lined black, that goes over the holder with a notch for the cables. Use it for every reading.
7. **Mark** an arrow on the holder and on the top of each cuvette so the clear faces always point along the beam in the same direction.

If you can 3D-print, search Printables or Thingiverse for "cuvette holder LED" and pick one with a 12.5 mm square slot and a 3–5 mm light channel on opposite sides.

## 3. Wiring

| From | To |
|---|---|
| AS7341 VIN | Arduino 5V |
| AS7341 GND | Arduino GND |
| AS7341 SDA | Arduino A4 |
| AS7341 SCL | Arduino A5 |
| Arduino D3 | 220 Ω resistor → LED **long** leg (anode) |
| LED **short** leg (cathode) | Arduino GND |

## 4. Software and first test

1. Arduino IDE: install **Adafruit AS7341** from the Library Manager if you haven't. Upload `tea_spectrometer/tea_spectrometer.ino`. It now uses the D3 LED by default; `log_brew.py` switches it back to the onboard LED for the old in-mug mode, so you never need to re-upload.
2. Close the Serial Monitor. On the computer: `pip install pyserial numpy matplotlib`, then `python log_brew.py --list` to find the port.
3. Put a cuvette of water in, cover it, and run:
   ```
   python photometer.py --port /dev/tty.usbmodemXXXX live
   ```
   The 445 nm number should be well above the "room light" number. Lift the cover and check that the room light number barely changes. If it jumps, tape up the leaks.
4. **Gain:** aim for 10,000–30,000 counts at 445 nm with water. If it says SATURATED or is above 32,000, stop with Ctrl-C and rerun with `--gain-steps -1`. If it is below 5,000, try `--gain-steps 1` (or 2). Write the value down and use the same `--gain-steps` in every command from now on.

## 5. Linearity check (do this once, before the real brews)

Beer–Lambert is only a straight line up to a certain absorbance; above it, stray light and the LED's spread of colours bend the curve down. This run finds that limit and tells you how much to dilute.

1. Make the **strongest** brew in your plan: 1 bag, 150 mL of just-boiled water, 10 minutes, bag left in, not squeezed. Take the bag out and let it cool to room temperature.
2. Use the same water for everything (see tips below). Fill the blank cuvette with 4 mL of water.
3. Fill six cuvettes, 4 mL total each, with a syringe:

   | Tea fraction | Tea | Water |
   |---|---|---|
   | 0.0625 | 0.25 mL | 3.75 mL |
   | 0.125 | 0.5 mL | 3.5 mL |
   | 0.25 | 1 mL | 3 mL |
   | 0.5 | 2 mL | 2 mL |
   | 0.75 | 3 mL | 1 mL |
   | 1 | 4 mL | 0 mL |

4. Cap, invert three times, and run:
   ```
   python photometer.py --port PORT linearity
   ```
   It asks for the blank, then each cuvette. It fits a straight line through the weakest points and shows how far each stronger one bends away.
5. It ends with a line like `measure --brew Bxx --tea-fraction 0.25 --a-max 1.30`. **Use that tea fraction for every sample**, and copy the command. It is set so your strongest brew stays on the straight part with a 20 % margin. Expect a usable limit of about A = 1 to 1.5 with this kind of sensor.
6. Keep `data/linearity.png` for your report: it is your Beer–Lambert evidence.

## 6. Each brew

The trick is that **taking a sample stops its brewing**: once a millilitre of tea is out of the mug and diluted, it no longer changes. So you sample at the right times, and measure all the cuvettes calmly afterwards.

**Before you start (5 minutes)**
1. Look up the brew in `experiment/brew_plan_and_readings.csv` (go in `run_order`). Note its water volume and target temperature.
2. Label 11 cuvettes with the brew ID and times: 0.5, 1, 2 … 10 min. Fill each with the dilution water for your tea fraction (3 mL for 0.25). Fill the blank with 4 mL.
3. Weigh the tea bag if you have a 0.01 g scale (`tea_mass_g`). Put the mug on the table where it always goes.

**Brew (10 minutes)**
4. Heat the water. Check it with the thermometer and pour the planned volume when it reaches the target temperature. Write the actual temperature in `actual_start_temp_C`.
5. Drop the bag in and start a stopwatch at the same moment. No milk, no sugar, no stirring, and don't squeeze or move the bag.
6. A few seconds before each time point, slide the 1 mL syringe in **halfway down, halfway between the bag and the mug wall**, the same spot every time. Draw slowly so you don't stir it. At the time point, squirt it into that time's cuvette, cap it, invert three times. If you have a probe thermometer in the mug, note the water temperature in `water_temp_C`.
7. At 0.5 and 1 minute this is quick; practise once with water first.

**Measure (about 5 minutes, within 30 minutes of brewing)**
8. Run the command from the linearity check, for example:
   ```
   python photometer.py --port PORT measure --brew B07 --tea-fraction 0.25 --a-max 1.30
   ```
9. Insert the blank, then each cuvette in the order asked. Wipe the outside first, hold cuvettes by the frosted sides, same orientation every time, and tap out any bubbles. Each reading takes about 4 seconds. `s` skips a time, `q` stops.
10. At the end, put the blank back in. That checks the LED didn't drift during the session.
11. The results go straight into the plan CSV: `tea_fraction`, `A415`, `A445`, `A480` (what the cuvette read) and `colour_reading` (A445 divided by the tea fraction, i.e. the absorbance of the undiluted tea per cm). Every reading is also logged in full in `data/cuvettes.csv`.
12. If a cuvette warns it is above `--a-max`, make a more dilute one from the same mug sample if you still can, or note it in `notes`.
13. Rinse the cuvettes with water, shake dry, and reuse them. Throw away scratched ones.

**Optional extra:** at 10 minutes, after the planned sample, stir the mug well and take one more sample. When the tool asks "Extra cuvette?", type `10-stirred`. The difference shows how uneven the tea is in the mug, which is a good check on the convection simulator.

## 7. Tips that make the data much better

- **Use the same water for everything.** Hard tap water changes tea colour a lot (it lowers it and makes a scum). Use one water source for the brews, the dilutions and the blank: the same bottled water, or filtered water. Boil a kettle at the start and let a jug cool for dilution water.
- **Same everything:** mug, spot on the table, sampling spot, cuvette orientation, cover on, gain.
- **Measure within 30 minutes.** Tea slowly darkens as it oxidises, and strong tea goes cloudy when cold ("tea cream"). Dilution makes this small; prompt measuring makes it negligible.
- **Sampling removes tea.** 11 × 1 mL out of 150–300 mL is 4–7 %. It is small, but write the tea fraction in your report so it can be accounted for.
- **The 4 repeat brews** (marked `repeat` in the plan) tell you your total noise from bag-to-bag variation, sampling and the photometer. Use them for the GP's noise level.

## 8. How the reading links to the simulators

The photometer measures light in, light out:

**A = log₁₀(I₀ / I)**

I₀ is the blank (water), I is the tea cuvette, both LED-on minus LED-off so room light cancels. Beer–Lambert says

**A = ε · l · c**

with path l = 1 cm, c the concentration of the coloured compounds in the cuvette, and ε how strongly they absorb at 445 nm. Dividing by the tea fraction f undoes the dilution:

**colour_reading = A / f = ε · l · c_colour**

The colour comes from theaflavins and thearubigins, which are a roughly fixed share φ of the total polyphenols C_TP that the simulators output (mg GAE/mL). So

**colour_reading ≈ k · C_TP,  with k = ε · l · φ**

To compare with a simulator, predict `k × simulate_mug(...)` and fit k by least squares together with the other parameters you refit.

Two things to be careful about in the analysis:

- **k and the simulator's equilibrium yield can't both be fitted from colour alone.** Doubling one and halving the other gives identical predictions. Keep the yield fixed from the literature (Muzolf-Panek 2021) and fit k with the rate, bag and cooling parameters. If you want k in absolute units, your chemistry friend could run a Folin–Ciocalteu assay (the standard polyphenol test, read at 765 nm) on three to five of your samples.
- **φ is not perfectly constant.** Colourless compounds like caffeine and catechins come out a bit earlier than the brown pigments, and temperature affects them differently. If the fit residuals trend with time or temperature, that's the reason, and it's a nice point for your report. The ratios A415/A445 and A480/A445 tell you whether the pigment mix is changing.

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `AS7341 not found` | Check SDA/SCL wiring; try the STEMMA QT cable |
| 445 nm counts barely change when the LED is pulled out | LED in backwards (long leg to the resistor), or not lined up with the hole |
| Readings jump when you move or the lights change | Light leak: tape it up and always use the cover |
| Water blank reads different values each time you reinsert it | The cuvette isn't seating the same way: make the slot snugger and keep the orientation mark |
| Blank drift above 0.01 at the end of a session | The LED warms up: run `live` for 5 minutes before starting |
| Noise above about 0.005 | Bubbles, fingerprints or a scratched cuvette |
| Strong samples above `--a-max` | Lower the tea fraction for all brews and redo the linearity check with the new one |
