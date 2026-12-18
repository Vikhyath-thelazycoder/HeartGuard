// HeartGuard device firmware (P18, T-18.4). ESP32-C3 SuperMini, esp32 core 4.x, SparkFun MAX3010x library.
// Streams the BLE contract of docs/28 §4 (heartguard.iot.contract is the source of truth):
//   vitals 1 Hz (16 B) · event on change (11 B) · ecg 250 Hz in 20-sample frames (44 B) · control (write, 5 B)
//   · buffer replay of the last 30 min of vitals, ending with 16 bytes of 0xFF.
// Wiring (docs/28 §3.2): I2C SDA=GPIO4 SCL=GPIO5 (MAX30102 0x57, MPU6050 0x68 or 0x69);
//   AD8232 OUTPUT=GPIO0, LO+=GPIO6, LO-=GPIO7; battery divider midpoint (47k+47k) = GPIO1.
// Every part is optional at boot: a missing sensor is reported on serial and its fields are sent as "no value".
//
// Not done here yet (needs the app, T-18.5): per-device pairing token and BLE bonding (docs/28 §4 "Pairing").
#include <Arduino.h>
#include <Wire.h>
#include <BLE.h>
#include "MAX30105.h"
#include "heartRate.h"
#include "spo2_algorithm.h"

// ---------- pins ----------
const int PIN_SDA = 4, PIN_SCL = 5, PIN_ECG = 0, PIN_LO_P = 6, PIN_LO_M = 7, PIN_BATT = 1;

// ---------- values from configs/iot.yaml (keep in step by hand) ----------
const uint32_t BUFFER_RECORDS = 30 * 60;       // sampling.buffer_minutes × vitals_hz
const int ECG_HZ = 250, ECG_FRAME = 20, ECG_SECONDS = 30;
const float FALL_IMPACT_G = 2.5f;              // danger_signs.fall.impact_g (phone confirms the stillness)
const int BATTERY_LOW_PCT = 15;                // warnings.battery_low_pct

// ---------- device-side tuning (T-18.10 measures these; starting values) ----------
const uint32_t CONTACT_IR_MIN = 50000;         // finger on the window: bench IR ≈ 78k, no finger ≈ < 10k
const float PI_ZERO = 0.05f, PI_FULL = 0.5f;   // perfusion index % mapped to quality 0..1
const float MOTION_OK_G = 0.05f, MOTION_BAD_G = 0.5f;  // deviation of |a| from 1 g mapped to quality 1..0
const int NO_BEAT_QUALITY_CAP = 30;            // no beat in the last 3 s -> quality below the 40 cut-off
const float SPO2_A = 104.0f, SPO2_B = 17.0f;  // SpO2 = A - B*R, Maxim's linear approximation; calibrate in T-18.10
const int SPO2_AVG = 5;                       // seconds averaged
const bool SPO2_DEBUG = false;              // prints the SpO2 inputs each second while tuning
uint8_t LED_AMP = 0x1F;                       // LED current; 0x3C makes IR pulses > 1000 and checkForBeat rejects every beat
const float BATT_NONE_V = 2.5f;                // below this the divider sees no battery: USB only

// ---------- contract (little-endian, packed) ----------
static const BLEUUID SVC_UUID("6e48a000-1f6b-4d4c-9b1a-4865617274a1");
static const BLEUUID VITALS_UUID("6e48a001-1f6b-4d4c-9b1a-4865617274a1");
static const BLEUUID EVENT_UUID("6e48a002-1f6b-4d4c-9b1a-4865617274a1");
static const BLEUUID ECG_UUID("6e48a003-1f6b-4d4c-9b1a-4865617274a1");
static const BLEUUID CONTROL_UUID("6e48a004-1f6b-4d4c-9b1a-4865617274a1");
static const BLEUUID BUFFER_UUID("6e48a005-1f6b-4d4c-9b1a-4865617274a1");

struct __attribute__((packed)) Vitals {
  uint32_t seq, device_time_ms;
  uint8_t hr_bpm, spo2_pct, signal_quality, contact;
  uint16_t motion_g_x100;
  uint8_t battery_pct, flags;
};
struct __attribute__((packed)) Event { uint32_t seq, device_time_ms; uint8_t type; uint16_t value; };
struct __attribute__((packed)) EcgFrame { uint16_t recording_id, frame; int16_t samples[ECG_FRAME]; };
struct __attribute__((packed)) Control { uint8_t cmd; uint32_t arg; };
static_assert(sizeof(Vitals) == 16 && sizeof(Event) == 11 && sizeof(EcgFrame) == 44 && sizeof(Control) == 5, "contract");

enum : uint8_t { F_FALL = 1, F_BUFFERED = 2, F_LEADS_OFF = 4 };
enum : uint8_t { EV_FALL = 1, EV_SENSOR_OFF = 2, EV_LOW_BATTERY = 3, EV_BUFFER_FULL = 4 };
enum : uint8_t { CMD_START_ECG = 1, CMD_STOP_ECG = 2, CMD_TIME_SYNC = 3, CMD_REQUEST_BUFFER = 4 };

// ---------- state ----------
MAX30105 max3010x;
bool haveMax = false, haveMpu = false;
uint8_t mpuAddr = 0x68;

BLECharacteristic chVitals, chEvent, chEcg, chControl, chBuffer;
volatile bool connected = false;
volatile uint16_t mtu = 23;
volatile bool cmdPending = false;
volatile Control cmdIn;

Vitals ring[BUFFER_RECORDS];                   // 1800 × 16 B ≈ 29 kB
uint32_t ringCount = 0, vitalsSeq = 0, eventSeq = 0;
uint32_t storedWhileAway = 0;
bool bufferFullSent = false;
uint32_t unixAtSync = 0, millisAtSync = 0;

// MAX30102 processing (100 samples/s)
const byte HR_AVG = 4;
byte beatRates[HR_AVG]; byte beatIdx = 0, beatN = 0;
uint32_t lastBeatMs = 0;
uint32_t irMin = UINT32_MAX, irMax = 0; uint64_t irSum = 0; uint32_t irN = 0;
uint32_t spoIr[100], spoRed[100]; int spoN = 0;  // 25 samples/s × 4 s for the Maxim algorithm
uint32_t decIr = 0, decRed = 0; int decK = 0;
uint32_t lastSpo2Ms = 0;

// MPU6050 (100 Hz)
float peakG = 0, maxDevG = 0;
uint32_t lastMpuUs = 0, lastFallMs = 0;
bool fallThisSecond = false;

// state across seconds
bool lastContact = false;
bool lowBatterySent = false;

// ECG recording
volatile bool ecgOn = false;
volatile uint16_t ecgId = 0;
volatile uint32_t ecgTarget = 0, ecgTaken = 0;
volatile bool leadsOff = false;
uint32_t ecgStartMs = 0;
uint16_t ecgFrameNo = 0;
QueueHandle_t ecgQueue;

// ---------- helpers ----------
uint8_t clampPct(float x) { return x <= 0 ? 0 : x >= 1 ? 100 : (uint8_t)(x * 100 + 0.5f); }

void sendEvent(uint8_t type, uint16_t value) {
  Event e{eventSeq++, millis(), type, value};
  Serial.printf("EVENT type=%u value=%u\n", type, value);
  if (connected) chEvent.notify((uint8_t *)&e, sizeof e);
}

void mpuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(mpuAddr); Wire.write(reg); Wire.write(val); Wire.endTransmission();
}

bool mpuInit() {
  for (uint8_t a : {0x68, 0x69}) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      mpuAddr = a;
      mpuWrite(0x6B, 0x00);  // wake
      mpuWrite(0x1C, 0x18);  // ±16 g (2048 LSB/g): the contract allows motion up to 16.00 g
      return true;
    }
  }
  return false;
}

void mpuSample() {
  Wire.beginTransmission(mpuAddr); Wire.write(0x3B); Wire.endTransmission(false);
  if (Wire.requestFrom(mpuAddr, (uint8_t)6) != 6) return;
  int16_t x = (Wire.read() << 8) | Wire.read(), y = (Wire.read() << 8) | Wire.read(), z = (Wire.read() << 8) | Wire.read();
  float g = sqrtf((float)x * x + (float)y * y + (float)z * z) / 2048.0f;
  if (g > peakG) peakG = g;
  float dev = fabsf(g - 1.0f);
  if (dev > maxDevG) maxDevG = dev;
  if (g >= FALL_IMPACT_G && millis() - lastFallMs > 2000) {
    lastFallMs = millis();
    fallThisSecond = true;
    sendEvent(EV_FALL, (uint16_t)min(g * 100.0f, 1600.0f));
  }
}

void maxSample(uint32_t ir, uint32_t red) {
  if (ir < irMin) irMin = ir;
  if (ir > irMax) irMax = ir;
  irSum += ir; irN++;
  if (ir >= CONTACT_IR_MIN && checkForBeat(ir)) {
    uint32_t now = millis(), dt = now - lastBeatMs;
    lastBeatMs = now;
    float bpm = 60000.0f / dt;
    if (bpm > 30 && bpm < 220) { beatRates[beatIdx++ % HR_AVG] = (byte)bpm; if (beatN < HR_AVG) beatN++; }
  }
  decIr += ir; decRed += red;
  if (++decK == 4) {                         // 100 -> 25 samples/s
    if (spoN == 100) { memmove(spoIr, spoIr + 1, 99 * 4); memmove(spoRed, spoRed + 1, 99 * 4); spoN = 99; }  // slide by one: window stays full
    spoIr[spoN] = decIr / 4; spoRed[spoN] = decRed / 4; spoN++;
    decIr = decRed = 0; decK = 0;
  }
}

int heartRate(uint32_t now) {
  if (beatN < HR_AVG || now - lastBeatMs > 3000) return 0;
  int s = 0;
  for (byte i = 0; i < HR_AVG; i++) s += beatRates[i];
  return s / HR_AVG;
}

// AC as RMS after removing the window's straight-line trend (breathing / pressure drift), DC as the mean.
static void acDc(const uint32_t *x, float &ac, float &dc) {
  // least-squares line over i = 0..99
  double sx = 0, sxy = 0; const double n = 100, mi = 49.5, sii = 83325.0;  // sum (i - 49.5)^2
  for (int i = 0; i < 100; i++) { sx += x[i]; sxy += (i - mi) * x[i]; }
  double mean = sx / n, slope = sxy / sii, ss = 0;
  for (int i = 0; i < 100; i++) { double r = x[i] - (mean + slope * (i - mi)); ss += r * r; }
  ac = sqrt(ss / n); dc = mean;
}

int spo2Now(uint32_t now, bool contact) {
  static float hist[SPO2_AVG]; static int histN = 0, histI = 0;
  if (!contact) { histN = 0; return 0; }
  if (spoN == 100) {
    int32_t spo2, hr; int8_t spoValid, hrValid;
    maxim_heart_rate_and_oxygen_saturation(spoIr, 100, spoRed, &spo2, &spoValid, &hr, &hrValid);  // used as a validity gate
    float acR, dcR, acI, dcI;
    acDc(spoRed, acR, dcR); acDc(spoIr, acI, dcI);
    float R = (acI > 0 && dcR > 0) ? (acR / dcR) / (acI / dcI) : 0;
    float est = SPO2_A - SPO2_B * R;
    bool ok = spoValid && R > 0.2f && R < 2.0f;
    if (ok) { hist[histI++ % SPO2_AVG] = min(est, 100.0f); if (histN < SPO2_AVG) histN++; lastSpo2Ms = now; }
    if (SPO2_DEBUG) Serial.printf("  spo2dbg R=%.3f est=%.1f maxim=%ld valid=%d\n", R, est, (long)spo2, spoValid);
  }
  if (histN == 0 || now - lastSpo2Ms > 5000) return 0;
  float sum = 0; for (int i = 0; i < histN; i++) sum += hist[i];
  return (int)(sum / histN + 0.5f);
}

uint8_t batteryPct() {
  uint32_t mv = analogReadMilliVolts(PIN_BATT) * 2;
  float v = mv / 1000.0f;
  if (v < BATT_NONE_V) return 100;           // no battery fitted (USB only): never warn
  static const float V[] = {3.30f, 3.60f, 3.70f, 3.80f, 3.90f, 4.00f, 4.20f};
  static const float P[] = {0, 10, 25, 45, 65, 80, 100};
  if (v <= V[0]) return 0;
  for (int i = 1; i < 7; i++)
    if (v <= V[i]) return (uint8_t)(P[i - 1] + (P[i] - P[i - 1]) * (v - V[i - 1]) / (V[i] - V[i - 1]));
  return 100;
}

// ECG sampling task: 250 Hz, waits for contact, then requires contiguous samples (docs/28 §3.2)
void ecgTask(void *) {
  TickType_t wake = xTaskGetTickCount();
  for (;;) {
    xTaskDelayUntil(&wake, pdMS_TO_TICKS(1000 / ECG_HZ));
    if (!ecgOn) continue;
    leadsOff = digitalRead(PIN_LO_P) || digitalRead(PIN_LO_M);
    if (ecgTaken >= ecgTarget) continue;
    if (leadsOff) {
      // Joining beats across a contact gap would distort RR intervals.
      if (ecgTaken > 0) ecgOn = false;
      continue;
    }
    int16_t s = (int16_t)analogRead(PIN_ECG);  // raw 12-bit ADC count, 0..4095
    if (xQueueSend(ecgQueue, &s, 0) == pdTRUE) ecgTaken++;
    else ecgOn = false;  // incomplete capture times out on the phone
  }
}

void startEcg(uint32_t seconds) {
  if (seconds == 0 || seconds > 60) seconds = ECG_SECONDS;
  xQueueReset(ecgQueue);
  ecgId++; ecgFrameNo = 0; ecgTaken = 0;
  ecgTarget = seconds * ECG_HZ;
  ecgStartMs = millis();
  ecgOn = true;
  Serial.printf("ECG recording %u started (%lu s)\n", ecgId, (unsigned long)seconds);
}

void stopEcg(const char *why) {
  if (!ecgOn) return;
  ecgOn = false;
  Serial.printf("ECG recording %u stopped (%s), %lu samples\n", ecgId, why, (unsigned long)ecgTaken);
}

void pumpEcg() {
  while (uxQueueMessagesWaiting(ecgQueue) >= ECG_FRAME) {
    EcgFrame f{ecgId, ecgFrameNo++, {}};
    for (int i = 0; i < ECG_FRAME; i++) xQueueReceive(ecgQueue, &f.samples[i], 0);
    if (connected) chEcg.notify((uint8_t *)&f, sizeof f);
  }
  if (ecgOn && ecgTaken >= ecgTarget) stopEcg("done");
  if (ecgOn && millis() - ecgStartMs > 2 * ECG_SECONDS * 1000UL) stopEcg("leads off too long");
}

// Replays stored vitals with seq > afterSeq, packed into MTU-sized notifications, then the end marker.
void replayBuffer(uint32_t afterSeq) {
  size_t perNote = max(1, (int)((mtu - 3) / sizeof(Vitals)));
  uint8_t out[16 * 15];
  perNote = min(perNote, (size_t)15);
  uint32_t n = min(ringCount, BUFFER_RECORDS), first = ringCount - n, sent = 0;
  size_t used = 0;
  for (uint32_t i = first; i < ringCount; i++) {
    Vitals v = ring[i % BUFFER_RECORDS];
    if (afterSeq != 0 && v.seq <= afterSeq) continue;  // 0 = send everything held
    v.flags |= F_BUFFERED;
    memcpy(out + used, &v, sizeof v); used += sizeof v; sent++;
    if (used == perNote * sizeof(Vitals)) {
      while (!chBuffer.notify(out, used) && connected) delay(5);
      used = 0;
      delay(4);
    }
  }
  if (used) { while (!chBuffer.notify(out, used) && connected) delay(5); }
  memset(out, 0xFF, 16);
  while (!chBuffer.notify(out, 16) && connected) delay(5);
  Serial.printf("Buffer replay: %lu records after seq %lu\n", (unsigned long)sent, (unsigned long)afterSeq);
}

void handleCommand() {
  Control c; memcpy(&c, (const void *)&cmdIn, sizeof c);
  cmdPending = false;
  switch (c.cmd) {
    case CMD_START_ECG: startEcg(c.arg); break;
    case CMD_STOP_ECG: stopEcg("app"); break;
    case CMD_TIME_SYNC: unixAtSync = c.arg; millisAtSync = millis();
      Serial.printf("Time sync: unix %lu at device %lu ms\n", (unsigned long)c.arg, (unsigned long)millisAtSync); break;
    case CMD_REQUEST_BUFFER: replayBuffer(c.arg); break;  // arg = last seq the app holds (0 = everything)
    default: Serial.printf("Unknown command %u\n", c.cmd);
  }
}

void setupBle() {
  BLE.setMTU(247);  // ECG frames are 44 B; the app also requests 247 (docs/28 §4)
  if (!BLE.begin("HeartGuard")) { Serial.println("BLE init FAILED"); return; }
  BLEServer server = BLE.createServer();
  server.onConnect([](BLEServer &, const BLEConnInfo &conn) {
    connected = true; mtu = conn.getMTU(); storedWhileAway = 0; bufferFullSent = false;
    Serial.printf("Phone connected (MTU %u)\n", mtu);
  });
  server.onDisconnect([](BLEServer &s, const BLEConnInfo &, uint8_t reason) {
    connected = false; mtu = 23;
    Serial.printf("Phone disconnected (0x%02X), buffering\n", reason);
    s.startAdvertising();
  });
  server.onMtuChanged([](BLEServer &, const BLEConnInfo &, uint16_t m) { mtu = m; Serial.printf("MTU %u\n", m); });
  BLEService svc = server.createService(SVC_UUID);
  chVitals = svc.createCharacteristic(VITALS_UUID, BLEProperty::Read | BLEProperty::Notify, BLEPermission::ReadOpen);
  chEvent = svc.createCharacteristic(EVENT_UUID, BLEProperty::Read | BLEProperty::Notify, BLEPermission::ReadOpen);
  chEcg = svc.createCharacteristic(ECG_UUID, BLEProperty::Read | BLEProperty::Notify, BLEPermission::ReadOpen);
  chBuffer = svc.createCharacteristic(BUFFER_UUID, BLEProperty::Read | BLEProperty::Notify, BLEPermission::ReadOpen);
  chControl = svc.createCharacteristic(CONTROL_UUID, BLEProperty::Write, BLEPermission::WriteOpen);
  // the library rejects a read permission without the Read property, so every notify characteristic is Read|Notify
  if (!chVitals || !chEvent || !chEcg || !chBuffer || !chControl) Serial.println("BLE characteristic create FAILED");
  chControl.onWrite([](BLECharacteristic &c, const BLEConnInfo &) {
    size_t len = 0; const uint8_t *d = c.getValue(&len);
    if (len != sizeof(Control) || cmdPending) { Serial.printf("Bad control write (%u bytes)\n", (unsigned)len); return; }
    memcpy((void *)&cmdIn, d, sizeof(Control));
    cmdPending = true;                           // handled in loop(), not on the BLE task
  });
  server.start();
  BLEAdvertising adv = BLE.getAdvertising();
  adv.addServiceUUID(SVC_UUID);
  adv.start();
  Serial.println("BLE advertising as HeartGuard");
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nHeartGuard device firmware (T-18.4)");
  pinMode(PIN_LO_P, INPUT_PULLDOWN);
  pinMode(PIN_LO_M, INPUT_PULLDOWN);
  analogReadResolution(12);
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);

  haveMax = max3010x.begin(Wire, I2C_SPEED_FAST);
  if (haveMax) max3010x.setup(LED_AMP, 4, 2, 400, 411, 4096);  // red+IR, 400 Hz / avg 4 = 100 samples/s
  haveMpu = mpuInit();
  Serial.printf("MAX30102: %s   MPU6050: %s", haveMax ? "OK" : "MISSING", haveMpu ? "OK" : "MISSING");
  if (haveMpu) Serial.printf(" (0x%02X)", mpuAddr);
  Serial.printf("   battery: %s\n", analogReadMilliVolts(PIN_BATT) * 2 < BATT_NONE_V * 1000 ? "none (USB)" : "fitted");

  ecgQueue = xQueueCreate(ECG_HZ * 2, sizeof(int16_t));
  xTaskCreate(ecgTask, "ecg", 3072, nullptr, 5, nullptr);
  setupBle();
}

void loop() {
  uint32_t now = millis();
  if (haveMax) {
    max3010x.check();
    while (max3010x.available()) { maxSample(max3010x.getFIFOIR(), max3010x.getFIFORed()); max3010x.nextSample(); }
  }
  if (haveMpu && micros() - lastMpuUs >= 10000) { lastMpuUs = micros(); mpuSample(); }
  if (cmdPending) handleCommand();
  pumpEcg();

  static uint32_t nextSecond = 1000;
  if (now < nextSecond) return;
  nextSecond += 1000;

  uint32_t dc = irN ? (uint32_t)(irSum / irN) : 0;
  bool contact = haveMax && dc >= CONTACT_IR_MIN;
  float pi = (contact && dc) ? 100.0f * (irMax - irMin) / dc : 0;
  int hr = contact ? heartRate(now) : 0;
  int spo2 = spo2Now(now, contact);
  float qPerf = (pi - PI_ZERO) / (PI_FULL - PI_ZERO);
  float qMot = haveMpu ? 1.0f - max(0.0f, maxDevG - MOTION_OK_G) / (MOTION_BAD_G - MOTION_OK_G) : 1.0f;
  uint8_t quality = contact ? clampPct(min(1.0f, max(0.0f, qPerf)) * min(1.0f, max(0.0f, qMot))) : 0;
  if (hr == 0 && quality > NO_BEAT_QUALITY_CAP) quality = NO_BEAT_QUALITY_CAP;
  uint8_t batt = batteryPct();

  Vitals v{vitalsSeq++, now, (uint8_t)hr, (uint8_t)spo2, quality, (uint8_t)contact,
           (uint16_t)min(peakG * 100.0f + 0.5f, 1600.0f), batt, 0};
  if (fallThisSecond) v.flags |= F_FALL;
  if (ecgOn && leadsOff) v.flags |= F_LEADS_OFF;

  ring[ringCount++ % BUFFER_RECORDS] = v;
  if (connected) {
    chVitals.setValue((uint8_t *)&v, sizeof v);
    chVitals.notify();
  } else if (++storedWhileAway > BUFFER_RECORDS && !bufferFullSent) {
    bufferFullSent = true;
    sendEvent(EV_BUFFER_FULL, (uint16_t)min(storedWhileAway / 60, (uint32_t)65535));  // value = minutes away
  }

  if (lastContact && !contact) sendEvent(EV_SENSOR_OFF, 0);
  lastContact = contact;
  if (batt <= BATTERY_LOW_PCT && !lowBatterySent) { lowBatterySent = true; sendEvent(EV_LOW_BATTERY, batt); }
  if (batt > BATTERY_LOW_PCT + 5) lowBatterySent = false;

  Serial.printf("seq=%lu hr=%u spo2=%u q=%u contact=%u ir=%lu pi=%.2f motion=%.2fg batt=%u flags=%u %s%s\n",
                (unsigned long)v.seq, v.hr_bpm, v.spo2_pct, v.signal_quality, v.contact, (unsigned long)dc, pi,
                v.motion_g_x100 / 100.0f, v.battery_pct, v.flags, connected ? "BLE" : "buffering",
                ecgOn ? (leadsOff ? " ECG(leads off)" : " ECG") : "");

  irMin = UINT32_MAX; irMax = 0; irSum = 0; irN = 0;
  peakG = 0; maxDevG = 0; fallThisSecond = false;
}
