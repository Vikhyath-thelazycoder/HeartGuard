# HeartGuard verification matrix · 18 December 2026

The [implementation plan](16_IMPLEMENTATION_PLAN.md) tracks task status. [Gate evidence](../GATES.md) records sign-offs. This matrix distinguishes the checks performed without a phone from the remaining walkthrough.

## Verified checks

| Area | Evidence |
|---|---|
| Web | 99 Vitest tests, Vite build and bundle check. Chrome at 360, 768 and 1280 px. Both pages fit. Sound toggled, reduced-motion navigation moved both ways, blank submission withheld results, and all three demo profiles ran at each width. Ravi and Meena exercised all available What-If inputs. Arjun received no What-If option because of age. Editing age cleared prior results. |
| Android | 55 JVM tests passed with no skips, including an isolated Supabase round trip. Debug APK built. Physical USB walkthrough on Android 17 confirmed both ECG demos, linked contact preservation, simulated vitals, risk horizons and returning to the original readings. Bluetooth checks skipped at owner request. |
| Firebase Android | Build 0.2.3-p20 installed over USB. Initialization, notification permission, local token upsert (HTTP 201) and linked contact verified. Direct Firebase setup notification confirmed on the same phone. No emergency alert sent. |
| Database and firmware | 34 pgTAP tests passed after the hosted grant migration. ESP32-C3 firmware compiled. No firmware was flashed. |
| API and models | 464 Python tests passed. Coverage includes NFHS source integrity and ECG tests. Kotlin, Python and Docker agreed on two examples. See [ECG results](../reports/ecg/results.md). |
| Deployment | [Local container](../deploy/README.md) passed health and ECG replay. Hosted Supabase has three migrations, seven RLS tables and nine policies. Anonymous REST reads of alerts, contacts, profiles and push tokens were denied. Both hosted demo logins, contact acceptance, acknowledgement and resolution passed via REST. The Android cloud build opened on the USB phone. [Render](https://heartguard-api-1zs4.onrender.com) passed HTTPS health, risk, input limits, signature checks and Chrome runs at all three widths. A synthetic TEST alert reached a linked Android 14 caregiver emulator via Vault, Render and Firebase on the first attempt. The caregiver acknowledged and resolved it through the app. Sign-out removed its push token. No location was included. |
| Paper | [Review copy and evidence map](../reports/paper/EVIDENCE.md) prepared. Original drafts preserved. |

## Repeatable local checks

Run from the repository root. Keep real contacts and test accounts separate. Use the Android local integration test only on a disposable Supabase stack because it deletes the two configured test accounts.

```sh
.venv/bin/ruff check src tests tools
.venv/bin/ruff format --check src tests tools
.venv/bin/mypy
.venv/bin/pytest -q -p no:cacheprovider
(cd frontend && npm test && npm run build && npm run check:bundle)
(cd android && JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ./gradlew testDebugUnitTest assembleDebug)
arduino-cli compile --fqbn esp32:esp32:esp32c3 firmware/heartguard_device
supabase test db
```

For the Chrome check, serve the production build with `.venv/bin/heartguard serve`. With Chrome and playwright-core available, run `node frontend/scripts/browser-check.cjs` in a second terminal. Set PORT if using a different local port.

## Full walkthrough and physical follow-up

Record dates, device versions, observed outcomes and failures. The matrix below is a checklist. Only the cases above have been confirmed in this run.

| Journey | Actions and pass conditions |
|---|---|
| Website navigation | Scroll through heart chapters, inspect labels, toggle sound, use reduced motion, keyboard navigation and the fallback without WebGL. Open Model & Data and return. Verify links, focus and readable content. |
| Assessment | Run each demo and manual entry, edit missing and boundary inputs, switch cholesterol and BMI paths, submit, retry and reset. Compare displayed risk, heart age, factors and out-of-range states with API fixtures. Simulate 422, timeout and service failure. |
| Results | Change each available What-If control, compare before and after, restore values, open guidance sources and check emergency information. Keep WHO risk separate from NFHS self-report, simulated research and NHANES mortality. |
| Android entry | Fresh install, choose wearer or caregiver, deny and grant permissions, edit profile, save, restart, sign in, retry invalid OTP and sign out. Check navigation and persistence. |
| Monitoring | Scan, pair, disconnect, reconnect, background, resume and stop. Exercise all demos, sensor off, stale data, low battery and offline recovery. Save valid and invalid cuff readings, confirm or change pressure, switch demo back to personal risk, export validation log. Verify demo isolation. |
| Contacts and alarms | Add, remove, accept, decline and revoke test links. Exercise countdown, cancellation, acknowledgement, map and dial intents with test doubles. Check retry, duplicate suppression, expired links, notification permissions and delivery receipt. Verify deletion and unpairing only on disposable accounts. |
| Physical kit | Compare firmware frames with Android decoding, sequence gaps, sampling rate, timestamps, battery state and reconnection. Repeat alarm and ECG checks on real hardware. Mark unavailable cases blocked. |

## Pending phone and kit

Use the working AD8232 cable and an isolated test account. Verify cancellation, poor contact, interruption, offline use, reconnection and 3–5 paired recordings. Compare matching 250 Hz samples on the local API. Keep raw traces private. Follow the [measurement protocol](../reports/iot/README.md) before reporting accuracy, latency or false alarms. Repeat with two physical test phones for latency, location and offline recovery. Bluetooth retesting is excluded at owner request.
