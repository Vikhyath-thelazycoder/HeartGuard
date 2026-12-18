# Gate M — IoT live monitoring: security, privacy and safety (T-18.11)

> The kit and app show when a vital sign is out of range. They do not predict or diagnose a heart attack. Oxygen readings are not yet checked against a clinical oximeter (T-18.10).

**Status: NOT MET yet. GM1–GM3 pass (checked 2026-12-18). GM5 approved by the owner on 2026-12-18. GM4 waits for the owner's measurements (T-18.10).**

## 1. Automated checks (GATES.md)

| Check | What it covers | Result 2026-12-18 |
|---|---|---|
| GM1 | Python: BLE contract, simulator scenarios, validation maths, alert relay (HMAC secret, forged and replayed calls refused), Android privacy source checks, Android banned wording | 91 passed |
| GM2 | Supabase pgTAP: row-level security for patient, caregiver, second caregiver, stranger and anon; retention; Delete my data | 30 of 30 passed |
| GM3 | Android unit tests and debug build: emergency engine, contract vectors, config matches the yaml, alert outbox, WHO engine against all 2,100 chart cells, IoT risk and trend, validation log | all passed, APK built |
| GM4 | `reports/iot/validation.md` has no "not measured yet" left | waiting for T-18.10 |
| GM5 | Owner approval of this record | approved 2026-12-18 |

## 2. Security

| Threat (docs/28 §10) | Control | Proof |
|---|---|---|
| A stranger reads someone's alerts, contacts or summaries | Row-level security on every table; anon has no access | pgTAP, GM2 |
| A caregiver sees a patient who never added them | Caregiver rows need the patient's contact row and an accepted link | pgTAP, GM2 |
| Someone calls the relay to push a fake alert | The trigger signs the call with a secret kept in the Supabase vault and on Render; the relay reads the alert itself with the service key | `tests/online/test_relay.py`, GM1 |
| Flooding alerts | At most 10 alerts per patient per hour; the server sets `sent_at` itself | schema trigger, pgTAP |
| Keys in git | Service and FCM keys only in Render environment variables; secret scan in `tests/security` | `test_repo_hygiene.py` |
| Replayed buffered kit data | Sequence numbers; a resent buffer is not counted twice | Android tests, GM3 |

## 3. Privacy and consent

- **Three separate opt-ins.** Monitoring consent at onboarding. Online sharing has its own tick box on the Contacts screen, which must be ticked before the patient can sign in and add contacts. Caregivers tick two boxes ("alerts can be late or missed" and "my name and number are stored online"). Monitoring never starts before the first consent.
- **Minimum data online.** Only alerts (sign, time, location, countdown result) and daily summaries. Raw 1 Hz readings stay on the phone.
- **No vital values or location in logs.** Checked on every `Log.*` call in the app (GM1).
- **Validation export stays private.** It goes to the app's own storage and leaves the phone only through `adb run-as` on the owner's Mac. Raw files from other people are gitignored (`reports/iot/data/`).

## 4. Retention

| Where | What | Kept for | Enforced by |
|---|---|---|---|
| Supabase | alerts | 2 years | `apply_retention()`, daily by pg_cron at 03:17; tested in GM2 |
| Supabase | daily summaries | 365 days | same |
| Phone | daily summaries | 365 days | `DailySummaries`; Android tests |
| Phone | validation log | last 2,000 rows each | `ValidationLog`; Android tests |

## 5. Delete my data

The app deletes the online account first. If that fails, it stops and says so, and the phone keeps its data so the user can try again. Once the online delete works it clears every store on the phone: settings and profile, sign-in, alert outbox, live readings, blood pressure, daily summaries and the validation log. Online, deleting the account removes the person's alerts, contacts, devices and summaries by cascade, and unlinks them from patients they were a caregiver for. Covered by pgTAP (GM2) and by a source check that every phone store is cleared after the online delete (GM1).

## 6. Safety wording

- Live alarms, pushes and notifications say which vital sign is out of range. A test makes sure the alarm, outbox, push and service code never mention heart attacks or prediction (GM1).
- Onboarding says the app "cannot predict or diagnose a heart attack" (GM1).
- The whole app passes the same banned-wording list as the website (`configs/safety.yaml`, GM1).
- The IoT risk screen shows the WHO 10-year risk only after at least 3 blood-pressure readings, and only after the user confirms the average. It says the number describes 100 people with the same values, not this person. Trends are shown as rising, stable or improving, never as a probability (D-62).

## 7. Owner check before approving (GM5)

On the phone, with the new debug APK:

1. Fresh install: onboarding shows the limits text and nothing runs before you agree.
2. Contacts: signing in to share alerts needs the tick box.
3. Live → "IoT risk": "Try demo" shows a risk and a trend; "Back to my data" returns to your own readings.
4. Demo alarm: the alarm and the caregiver push say the vital sign, and the push is marked TEST.
5. Delete my data: you land on the role screen; open the app again and confirm the contacts, readings and blood pressure are gone.

Then write "I approve gate M" and the date in GATES.md GM5.

### 7.1 Phone check, 2026-12-18 (owner's phone, debug build f34e31f)

| Step | Result |
|---|---|
| 1. Onboarding on a fresh install | Not run: it needs the app's data wiped, which would remove the owner's local test sign-in and linked contact. Covered by the routing code and the wording test (GM1). |
| 2. Contacts | Signed in, so the sharing consent was already given. The add form only adds after a name and number are typed; a test entry was typed and left without adding, and the online contact list still held only the existing contact. |
| 3. IoT risk | With the owner's data: "not enough data" for the kit, cuff and trend. "Try demo": 6 of 7 days worn, resting HR 79 bpm, SpO₂ 96.7 %, BP 138/91 from 4 readings; after "Yes, use 138 mmHg": **10 %, band 10 % to <20 %**, WHO BMI-based model text, trend **Rising (2 of 3 signs)**: HR 72 → 79, SBP 128 → 138, SpO₂ 97.2 → 96.6 (stable). "Back to my data" returned the owner's own empty readings. No crash. |
| 4. Demo alarm ("Pulse stops") | Alarm, countdown, then "Alert: No pulse detected. TEST alert… Your location was attached." Stored online as `no_pulse`, `is_test = true`, with location. No heart-attack wording. The caregiver push was not sent: relay status stayed `pending` because the Render relay is not set up yet (T-18.7 accounts). Marked resolved afterwards. |
| 5. Delete my data | Not run on the phone: it deletes the owner's account. Covered by pgTAP (GM2) and the source check (GM1). |

Owner approval: "approved" (2026-12-18), given in the session after GM1–GM3 passed.

## 8. Known limits

- The ECG (AD8232) is not tested: the cable is faulty. The battery is not fitted. Gate M covers what runs today.
- Online accounts (Supabase cloud, Firebase, Render) are not created yet. GM2 runs on the local Supabase stack, which uses the same migrations.
- Alert timing and false-alarm numbers come only from T-18.10 (GM4).
