// T-18.4 helper: live I2C check every second while wiring is adjusted. SDA=GPIO4, SCL=GPIO5.
#include <Wire.h>
void setup() { Serial.begin(115200); Wire.begin(4, 5); }
void loop() {
  int n = 0; String found;
  for (byte a = 1; a < 127; a++) { Wire.beginTransmission(a); if (Wire.endTransmission() == 0) { n++; found += String(" 0x") + String(a, HEX); } }
  pinMode(4, INPUT); pinMode(5, INPUT);   // read the bare lines; idle I2C lines sit HIGH
  int sda = digitalRead(4), scl = digitalRead(5);
  Wire.begin(4, 5);
  if (n > 100) Serial.printf("BAD: every address answers -> SDA held LOW (sensor unpowered or SDA touching GND). SDA=%d SCL=%d\n", sda, scl);
  else if (n == 0) Serial.printf("NOTHING found (loose contact). SDA=%d SCL=%d\n", sda, scl);
  else Serial.printf("FOUND:%s  %s\n", found.c_str(), found.indexOf("0x57") >= 0 ? "<- MAX30102 OK" : "");
  delay(1000);
}
