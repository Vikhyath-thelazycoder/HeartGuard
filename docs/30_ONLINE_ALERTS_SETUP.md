# 30 · Online alerts setup (T-18.7)

How to switch on caregiver alerts: Supabase stores contacts and alerts, a small relay on Render sends the push, and Firebase Cloud Messaging (FCM) delivers it to the caregiver's phone. Design: docs/28 §7 and §9. Without any of this the app still monitors and still rings the alarm. It just tells nobody.

## 1. What goes where

| Value | Where it lives | Secret? |
|---|---|---|
| Supabase URL, anon key | `android/local.properties` (app build) | No. RLS protects the tables |
| Firebase project id, app id, API key, sender id | `android/local.properties` | No. They only identify the app |
| Supabase service key | Render env `HEARTGUARD_SUPABASE_SERVICE_KEY` | **Yes** |
| FCM service-account JSON | Render env `HEARTGUARD_FCM_CREDENTIALS` | **Yes** |
| Relay secret | Render env `HEARTGUARD_RELAY_SECRET` and Supabase Vault | **Yes** |

Secrets never go in the app, in git or in a screenshot. `android/local.properties` and `.env` are gitignored.

## 2. Try it locally first (no accounts)

This checks sign-in, contacts, linking, alerts and "I'm on it" on a real phone. Pushes need Firebase (step 4); until then the caregiver screen reloads every 30 s while it is open.

1. Start Supabase on the Mac: `supabase start`, then `supabase db push --local --skip-vault` and `supabase test db` (34 tests pass). Reserve resets for disposable databases.
2. Note the Mac's Wi-Fi address: `ipconfig getifaddr en0` (for example 192.168.1.3). The phone must be on the same Wi-Fi.
3. Add to `android/local.properties`:

   ```
   heartguard.supabaseUrl=http://192.168.1.3:57421
   heartguard.supabaseAnonKey=<ANON_KEY from `supabase status`>
   ```

4. Build and install the debug app. Debug builds allow plain HTTP for this; release builds do not.
5. Sign in with the test numbers in `supabase/config.toml`. No SMS is sent; the code is always `123456`.
   - Patient phone: type `9000000001`.
   - Caregiver: a second phone, or the Android emulator, with `9000000002`. The emulator reaches the Mac at `http://10.0.2.2:57421`, so it needs a build with that URL.
6. On the patient phone: Live → Emergency contacts → add `9000000002`. On the caregiver: choose "I look after someone", sign in, accept.
7. Patient: turn on "Demo alarms alert my contacts", run a danger demo, let the countdown run out. The caregiver screen shows the TEST alert. Tap "I'm on it": the patient's alarm screen shows "<caregiver name> is on it".

To check the app's own HTTP client against local Supabase without a phone:

```
cd android
./gradlew :app:testDebugUnitTest --tests '*LocalSupabaseTest*' \
  -PlocalSupabase=http://127.0.0.1:57421 -PlocalAnonKey=<ANON_KEY>
```

## 3. Supabase project

1. Create a free project at supabase.com. Pick the Mumbai region (closest to the users).
2. Push the tables: `supabase link --project-ref <ref>`, then `supabase db push`. Review the dry run first. Three migrations set up the schema, pg_net, pg_cron and explicit Data API grants.
3. Phone login: Authentication → Providers → Phone → enable.
   - Real SMS needs a paid provider (Twilio, MessageBird, Textlocal, Vonage). Check its price per SMS to India before choosing.
   - For hosted demos, use private test numbers and random codes with an expiry. Keep automatic confirmation off. Do not use the public local codes from step 2 on a hosted project.
4. Use the project URL and a publishable key for the Android app. Keep the secret key on Render only. The updated clients also support legacy anon and service_role JWT keys.

### Hosted demo · 18 December 2026

The two test logins are in the private Mac file `~/.config/heartguard/demo-logins.txt`. Enter the complete number including +, choose Send code by SMS, then enter the corresponding fixed code. No SMS arrives. Codes expire 17 January 2027 at 13:21 UTC. Rotate them or disable phone authentication after the demo. Use fictional data only.

Both accounts passed OTP verification through the hosted API. The demo caregiver accepted the patient link, acknowledged a synthetic alert and resolved it. No location or device token was attached. The local relay against hosted storage logged `no_token` and rejected a duplicate. The subsequent hosted test reached the Android caregiver emulator through Render and Firebase. Android displayed TEST, acknowledgement and resolution persisted, and sign-out removed the registration. Use two physical devices to measure delivery latency.

## 4. Firebase project

1. Create a project at console.firebase.google.com. Analytics is not needed.
2. Add an Android app with package name `dev.heartguard.app`. Download `google-services.json`, but do **not** put it in the repo. Choose the client matching that package (index 0 below assumes a single app). Copy four values from it into `android/local.properties`:

   ```
   heartguard.firebaseProjectId=<project_info.project_id>
   heartguard.firebaseSenderId=<project_info.project_number>
   heartguard.firebaseAppId=<client[0].client_info.mobilesdk_app_id>
   heartguard.firebaseApiKey=<client[0].api_key[0].current_key>
   ```

3. Gradle generates the Firebase Android resources only when all four fields are present. FirebaseInitProvider initializes the default app. Existing sessions request the current FCM token on startup. Later token rotations arrive through onNewToken. Token registration uses the Supabase project configured in the installed build.
4. The Android JSON cannot authorize the server to send messages. Enable the Firebase Cloud Messaging API, provision a dedicated sender service account with the Firebase Cloud Messaging API Admin role, and store its credentials in Render secrets. Keep private keys out of Android, Git and chat.

### Phone verification · 18 December 2026

Build 0.2.3-p20 started on the connected Android 17 device. The Firebase provider reported success, Android notification permission was granted and the local Supabase Data API returned HTTP 201 for the token upsert. One fresh registration was confirmed without logging its value. The existing linked contact remained visible.

The Firebase HTTP v1 API accepted a validation-only request. The connected phone’s token matched the local registration. A direct, non-emergency setup notification was accepted with HTTP 200 and appeared in the Android notification manager. This bypassed the alert relay and did not contact a caregiver. The hosted debug build was then installed over USB. Cloud token registration requires signing in to the new project. Never reuse the local account token or local alert queue in a cloud project.

## 5. Relay on Render

1. The [hosted demo](https://heartguard-api-1zs4.onrender.com) uses the root Dockerfile on branch heartguard-deploy and the health path /api/health. The Dockerfile installs the Firebase sender dependency.
2. Make a relay secret: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Set four environment variables on the Render service:

   | Variable | Value |
   |---|---|
   | `HEARTGUARD_SUPABASE_URL` | the project URL |
   | `HEARTGUARD_SUPABASE_SERVICE_KEY` | the Supabase secret API key or legacy service_role key |
   | `HEARTGUARD_RELAY_SECRET` | the secret from step 2 |
   | `HEARTGUARD_FCM_CREDENTIALS` | the whole service-account JSON, on one line |

   Until all four are set, `POST /api/iot/alerts/relay` answers 503 and alerts wait in Supabase as `pending`.

4. In the Supabase SQL editor, tell the database where the relay is:

   ```sql
   select vault.create_secret('https://<render-app>.onrender.com/api/iot/alerts/relay', 'heartguard_relay_url');
   select vault.create_secret('<the same relay secret>', 'heartguard_relay_secret');
   ```

The free Render plan sleeps when idle. Delivery can be delayed or fail. Supabase retries every minute until a terminal status or the retry limit. Do not rely on this demo for emergencies.

## 6. App build

With all six `heartguard.*` lines in `android/local.properties`, build the app as usual. The Supabase URL is now `https://<ref>.supabase.co`. A build without them still works offline; the contacts screen says online alerts are not set up.

## 7. Check it end to end

1. Patient phone: sign in, add the caregiver's number, turn on location and "Demo alarms alert my contacts".
2. Caregiver phone: sign in as caregiver, accept, allow notifications.
3. Run the "Pulse stops" demo on the patient phone and do not answer.
4. Expected: the caregiver phone rings with "TEST · <name>: No pulse detected" and an "Open map" button; the patient's alarm screen moves from "Sending…" to "Your emergency contacts were alerted."; "I'm on it" on the caregiver shows on the patient's screen within about 10 s.
5. Note the time from the countdown reaching 0 to the caregiver's notification. That is the contact push latency for T-18.10.

## 8. Troubleshooting

| Symptom | Check |
|---|---|
| "Phone sign-in is not turned on" | Step 3.3 |
| Code never arrives | Real SMS provider set up, or use a test number |
| Patient screen stays on "Notifying your contacts…" | Vault secrets (5.4); Render env (5.3); Render logs for the relay call |
| "no contact has accepted yet" | The caregiver must sign in with exactly the number the patient entered, then accept |
| Caregiver gets nothing, screen shows the alert | Firebase keys in the caregiver's build; notifications allowed; battery saver not blocking the app |
| No location in the alert | Patient turned location on, allowed it, and the kit was being monitored when it fired |
| "Too many alerts in the last hour" | The database allows 10 alerts an hour per patient |
