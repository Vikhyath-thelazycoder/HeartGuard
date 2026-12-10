// T-18.4 step 1b: check the phone sees the kit. Service UUID from heartguard.iot.contract.
// Uses the esp32 core 4.x BLE API (BLE.h).
#include <Arduino.h>
#include <BLE.h>

static const BLEUUID SVC_UUID("6e48a000-1f6b-4d4c-9b1a-4865617274a1");

void setup() {
  Serial.begin(115200);
  if (!BLE.begin("HeartGuard")) { while (true) { Serial.println("BLE init FAILED"); delay(1000); } }
  BLEServer server = BLE.createServer();
  server.createService(SVC_UUID);
  server.onDisconnect([](BLEServer s, const BLEConnInfo &, uint8_t) { s.startAdvertising(); });
  server.start();
  BLEAdvertising adv = BLE.getAdvertising();
  adv.addServiceUUID(SVC_UUID);
  adv.start();
}

void loop() { Serial.println("advertising as HeartGuard"); delay(1000); }
