// T-18.4 step 3: MPU6050 on the shared I2C bus (MAX30102 stays connected).
// Wiring (docs/28 §3.2): VCC->3V3, GND->GND, SDA->GPIO4, SCL->GPIO5, AD0 unconnected (address 0x68; some boards read AD0 high -> 0x69, also accepted).
// Pass: I2C scan shows 0x68 (and 0x57 for the MAX30102); |a| ~= 1.00 g when lying still.
// No library needed: reads the registers directly.
#include <Wire.h>

uint8_t MPU = 0x68;   // switched to 0x69 in mpuInit() if AD0 is high

uint8_t readReg(uint8_t reg) {
  Wire.beginTransmission(MPU); Wire.write(reg); Wire.endTransmission(false);
  Wire.requestFrom(MPU, (uint8_t)1);
  return Wire.available() ? Wire.read() : 0xFF;
}

void writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU); Wire.write(reg); Wire.write(val); Wire.endTransmission();
}

bool mpuInit() {
  MPU = 0x68;
  Wire.beginTransmission(MPU);
  if (Wire.endTransmission() != 0) {
    MPU = 0x69;
    Wire.beginTransmission(MPU);
    if (Wire.endTransmission() != 0) return false;
  }
  writeReg(0x6B, 0x00);  // PWR_MGMT_1: wake up
  writeReg(0x1C, 0x00);  // ACCEL_CONFIG: +-2 g (16384 LSB/g)
  writeReg(0x1B, 0x00);  // GYRO_CONFIG: +-250 deg/s (131 LSB/deg/s)
  delay(100);
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Wire.begin(4, 5);
  Serial.print("I2C devices:");
  for (byte a = 1; a < 127; a++) { Wire.beginTransmission(a); if (Wire.endTransmission() == 0) Serial.printf(" 0x%02X", a); }
  Serial.println();
  while (!mpuInit()) { Serial.println("MPU6050 NOT FOUND at 0x68 or 0x69 - check wiring / power LED"); delay(2000); }
  Serial.printf("MPU6050 OK at 0x%02X - WHO_AM_I=0x%02X (0x68 genuine; 0x70/0x72/0x98 = clone, still fine)\n", MPU, readReg(0x75));
}

void loop() {
  Wire.beginTransmission(MPU); Wire.write(0x3B); Wire.endTransmission(false);
  if (Wire.requestFrom(MPU, (uint8_t)14) != 14) { Serial.println("read failed - loose contact?"); delay(1000); return; }
  int16_t v[7];
  for (int i = 0; i < 7; i++) v[i] = (Wire.read() << 8) | Wire.read();
  float ax = v[0] / 16384.0, ay = v[1] / 16384.0, az = v[2] / 16384.0;
  float g = sqrt(ax * ax + ay * ay + az * az);
  float tempC = v[3] / 340.0 + 36.53;
  Serial.printf("a=(%+.2f %+.2f %+.2f) g  |a|=%.2f g  gyro=(%+6.1f %+6.1f %+6.1f) dps  T=%.1fC\n",
                ax, ay, az, g, v[4] / 131.0, v[5] / 131.0, v[6] / 131.0, tempC);
  delay(500);
}
