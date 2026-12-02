# Tea photometer: checklist and step-by-step guide

You are building a **single-wavelength photometer**: a blue LED shines through a 1 cm cuvette of diluted tea onto your AS7341 sensor. It measures absorbance at about 445 nm, which by the Beer–Lambert law is proportional to the concentration of the brown tea pigments, and so to the total polyphenols the simulators output. It is the same idea as your friend's Raspberry Pi photometer (LED, cuvette, photodiode), with the AS7341 as the detector and a blue LED instead of their 620 nm red one, because tea absorbs blue light and the blue dye in their lab absorbs red.

Cost: about £60 for everything, or about £70 with the optional scale. Every part below has a UK shop link (prices checked on 2 December 2026).

---

## Master checklist

**Buy** (links and prices in section 1)
- [ ] Arduino Uno (or a compatible DFRduino Uno) and a USB-A to USB-B cable
- [ ] Adafruit AS7341 colour sensor and a STEMMA QT to jumper-wire cable
- [ ] 5 mm blue LEDs, about 465 nm, clear lens
- [ ] 220 Ω resistors
- [ ] Half-size breadboard and jumper wires
- [ ] Plastic cuvettes, 10 mm path, 4.5 mL, pack of 100
- [ ] Oral syringes: two 1 mL and two 5 mL
- [ ] Black foam board (5 mm), hot glue, black electrical tape, a small cardboard box
- [ ] Optional: a 0.01 g pocket scale to weigh tea bags and check dilutions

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

Prices were checked on 2 December 2026 and include VAT unless marked. The Pi Hut can supply all the electronics in one order (free UK delivery over a set spend). Small stock levels change quickly, so there is a backup for anything that was sold out.

| Part | Why | Where to buy | Price |
|---|---|---|---|
| Arduino board | runs the sensor and LED, talks to your laptop over USB | [DFRduino Uno R3, The Pi Hut](https://thepihut.com/products/dfrduino-uno-r3-arduino-compatible) (Arduino-compatible, works the same). Or the official [Arduino Uno Rev3, The Pi Hut](https://thepihut.com/products/arduino-uno-rev-3) for £24.50 | £12.40 |
| USB-A to USB-B cable | the Uno's USB lead isn't included. Use a USB-C adapter if your laptop has no USB-A | [USB-A to USB-B Cable, The Pi Hut](https://thepihut.com/products/usb-to-b-usb-cable) | £2.50 |
| Adafruit AS7341 sensor | the detector; its 445 nm channel reads the blue light | [AS7341 breakout, The Pi Hut](https://thepihut.com/products/adafruit-as7341-10-channel-light-color-sensor-breakout). Also at [Pimoroni](https://shop.pimoroni.com/products/adafruit-as7341-10-channel-light-color-sensor-breakout-stemma-qt-qwiic) | £18.40 |
| STEMMA QT to male jumper cable | plugs into the sensor without soldering | [The Pi Hut](https://thepihut.com/products/stemma-qt-qwiic-jst-sh-4-pin-to-premium-male-headers-cable) (sold out when checked). Backup: [Seeed Qwiic/STEMMA QT to male/female jumper set, Cool Components](https://coolcomponents.co.uk/products/grove-qwiic-stemma-qt-interface-to-male-female-jumper-cables). Or solder the header pins that come with the sensor | £1 |
| Blue LED, 5 mm, 465 nm, clear lens | the light source; tea absorbs blue strongly | [Ultra Bright LED 5mm Blue, 10 pack, The Pi Hut](https://thepihut.com/products/ultra-bright-led-5mm-blue-10-pack). Backup: [Adafruit Super Bright Blue 25 pack](https://thepihut.com/products/super-bright-blue-5mm-led-25-pack) (also 465 nm, £7.40) | £1.50 |
| 220 Ω resistors | limit the LED current to about 9 mA | [Resistor Packs, choose "50x 220 Ω", The Pi Hut](https://thepihut.com/products/resistor-packs) | £1 |
| Half-size breadboard + jumper wires | to connect everything without soldering | [Half Size Breadboard + 78 jumper wires, The Pi Hut](https://thepihut.com/products/adafruit-half-size-breadboard-78-piece-22awg-jumper-wire-bundle) | £9.60 |
| Plastic cuvettes, 10 mm path, 4.5 mL, 100 pack | the fixed 1 cm path; rinse and reuse them | [Plastic Cuvettes, pack of 100, Philip Harris](https://www.philipharris.co.uk/product/lab-equipment/measuring-equipment/colorimeters/plastic-cuvettes-pack-of-100/b8a60069) or the same item at [Hope Education](https://www.hope-education.co.uk/product/science/lab-equipment/measuring-equipment/plastic-cuvettes-pack-of-100/he1007181) (price shown at checkout; typically under £15). Your chemistry friend's lab may also spare some | ~£10–15 |
| Oral syringes, 1 mL and 5 mL | measure tea and water accurately; also used to mix in the cuvette | [1 mL, Medisave](https://medisave.co.uk/oral-syringe-1ml.html) (£0.23 each) and [5 mL, Medisave](https://www.medisave.co.uk/oral-syringe-5ml.html) (£0.47 each). Buy 3 of each. Any pharmacy also sells them | ~£2 |
| Black foam board, 5 mm, A4 | the cuvette holder | [Cathedral black foamboard A4, 5 pack, Rapid Online](https://www.rapidonline.com/cathedral-products-fbbka45-foamboard-black-5mm-a4-210-x-297mm-5pk-52-4665) (£2.54) or [West Design A4 5 pack, Hobbycraft](https://www.hobbycraft.co.uk/west-design-black-foam-board-a4-5-pack/574238-1000) (£9) | £2.54 |
| Hot glue, black electrical tape, small cardboard box | assembly and light-tight cover | any hardware shop or supermarket; you may have them | £0–5 |
| Optional: 0.01 g pocket scale | weigh each tea bag; check dilutions by mass | [Mercury pocket scales 300 g / 0.01 g, CPC Farnell](https://cpc.farnell.com/unbranded/in06019/pocket-scales-300g-0-01g/dp/IN06019) (£8.59 ex VAT) | ~£10 |

You don't need a spectrophotometer. Beer–Lambert needs one wavelength, and the AS7341 still gives you 415, 445 and 480 nm for free, which is a useful check on the pigment mix. The cuvettes may be polystyrene or acrylic (PMMA); both are clear at 445 nm. Put the water in first so hot tea is diluted straight away and never softens the plastic.

You also need the free [Arduino IDE](https://www.arduino.cc/en/software) and Python 3 on your laptop.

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

1. Install the [Arduino IDE](https://www.arduino.cc/en/software). In **Tools → Board** pick **Arduino Uno** (also for the DFRduino). In the Library Manager install **Adafruit AS7341** (it adds Adafruit BusIO). Upload `tea_spectrometer/tea_spectrometer.ino`. It now uses the D3 LED by default; `log_brew.py` switches it back to the onboard LED for the old in-mug mode, so you never need to re-upload.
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

4. Mix each one by drawing it up and down in the syringe twice, then run:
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
6. A few seconds before each time point, slide the 1 mL syringe in **halfway down, halfway between the bag and the mug wall**, the same spot every time. Draw slowly so you don't stir it. At the time point, squirt it into that time's cuvette and mix by drawing it up and down twice with a clean syringe (or cover with cling film and invert). If you have a probe thermometer in the mug, note the water temperature in `water_temp_C`.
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
