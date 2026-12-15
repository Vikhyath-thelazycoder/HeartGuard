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

1. Start Supabase on the Mac: `supabase start`, then `supabase db reset` and `supabase test db` (27 tests pass).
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
2. Push the tables: `supabase link --project-ref <ref>`, then `supabase db push`. This runs both migrations, including pg_net and pg_cron.
3. Phone login: Authentication → Providers → Phone → enable.
   - Real SMS needs a paid provider (Twilio, MessageBird, Textlocal, Vonage). Check its price per SMS to India before choosing.
   - For the college demo, add test phone numbers with fixed codes in the same settings page, as in step 2. Supabase may still ask for provider details before phone login can be switched on; check what the dashboard asks for at setup time.
4. Copy from Project Settings → API: the project URL, the anon key (goes in the app) and the service_role key (Render only).

## 4. Firebase project

1. Create a project at console.firebase.google.com. Analytics is not needed.
2. Add an Android app with package name `dev.heartguard.app`. Download `google-services.json`, but do **not** put it in the repo. Copy four values from it into `android/local.properties`:

   ```
   heartguard.firebaseProjectId=<project_info.project_id>
   heartguard.firebaseSenderId=<project_info.project_number>
   heartguard.firebaseAppId=<client[0].client_info.mobilesdk_app_id>
   heartguard.firebaseApiKey=<client[0].api_key[0].current_key>
   ```

3. Project settings → Service accounts → Generate new private key. That JSON file is a secret: it goes into Render (step 5) and nowhere else. Delete the downloaded copy afterwards.

## 5. Relay on Render

1. The API service must be installed with the online extra: `pip install ".[online]"`.
2. Make a relay secret: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Set four environment variables on the Render service:

   | Variable | Value |
   |---|---|
   | `HEARTGUARD_SUPABASE_URL` | the project URL |
   | `HEARTGUARD_SUPABASE_SERVICE_KEY` | the service_role key |
   | `HEARTGUARD_RELAY_SECRET` | the secret from step 2 |
   | `HEARTGUARD_FCM_CREDENTIALS` | the whole service-account JSON, on one line |

   Until all four are set, `POST /api/iot/alerts/relay` answers 503 and alerts wait in Supabase as `pending`.

4. In the Supabase SQL editor, tell the database where the relay is:

   ```sql
   select vault.create_secret('https://<render-app>.onrender.com/api/iot/alerts/relay', 'heartguard_relay_url');
   select vault.create_secret('<the same relay secret>', 'heartguard_relay_secret');
   ```

The free Render plan sleeps when idle. The first alert after a quiet spell can take up to a minute: Supabase retries every minute (pg_cron) until the relay answers.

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
