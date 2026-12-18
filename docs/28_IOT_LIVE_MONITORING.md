# 28 · IoT Live Monitoring — Design (P18)

> **Authority:** how the HeartGuard IoT system is built: device, Bluetooth contract, Android app, on-phone emergency engine, caregiver alerts, online services, privacy and validation. Decisions it implements: D-54, D-55, D-56, D-57, D-58, D-59, D-60, D-61 ([22](22_DECISIONS_AND_OPEN_QUESTIONS.md)).
> **Status (2026-11-26):** approved by the owner (T-18.2). Contract, config and simulator implemented (T-18.3). Hardware being bought (ESP32 owned; §3.1); expectations and limits recorded (§12.1). Numbers marked *tunable* are starting values that T-18.10 measures and adjusts; they live in `configs/iot.yaml`, never in code.

---

## 1. What it does, and what it never claims

| It does | It never does |
|---|---|
| Streams heart rate, SpO₂, motion and battery every second from a small ESP32 kit to the user's Android phone | Diagnose or predict a heart attack from live readings (D-54) |
| Raises an emergency within seconds of a **danger sign**: no pulse with good sensor contact, very high or low heart rate, low SpO₂, or a fall followed by no movement | Alert contacts because a sensor came off or the battery is low — those are warnings to the user only |
| Gives the user 30 seconds to tap **"I'm OK"**, then sends an in-app alert with live location to emergency contacts | Store readings for anyone who has not consented |
| Shows multi-year risk (1–10 years) from the P19 real-data model in a separate **IoT risk** mode, and a 1–6-month **trend warning** | Show the trend warning as a probability |

Wording rule: every live alert says *"danger sign detected"* and *"if this is an emergency, call 112"*. The safety test suite ([15](15_MEDICAL_SAFETY_AND_GUIDANCE.md)) covers the app strings too.

## 2. Architecture

```mermaid
flowchart LR
  subgraph Kit[ESP32 kit, worn]
    MAX[MAX30102<br/>HR, SpO₂] --> MCU[ESP32-C3]
    IMU[MPU6050<br/>motion, fall] --> MCU
    ECG[AD8232<br/>30-s ECG on demand] --> MCU
    BAT[LiPo + charger<br/>battery level] --> MCU
  end
  MCU -- BLE GATT, 1 Hz vitals,<br/>250 Hz ECG bursts --> APP
  subgraph Phone[Android phone]
    APP[HeartGuard app, Kotlin<br/>foreground service] --> ENG[Emergency engine<br/>runs offline]
    APP --> ECGM[ECG model<br/>Kotlin trees, D-67]
    APP --> GPS[Location]
  end
  ENG -- alert + location --> SB[(Supabase<br/>auth, tables, RLS)]
  SB --> API[Render: FastAPI<br/>risk, ECG, history]
  API -- FCM push --> CG[Caregiver's phone<br/>same app, caregiver mode]
  APP -- daily summaries --> SB
  WEB[Website, responsive] --> API
```

**The emergency path never waits for the server.** The phone decides, starts the countdown, and on expiry writes the alert to Supabase; the server only relays it to caregivers by push. If the phone is offline, the alert is queued and sent the moment the network returns, and the user's screen still shows *"call 112"* (§6.4).

| Part | Runs on | Why there |
|---|---|---|
| Sensor reading, signal quality, fall trigger, offline buffer | ESP32 | Lowest latency; keeps data when the phone is out of range |
| Emergency engine, countdown, ECG model, location | Phone | Instant and works without internet (D-56) |
| Login, contacts, alert records, daily summaries | Supabase | Free managed database with row-level security |
| Multi-year risk, ECG second opinion, history, push relay | Render (existing Python API) | Reuses the tested `heartguard` code |
| Push delivery | Firebase Cloud Messaging | Free; the only reliable background push on Android |

## 3. Hardware

### 3.1 Parts (D-55, budget ₹2,000)

| Part | Job | Approx. price |
|---|---|---|
| ESP32-C3 SuperMini | Microcontroller with BLE | ₹300–550 (**bought**, 2026-11-26) |
| MAX30102 — Probots SKU PRO1130, black board | Heart rate and SpO₂ (finger) | ₹139 |
| MPU6050 | Accelerometer + gyroscope for falls | about ₹150 |
| AD8232 + 3 chest electrodes | Single-lead ECG, used for 30-second recordings | ₹375–590 |
| 3.7 V LiPo (500–1000 mAh) + TP4056 charger + 3.3 V regulator | Portable power | about ₹200–300 |
| 2 × 47 kΩ resistors (owner's stock, 2026-11-26; replaces 2 × 100 kΩ, same ÷2 ratio) | Battery voltage divider | ₹0 (already owned) |

Enclosure about 6 × 4 × 2 cm worn on the wrist or upper arm; MAX30102 on a finger clip. ECG pads are worn only during a recording.

**MAX30102 board choice (checked on the Probots pages, 2026-11-26).** PRO1130 (black, ₹139): the seller says it works directly with 3.3 V boards such as the ESP32, it was tested with the SparkFun MAX3010x library, and a 3-pad jumper sets the I²C pull-up level. **Set the jumper to 3.3 V.** The purple GY-MAX30102 (PRO1466, ₹199) also works and the seller calls it the fixed revision, but it costs more for no gain. The green PRO1071 (₹229) was out of stock. The board *is* the finger sensor (the small black window); the header pins in the packet are only connectors and must be soldered on.

**Also needed for building and testing**

| Item | What it is for | Approx. price | Status |
|---|---|---|---|
| 830-point solderless breadboard | Holds the ESP32 and modules so they can be wired and tested without soldering | ₹80–120 | To buy |
| Dupont jumper wires, 20 cm, 40 pcs: one male–male pack, one male–female pack | Connect parts on the breadboard; male–female plugs onto a module's header pins | ₹50–70 per pack | To buy |
| USB-C data cable | Flashing the ESP32 | — | Owned |
| Spare ECG electrode pads | Single-use pads for AD8232 recordings | — | Owned |
| Velcro finger strap or clip | Holds the fingertip on the MAX30102 with steady, light pressure | — | Owned |
| Soldering iron (shop or college lab) | Header pins on MAX30102, MPU6050, AD8232 | — | Borrow |

**BP cuff (reference only, not part of the kit).** Any **digital upper-arm blood pressure monitor**, for example the Omron HEM-7120 (about ₹1,800–2,200), or Dr Trust. Upper-arm, not wrist. Borrowing one is fine (D-55). Readings are typed into the app.

Prices are approximate and from memory unless a seller page is named.

### 3.1a Bring-up order (T-18.4)

Each part is tested on its own on the breadboard before anything is combined, so a fault is traced to one part:

1. ESP32 alone: flash a blink sketch, then a BLE advertising sketch, and check the phone sees it.
2. MAX30102 alone (I²C scan finds 0x57; HR shown on serial).
3. MPU6050 alone (I²C scan finds 0x68; acceleration ≈ 1 g at rest).
4. AD8232 alone (ECG trace on the serial plotter; leads-off pins react).
5. Battery, TP4056, regulator and the 47 k + 47 k divider (reading × 2 matches a multimeter within 0.1 V).
6. All parts together, then the full firmware.

### 3.2 Wiring

| Signal | ESP32-C3 pin | Note |
|---|---|---|
| I²C SDA (MAX30102, MPU6050 share the bus) | GPIO4 | GPIO8/9 avoided: on many SuperMini boards they drive the LED and the Boot button (strapping pin) |
| I²C SCL | GPIO5 | |
| AD8232 OUTPUT | GPIO0 (ADC) | Sampled at 250 Hz during a recording |
| AD8232 LO+ / LO− (leads off) | GPIO6 / GPIO7 | High = an electrode is off; wait for contact before capture, discard interrupted captures. Not GPIO2: it is a boot strapping pin and LO− holds it low |
| MPU6050 INT (motion interrupt) | GPIO3 | Wakes the fall check |
| Battery divider midpoint | GPIO1 (ADC) | 47 k + 47 k from battery + to GND; reading × 2 |

Pin numbers differ between SuperMini revisions; T-18.4 confirms them on the owner's board before firmware is flashed.

## 4. Device → phone contract (BLE)

One custom GATT service. All multi-byte numbers little-endian. The same layout is defined once as a Pydantic model (`heartguard.iot.contract`, used by the simulator and server) and once as Kotlin data classes (app); contract tests decode the same byte fixtures on both sides (T-18.3).

| Characteristic | Direction | Rate | Payload |
|---|---|---|---|
| `vitals` | notify | 1 Hz | `seq u32`, `device_time_ms u32`, `hr_bpm u8` (0 = none), `spo2_pct u8` (0 = none), `signal_quality u8` (0–100), `contact u8` (0/1), `motion_g_x100 u16` (peak resultant acceleration in the last second; ≈ 100 = 1 g at rest), `battery_pct u8`, `flags u8` (bit0 fall-candidate, bit1 buffered, bit2 leads-off) |
| `event` | notify | on event | `seq u32`, `device_time_ms u32`, `type u8` (1 fall-candidate, 2 sensor-off, 3 low-battery, 4 buffer-full), `value u16` |
| `ecg` | notify | 250 Hz in 20-sample frames during a recording | `recording_id u16`, `frame u16`, `samples i16[20]` |
| `control` | write | on demand | `cmd u8` (1 start ECG 30 s, 2 stop, 3 time-sync, 4 request buffered data), `arg u32` |
| `buffer` | notify | after reconnect | Buffered `vitals` records in order, then an end marker |

- **MTU:** ECG frames are 44 bytes, above the 20-byte default payload, so the app requests MTU 247 at connection. UUIDs, layouts and byte test vectors: `heartguard.iot.contract` and `tests/fixtures/iot/contract_vectors.json`; the buffer replay ends with 16 bytes of `0xFF`.
- **Offline buffer:** the ESP32 keeps the last 30 minutes of `vitals` in RAM (1,800 records × 16 bytes ≈ 29 kB) and replays them on reconnect; the app de-duplicates by `seq`. `control` cmd 4 takes `arg` = the last `seq` the app holds (0 = everything held); replayed records carry flag bit1 and are packed several per notification (MTU − 3 bytes). `seq` restarts at 0 when the kit reboots; the app spots a reboot by `device_time_ms` going backwards. Firmware: `firmware/heartguard_device/` (bench-checked over BLE 2026-12-10).
- **Pairing:** BLE bonding; the app also stores a per-device token written at first pairing, so a stranger's phone cannot read the kit.
- **Signal quality** combines perfusion amplitude from the MAX30102 and motion from the MPU6050; readings with quality below the *tunable* cut-off (start: 40) are shown as "unreliable" and never trigger an emergency on their own.

## 5. Android app (T-18.5)

- Kotlin, Jetpack Compose, minimum Android 8.0 (API 26). Android only (D-56).
- **Looks like the website** (D-58): the same colour, type and spacing tokens as [08](08_DESIGN_SYSTEM.md), adapted to Material components; phone and tablet layouts.
- **Foreground service** with a persistent notification keeps BLE and the emergency engine alive in the background; battery-optimisation exemption requested with an explanation.
- **Roles:** *patient* (wears the kit) and *caregiver* (receives alerts). One app, chosen at login; one phone can be both.
- **Screens:** onboarding and consent → profile (age, sex, smoking, diabetes, height/weight) → pair device → live monitor → ECG recording → IoT risk → alerts history → contacts → settings (thresholds view-only, delete my data).

## 6. Emergency engine (on the phone, T-18.6)

### 6.1 Danger signs

All limits are in `configs/iot.yaml` and are *tunable* within the cited bands. "Sustained" means every valid reading in the window meets the rule.

| Danger sign | Rule (starting values) | Source for the limit |
|---|---|---|
| Very low SpO₂ | SpO₂ ≤ 91 % for 30 s with good signal quality | NEWS2 scores ≤ 91 % as 3 (highest); WHO pulse-oximetry manual: < 90 % is an emergency [R-IOT-1, R-IOT-2] |
| Very high heart rate at rest | HR ≥ 131 bpm for 60 s while motion is low | NEWS2 scores ≥ 131 as 3 [R-IOT-1] |
| Very low heart rate | HR ≤ 40 bpm for 30 s with good signal quality | NEWS2 scores ≤ 40 as 3 [R-IOT-1] |
| No pulse | No valid beat for 10 s **while contact = 1, signal quality was good just before, and no sensor-off event** | Engineering rule; separates collapse from a removed sensor (§6.2) |
| Fall | Impact peak ≥ 2.5 g (*tunable*) followed by ≥ 20 s of near-zero movement | Threshold method of Bourke et al. 2007 [R-IOT-4]; value set in T-18.10 |
| Fall + abnormal vitals | Fall rule plus any vital above | Raises severity; skips nothing |
| Possible irregular rhythm | ECG model (P20) says "irregular" on a 30-s recording | Advises "see a doctor"; not an emergency alone |
| Very high BP (cuff entry) | Systolic ≥ 180 or diastolic ≥ 120 mmHg | AHA "hypertensive crisis" category [R-IOT-3] |
| Very low BP (cuff entry) | Systolic ≤ 90 mmHg | NEWS2 scores ≤ 90 as 3 [R-IOT-1] |

BP comes from a cuff typed in by the user, so BP rules show advice on screen; they do not start the contact countdown by themselves.

### 6.2 Sensor-off is never an emergency

| Situation | What the kit sees | Engine action |
|---|---|---|
| Finger pulled out of the clip | Contact drops to 0, light level jumps, often a motion spike just before | "Sensor off" warning to the user only |
| Battery ≤ 15 % / ≤ 5 % | `battery_pct` | Warning / "monitoring will stop soon" |
| BLE lost for > 30 s | No notifications | "Device disconnected" warning; buffered data replayed on reconnect |
| Collapse | Contact stays 1, signal quality was good, beats stop, often a fall event first | Emergency path |

### 6.3 Countdown and escalation

```mermaid
stateDiagram-v2
  [*] --> Monitoring
  Monitoring --> Warning: sensor off / low battery / disconnected
  Warning --> Monitoring: resolved
  Monitoring --> DangerSign: rule in 6.1 met
  DangerSign --> Countdown: alarm sound + vibration + full-screen "I'm OK?"
  Countdown --> Monitoring: user taps I'm OK
  Countdown --> AlertSent: 30 s, no answer
  AlertSent --> Monitoring: a caregiver or the user marks it resolved
```

- The countdown is 30 s (*tunable* 15–60 s). Tapping "I'm OK" logs the event without contacting anyone.
- On expiry the app captures location (fused provider, last fix within 60 s), writes the alert, and shows *"Alert sent to your contacts. If this is an emergency, call 112"* with a one-tap 112 button.
- Repeat alerts for the same episode are suppressed for 10 minutes; a new, more severe sign (for example fall → no pulse) re-alerts.

### 6.4 Latency budget

| Step | Target |
|---|---|
| Sensor reading → BLE notify | ≤ 1 s (1 Hz) |
| BLE → engine decision after the rule's window ends | ≤ 1 s |
| Decision → alarm on the user's phone | ≤ 1 s — **total ≤ 3 s after the danger sign is confirmed** (Gate M) |
| Countdown | 30 s, by design |
| Alert write → caregiver push | measured in T-18.10; depends on mobile network and FCM |

## 7. Caregiver mode and alerts (T-18.7)

1. The patient adds contacts by phone number (name, relation, number).
2. The contact installs HeartGuard, chooses *caregiver*, and logs in with that number (Supabase phone login, one-time code).
3. Supabase links the caregiver to the patient only if the patient listed that number **and** the caregiver accepts.
4. On an alert, the server sends an FCM push to every linked caregiver: patient name, danger sign, time, location link, and the countdown result. No raw vital streams.
5. The caregiver taps *"I'm on it"*; other caregivers see who responded.

SMS and phone calls to contacts without the app are open question OQ-17.

Built (T-18.7, 2026-12-15): the alert is stored on the patient's phone first (outbox), with the location if the patient allowed it, uploaded with retries, then followed until a caregiver answers or resolves it. Demo alarms reach contacts only when the patient turns that on, and arrive marked TEST. Setup and the end-to-end check: docs/30.

## 8. IoT risk mode (T-18.9)

- Separate screen: the user taps **IoT**; the website and app check flow stay unchanged.
- Inputs: profile (age, sex, smoking, diabetes, BMI), **7-day mean resting heart rate** from the kit (readings with low motion and good quality only, minimum 3 days × 4 h), and the **mean of the cuff BP entries** (minimum 3 readings, confirmed by the user).
- Output: risk of cardiovascular death at 1, 1.5, 2, 3, 5, 7 and 10 years from the P19 model (NHANES follow-up, checked on Framingham, recalibrated to India), labelled with its outcome and data source.
- **1–6-month trend warning:** a 0–3 score built from the slope of resting HR, cuff BP and SpO₂ over the last 4–12 weeks compared with the user's own baseline; shown as *"rising / stable / improving"*, never as a probability.

Built (T-18.9, 2026-12-18, D-62): until P19 exists the screen shows the **WHO 2019 10-year risk** (South Asia), computed on the phone from the profile and the confirmed cuff mean (BMI model, or the laboratory model when the user types a cholesterol value). Kit days count when worn ≥ 4 h with good signal; resting HR uses only seconds with motion ≤ 1.15 g. The trend compares the last 14 days with the 70 days before them (resting HR ±5 bpm, cuff SBP ±5 mmHg, SpO₂ ±2 points; all tunable in `configs/iot.yaml`); the score is the number of signs getting worse. Daily sums (not raw readings) are kept on the phone for 365 days and removed by *Delete my data*. A **Try demo** button shows the screen with a made-up person and 12 weeks of sample data without touching the user's data.

## 9. Online services (P21)

### 9.1 Supabase tables

| Table | Holds | Row-level security |
|---|---|---|
| `profiles` | User id, role, display name, consent flags and dates | Own row only |
| `devices` | Device id, token hash, paired date | Owner only |
| `contacts` | Patient id, contact phone, accepted flag | Patient; caregiver sees rows naming them |
| `alerts` | Patient id, sign, severity, time, location, countdown result, responder | Patient and linked, accepted caregivers |
| `daily_summaries` | Per day: resting HR mean, SpO₂ min/mean, wear hours, ECG results | Owner only |

Raw 1 Hz streams stay on the phone (rolling 30 days); only daily summaries and alerts go online. Retention: summaries 1 year, alerts 2 years (*tunable*); **Delete my data** removes all rows and the phone history.

### 9.2 Render API additions

| Endpoint | Purpose |
|---|---|
| `POST /api/iot/risk` | Multi-year risk from a profile + device summaries (P19) |
| `POST /api/iot/ecg` | Optional local comparison using 250 Hz ADC counts. Android inference is offline. |
| `POST /api/iot/alerts/relay` | Called by a Supabase trigger; sends FCM to linked caregivers |

The free Render plan sleeps when idle, so nothing on the emergency path depends on it: the alert is stored in Supabase first, and the relay retries until delivered.

## 10. Privacy and security

- **Consent first:** monitoring, online storage and caregiver sharing are three separate opt-ins; each can be withdrawn (D-54 amends D-08/D-09 for P18 only).
- **Minimum data online** (§9.1); no vital values in logs or push delivery logs.
- **Keys:** Supabase anon key in the app with RLS enforcing access; service key and FCM key only on Render, from environment variables, never in git.
- **Transport:** HTTPS only; BLE bonding plus device token.
- **Threats covered by tests (T-18.11, T-21.5):** a stranger reading another user's alerts (RLS tests), a forged alert relay call (signed trigger secret), a spoofed device (token check), replayed buffered data (sequence numbers).

## 11. Simulator (T-18.3)

`heartguard.iot.simulator` emits the exact BLE byte frames so the app, the engine and the server can be built and tested before the kit arrives.

| Scenario | Expected engine result |
|---|---|
| Normal rest, normal walk | Monitoring, no alert |
| Exercise (HR 150 with high motion) | No alert (motion gate) |
| Sudden HR rise at rest to 140 | Danger sign → countdown |
| Gradual SpO₂ fall to 88 % | Danger sign → countdown |
| Flatline with contact = 1 | Danger sign → countdown |
| Finger removed | Sensor-off warning only |
| Fall then stillness | Danger sign → countdown |
| Fall then gets up and walks | No alert |
| Motion artefact (noisy HR, low quality) | No alert |
| Battery 15 % → 5 % | Warnings only |
| BLE dropout 2 min, then reconnect | Disconnected warning; buffer replayed, no duplicates |

## 12. Validation plan (T-18.10, feeds the paper, D-60)

| Measure | Method | Reported as |
|---|---|---|
| HR and SpO₂ accuracy | MAX30102 vs a clinical fingertip pulse oximeter, seated and after light exercise, 10–20 people | Bias, RMSE, Bland–Altman limits |
| Fall detection | Scripted falls onto a mattress and daily activities (sit, lie down, bend, jog) | Sensitivity, false alarms per hour of activity |
| Alert latency | Simulator-injected danger signs with timestamps on device and phone | Median and 95th percentile, device → alarm |
| Caregiver push latency | Real alerts to a second phone | Median and 95th percentile |
| False-alarm rate | Real wear during normal days | Alerts per 24 h of wear, by cause |
| ECG pipeline | Owner recordings run through phone and server models | Agreement; quality-check pass rate |

How to run it: `reports/iot/README.md` (protocol and file formats). The phone exports its timing and wear log, `tools/iot/pull_validation.sh` copies it to the Mac, and `heartguard iot validate` writes `reports/iot/validation.md`. Gate M record: `reports/iot/gate_m.md`.

### 12.1 What to expect from the prototype (owner briefing, 2026-11-26)

The device is a **working prototype**, not a medical device. No low-cost sensor system works "100 %"; the project's claim is what T-18.10 measures.

| Expected to work well | Expected limits (true of any low-cost sensor) |
|---|---|
| Heart rate from the fingertip while seated and still | SpO₂ is approximate: the ₹139 module is not medically calibrated |
| Live BLE stream to the Android app, alerts and caregiver push | Readings go wrong during movement (walking, shaking the hand); flagged by signal quality |
| Risk model and website (P0–P17, already built and tested) | Fall detection can raise a false alert on a fast sit-down; the 30-s "I'm OK" countdown covers this |
| 30-second ECG recording shown on screen | Single-lead ECG is a demo and a "possible irregular rhythm" flag, never a diagnosis |

**How the limits are handled:** each part is tested alone first (§3.1a); the device is compared against a clinical fingertip pulse oximeter on **10–20 people**; the measured numbers (for example "HR within ±N bpm of the reference", bias, RMSE, false alarms per day) go into the thesis and the IEEE paper with the limits stated (D-60, D-61). A target of ±5 bpm for seated HR is a goal to report against, not a promise.

## 13. Repository layout added by P18

| Path | Contents |
|---|---|
| `firmware/` | ESP32 firmware (Arduino/PlatformIO), pin map, BLE service |
| `android/` | Kotlin app (Gradle project) |
| `src/heartguard/iot/` | Contract, simulator, risk-mode inputs, alert relay |
| `configs/iot.yaml` | Every threshold, window, countdown and retention value |
| `reports/iot/` | T-18.10 validation results |

## 14. Open points

- OQ-17: SMS / calls to contacts without the app.
- OQ-18: precision of cardiovascular cause of death in the public NHANES file (affects §8 wording).
- Battery ADC pin on the owner's board revision (§3.2), confirmed in T-18.4.
- OQ-20: patentability — prior-art search with the guide before any filing (D-61).

## References

Full entries in [27 §7](27_REFERENCES.md#7-iot-monitoring-p18-added-2026-11-19).

- R-IOT-1 Royal College of Physicians. National Early Warning Score (NEWS) 2, 2017.
- R-IOT-2 WHO. Pulse Oximetry Training Manual, 2011.
- R-IOT-3 American Heart Association. Understanding blood pressure readings (hypertensive crisis ≥ 180 and/or ≥ 120 mmHg).
- R-IOT-4 Bourke AK, O'Brien JV, Lyons GM. Evaluation of a threshold-based tri-axial accelerometer fall detection algorithm. Gait & Posture 2007;26(2):194–199.


## ECG capture verification · 18 December 2026

From Pair, choose Try ECG without a kit. From Live, choose Record a 30-second ECG. The phone requires 375 consecutive frames of 20 samples with a single recording ID. A gap, duplicate, lost connection, invalid ADC value or timeout discards the trace. Firmware stops an interrupted capture to prevent stitching samples across a contact gap. Recording data remain in memory. The app never forwards the ECG result to the emergency engine. See [the external limitations](../reports/ecg/results.md). Phone and kit verification is pending.
