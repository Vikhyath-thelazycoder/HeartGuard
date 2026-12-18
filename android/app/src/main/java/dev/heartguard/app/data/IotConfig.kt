package dev.heartguard.app.data

/**
 * Values from configs/iot.yaml that the app needs (docs/28). The yaml is the single source of truth;
 * IotConfigTest fails if these drift from it.
 */
object IotConfig {
    const val SIGNAL_QUALITY_MIN = 40
    const val BATTERY_LOW_PCT = 15
    const val BATTERY_CRITICAL_PCT = 5
    const val DISCONNECT_SECONDS = 30
    const val BUFFER_MINUTES = 30
    const val ECG_RECORDING_SECONDS = 30

    // danger_signs (docs/28 §6.1)
    const val LOW_SPO2_MAX_PCT = 91
    const val LOW_SPO2_WINDOW_S = 30
    const val HIGH_HR_MIN_BPM = 131
    const val HIGH_HR_WINDOW_S = 60
    const val HIGH_HR_MAX_MOTION_G = 1.3
    const val LOW_HR_MAX_BPM = 40
    const val LOW_HR_WINDOW_S = 30
    const val NO_PULSE_WINDOW_S = 10
    const val FALL_IMPACT_G = 2.5
    const val FALL_STILLNESS_S = 20
    const val FALL_STILLNESS_BAND_G = 0.1
    const val BP_CRISIS_SYSTOLIC_MIN = 180   // cuff entry: advice on screen only, never the countdown
    const val BP_CRISIS_DIASTOLIC_MIN = 120
    const val BP_LOW_SYSTOLIC_MAX = 90

    const val COUNTDOWN_SECONDS = 30
    const val REPEAT_SUPPRESSION_MINUTES = 10

    const val SUMMARIES_DAYS = 365          // retention.summaries_days

    // risk_mode (T-18.9, docs/28 §8)
    const val RISK_MIN_DAYS = 3
    const val RISK_MIN_WEAR_HOURS = 4
    const val RISK_DEVICE_WINDOW_DAYS = 7
    const val RISK_REST_MAX_MOTION_G = 1.15
    const val RISK_MIN_BP_READINGS = 3
    const val RISK_BP_WINDOW_DAYS = 7
    const val TREND_RECENT_DAYS = 14
    const val TREND_BASELINE_DAYS = 84
    const val TREND_MIN_RECENT_DAYS = 3
    const val TREND_MIN_BASELINE_DAYS = 14
    const val TREND_MIN_RECENT_BP = 3
    const val TREND_MIN_BASELINE_BP = 3
    const val TREND_HR_CHANGE_BPM = 5.0
    const val TREND_SBP_CHANGE_MMHG = 5.0
    const val TREND_SPO2_CHANGE_PCT = 2.0
}
