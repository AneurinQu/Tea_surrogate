# Arduino tea photometer / spectrometer

One Arduino + AS7341 sensor, two ways to use it. The same sketch does both; the Python scripts switch the light source.

| Mode | Script | How | Use it for |
|---|---|---|---|
| **Cuvette photometer (recommended)** | `photometer.py` | A blue ~450 nm LED on pin D3 shines through a 1 cm cuvette of diluted tea onto the sensor | Your main measurements: a clean Beer–Lambert absorbance at 445 nm, written straight into the brew plan CSV |
| In-mug spectrometer | `log_brew.py` | The sensor's own white LED looks down into the mug | Continuous curves while a brew happens; the light path is not well defined, so it is semi-quantitative |

**For the cuvette photometer, follow [PHOTOMETER_GUIDE.md](PHOTOMETER_GUIDE.md)**: checklist, parts, building the holder, the linearity check, the routine for each brew, and how the reading links to the simulators.

The rest of this page describes the in-mug mode.

## Parts (about £35 if you need everything)

| Part | Notes |
|---|---|
| Arduino Uno or Nano | any 5 V or 3.3 V board with I2C |
| Adafruit AS7341 10-channel light/colour sensor breakout (product 4698) | has its own white LED, which this build uses |
| STEMMA QT to male jumper cable (or 4 jumper wires) | |
| USB cable | for power and data |
| Plain white mug | white inside, so the bottom reflects light back up |
| Black card or a toilet-roll tube painted black | a hood to keep room light out |
| Clamp, retort stand or cardboard bridge | holds the sensor 3 to 5 cm above the tea, pointing down |
| Kitchen thermometer | for the water temperature |

## Wiring

| AS7341 | Arduino Uno/Nano |
|---|---|
| VIN | 5V |
| GND | GND |
| SDA | A4 |
| SCL | A5 |

## Software

1. Arduino IDE: **Library Manager**, install **Adafruit AS7341** (it adds Adafruit BusIO).
2. Open `tea_spectrometer/tea_spectrometer.ino`, upload it, open the Serial Monitor at 115200 baud. You should see `# tea_spectrometer ready` followed by lines of numbers. **Close the Serial Monitor** before logging.
3. On the computer: `pip install pyserial numpy`, then `python log_brew.py --list` to find the port.

## Running a brew

```
python log_brew.py --port /dev/tty.usbmodemXXXX --brew B01 --volume 250 --temp 100 --minutes 10
```

1. Pour the water into the mug, put it under the sensor, press Enter. It records a 15 s **reference** of clear water.
2. Drop the bag in (string tied to the handle so the bag hangs at the side, out of the beam) and press Enter at the same moment.
3. It logs for 10 minutes and saves `data/B01.csv` plus `data/B01_meta.json`.

Use the brew IDs, volumes and temperatures from `../experiment/brew_plan_and_readings.csv`.

## Getting good data

- **Gain:** the script warns if the reference is saturated (too bright) or weak. Fix it with `--gain-steps -1` or `--gain-steps 1` and redo the reference.
- **Keep everything fixed** between brews: sensor height, mug position, room lighting, hood.
- **Steam:** if the readings drift or jump, steam is fogging the sensor. Raise it a little or tilt it 10 to 15 degrees.
- **Which bands to trust:** blue bands (415 to 480 nm) will saturate in strong tea within a minute or two. Green to red (555 to 680 nm) should stay usable. That is fine: the fit uses whichever bands are in range.
- **Don't stir** (or always stir the same way), and write it in `--notes`.
- Run the **4 repeat brews** to measure your noise.

## What the numbers mean

For each band, absorbance A = -log10(I / I_ref), where I is LED-on minus LED-off (room light removed) and I_ref is the same for clear water. By the Beer-Lambert law A is proportional to tea concentration times the light path (about twice the liquid depth). That is what gets fitted to the simulator.
