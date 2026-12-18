# IoT validation (T-18.10): how to measure

These steps produce the numbers for docs/28 §12, the thesis and the paper (D-60). Nothing here is estimated: each number in `validation.md` comes from the files below.

Raw files go in `reports/iot/data/`, which git ignores because they hold other people's readings. Only the summary `validation.md` is committed.

## What you need

- The kit and the debug app on your phone (patient)
- A clinical fingertip pulse oximeter, borrowed for a day (the reference)
- 10 to 20 people who agree to take part. Write each one as a code (P01, P02 …), never a name.
- A mattress for the fall trials
- For push timing: a second phone with the app signed in as your caregiver, and the online accounts from docs/30

## 1. Accuracy (oximeter.csv)

Copy `templates/oximeter.csv` to `data/oximeter.csv`. For each person:

1. **Seated.** Sit for 2 minutes. Put the kit on one index finger and the reference oximeter on the other. When both have been steady for 30 seconds, write down both heart rates and both SpO₂ values at the same moment. Take 3 readings a minute apart, one row each, with condition `seated`.
2. **After light exercise.** Do 1 minute of stairs or 20 squats, then repeat step 1 straight away, with condition `exercise`.

Leave a value blank if a device shows nothing. Example row: `P01,seated,72,71,97,98`.

## 2. Falls (falls.csv and test_days.txt)

Copy `templates/falls.csv` to `data/falls.csv`. Wear the kit as usual and keep the app on Live.

- **Falls.** Do 10 falls onto the mattress (forward, backward, left, right), then lie still for 25 seconds. Write one row per fall: `is_fall` 1, `alarm` 1 if the alarm started, otherwise 0. Tap "I'm OK" each time.
- **Daily activities.** Do 10 minutes each of: sitting down fast, lying down, bending to pick something up, walking, and jogging on the spot. Write one row per activity: `is_fall` 0, `alarm` 1 if any alarm went off, and `minutes`.

Add the date of these tests to `data/test_days.txt` (copy from templates), so they don't count as false alarms in normal wear.

Alarm timing (kit reading to alarm) is recorded by the app on its own during these trials.

## 3. Caregiver push timing

This needs the online accounts (docs/30). With the second phone signed in as your caregiver, let 5 to 10 test alarms run out (don't tap "I'm OK"). Demo alarms count if you turn on "send demo alerts to contacts". Mark each one resolved afterwards.

## 4. Normal wear (false alarms)

Wear the kit at least 4 hours a day on as many normal days as you can (aim for 7), with no tests on those days. Every alarm on these days counts as a false alarm, because you were well.

## 5. Collect and build the report

1. On each phone, go to Live, then Demo, and tap **Export validation log**.
2. Connect the phone by USB and run, from the project folder:

   ```bash
   tools/iot/pull_validation.sh patient      # your phone
   tools/iot/pull_validation.sh caregiver    # the second phone
   ```

   With both phones connected, add the serial from `adb devices` as a second argument.
3. Build the report:

   ```bash
   .venv/bin/heartguard iot validate
   ```

   This writes `reports/iot/validation.md`, which lists any file that is still missing.

## Limits to state in the report

One kit, a small group, an uncalibrated SpO₂ module, and readings taken seated and after light exercise only. Alarm timing is measured from the fastest Bluetooth delivery in the session, so the true value is a few tens of milliseconds higher. Online timings compare clocks set by network time.

## Testing the pipeline with fake data

To try the steps before you measure anything:

    .venv/bin/python tools/iot/make_fake_validation.py
    .venv/bin/heartguard iot validate --data reports/iot/fake/data --out reports/iot/fake

This writes invented numbers to `reports/iot/fake/` (git ignores the folder). The report there is headed **FAKE DATA**, and the command refuses to write fake data to `reports/iot/validation.md`. Never cite these numbers.
