// T-18.4 step 2: MAX30102 alone. I2C scan (expect 0x57), then heart rate on serial.
// Wiring (docs/28 §3.2): VIN->3V3, GND->GND, SDA->GPIO4, SCL->GPIO5. Board jumper on 3.3V.
#include <Wire.h>
#include "MAX30105.h"   // SparkFun library also drives the MAX30102
#include "heartRate.h"

MAX30105 sensor;
const byte AVG = 4;
byte rates[AVG], idx = 0;
long lastBeat = 0;
int avgBpm = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);
  Wire.begin(4, 5);
  Serial.print("I2C devices:");
  for (byte a = 1; a < 127; a++) { Wire.beginTransmission(a); if (Wire.endTransmission() == 0) Serial.printf(" 0x%02X", a); }
  Serial.println();
  while (!sensor.begin(Wire, I2C_SPEED_FAST)) { Serial.println("MAX30102 NOT FOUND - check wiring/jumper"); delay(2000); }
  sensor.setup();                  // library defaults: 400 Hz sample, 411 us pulse
  sensor.setPulseAmplitudeRed(0x0A);
  Serial.println("MAX30102 OK - rest a finger lightly on the window");
}

void loop() {
  long ir = sensor.getIR();
  if (checkForBeat(ir)) {
    long now = millis();
    float bpm = 60000.0 / (now - lastBeat);
    lastBeat = now;
    if (bpm > 20 && bpm < 255) {
      rates[idx++ % AVG] = (byte)bpm;
      int s = 0; for (byte i = 0; i < AVG; i++) s += rates[i];
      avgBpm = s / AVG;
    }
  }
  static long lastPrint = 0;
  if (millis() - lastPrint > 1000) {
    lastPrint = millis();
    if (ir < 50000) Serial.printf("IR=%ld  no finger\n", ir);
    else Serial.printf("IR=%ld  HR avg=%d bpm\n", ir, avgBpm);
  }
}
