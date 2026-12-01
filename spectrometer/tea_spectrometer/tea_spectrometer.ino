/*
  Tea spectrometer: Arduino + Adafruit AS7341 11-channel spectral sensor.

  Every sample it reads all channels twice:
    1. with the sensor's white LED ON  (light reflected back through the tea)
    2. with the LED OFF                (room light only, subtracted later)
  and prints one CSV line over USB serial:
    ms,on_F1..on_F8,on_clear,on_nir,off_F1..off_F8,off_clear,off_nir

  Bands (nm): F1 415, F2 445, F3 480, F4 515, F5 555, F6 590, F7 630, F8 680.

  Libraries: install "Adafruit AS7341" from the Arduino Library Manager
  (it pulls in Adafruit BusIO).

  Wiring (Arduino Uno / Nano):  sensor VIN -> 5V, GND -> GND,
                                SDA -> A4, SCL -> A5
  (or use the STEMMA QT connector with a STEMMA-QT-to-jumper cable).

  Serial commands (send a single character, e.g. from log_brew.py):
    '+' / '-'  raise / lower gain one step      'l' LED current up, 'k' down
    's' pause streaming, 'r' resume
*/
#include <Adafruit_AS7341.h>

Adafruit_AS7341 as7341;

// Integration time = (ATIME + 1) * (ASTEP + 1) * 2.78 us  ->  100 ms here;
// full-scale reading = (ATIME + 1) * (ASTEP + 1) = 36000 counts
const uint8_t  ATIME = 29;
const uint16_t ASTEP = 1199;
int gainIndex = 7;                          // 0..10 = 0.5x .. 512x; 7 = 64x
const as7341_gain_t GAINS[] = {AS7341_GAIN_0_5X, AS7341_GAIN_1X, AS7341_GAIN_2X,
  AS7341_GAIN_4X, AS7341_GAIN_8X, AS7341_GAIN_16X, AS7341_GAIN_32X,
  AS7341_GAIN_64X, AS7341_GAIN_128X, AS7341_GAIN_256X, AS7341_GAIN_512X};
const float GAIN_X[] = {0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512};
int ledmA = 10;                             // onboard LED current, 4..100 mA (stay low: it gets hot)
bool streaming = true;

// readAllChannels() fills 12 values; these are the useful ones in band order
const uint8_t IDX[] = {0, 1, 2, 3, 6, 7, 8, 9, 10, 11};

void printReadings(uint16_t *r) {
  for (uint8_t i = 0; i < 10; i++) {
    Serial.print(',');
    Serial.print(r[IDX[i]]);
  }
}

void setup() {
  Serial.begin(115200);
  while (!Serial) { delay(10); }
  if (!as7341.begin()) {
    Serial.println("# ERROR: AS7341 not found, check wiring");
    while (1) { delay(100); }
  }
  as7341.setATIME(ATIME);
  as7341.setASTEP(ASTEP);
  as7341.setGain(GAINS[gainIndex]);
  as7341.setLEDCurrent(ledmA);
  as7341.enableLED(false);
  Serial.println("# tea_spectrometer ready");
  Serial.println("# ms,on_F1,on_F2,on_F3,on_F4,on_F5,on_F6,on_F7,on_F8,on_clear,on_nir,"
                 "off_F1,off_F2,off_F3,off_F4,off_F5,off_F6,off_F7,off_F8,off_clear,off_nir");
}

void handleCommand(char c) {
  if (c == '+' && gainIndex < 10) gainIndex++;
  if (c == '-' && gainIndex > 0)  gainIndex--;
  if (c == 'l' && ledmA < 100)    ledmA += 2;
  if (c == 'k' && ledmA > 4)      ledmA -= 2;
  if (c == 's') streaming = false;
  if (c == 'r') streaming = true;
  as7341.setGain(GAINS[gainIndex]);
  as7341.setLEDCurrent(ledmA);
  Serial.print("# gain_x=");  Serial.print(GAIN_X[gainIndex]);
  Serial.print(" led_mA=");   Serial.println(ledmA);
}

void loop() {
  while (Serial.available()) handleCommand(Serial.read());
  if (!streaming) { delay(50); return; }

  uint16_t on[12], off[12];
  unsigned long t = millis();

  as7341.enableLED(true);
  delay(20);                                // let the LED settle
  if (!as7341.readAllChannels(on)) { Serial.println("# read error"); return; }
  as7341.enableLED(false);
  delay(20);
  if (!as7341.readAllChannels(off)) { Serial.println("# read error"); return; }

  Serial.print(t);
  printReadings(on);
  printReadings(off);
  Serial.println();
}
