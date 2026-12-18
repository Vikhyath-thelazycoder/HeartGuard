package dev.heartguard.app.contract

import dev.heartguard.app.data.IotConfig
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** Keeps the app's copy of configs/iot.yaml values in step with the file. */
class IotConfigTest {
    private val yaml = File(File(System.getProperty("repoRoot") ?: "../.."), "configs/iot.yaml").readText()

    private fun value(key: String): Int {
        val m = Regex("""(?m)^\s*$key:\s*(\d+)""").find(yaml) ?: error("$key missing from configs/iot.yaml")
        return m.groupValues[1].toInt()
    }

    /** A value inside a one-line map, e.g. `low_spo2: {max_pct: 91, window_seconds: 30}`. */
    private fun rule(sign: String, key: String): Double {
        val line = Regex("""(?m)^\s*$sign:\s*\{([^}]*)\}""").find(yaml) ?: error("$sign missing from configs/iot.yaml")
        val m = Regex("""\b$key:\s*([0-9.]+)""").find(line.groupValues[1]) ?: error("$sign.$key missing")
        return m.groupValues[1].toDouble()
    }

    @Test
    fun dangerSignLimitsMatchTheYaml() {
        assertEquals(rule("low_spo2", "max_pct"), IotConfig.LOW_SPO2_MAX_PCT.toDouble(), 0.0)
        assertEquals(rule("low_spo2", "window_seconds"), IotConfig.LOW_SPO2_WINDOW_S.toDouble(), 0.0)
        assertEquals(rule("high_hr_rest", "min_bpm"), IotConfig.HIGH_HR_MIN_BPM.toDouble(), 0.0)
        assertEquals(rule("high_hr_rest", "window_seconds"), IotConfig.HIGH_HR_WINDOW_S.toDouble(), 0.0)
        assertEquals(rule("high_hr_rest", "max_motion_g"), IotConfig.HIGH_HR_MAX_MOTION_G, 0.0)
        assertEquals(rule("low_hr", "max_bpm"), IotConfig.LOW_HR_MAX_BPM.toDouble(), 0.0)
        assertEquals(rule("low_hr", "window_seconds"), IotConfig.LOW_HR_WINDOW_S.toDouble(), 0.0)
        assertEquals(rule("no_pulse", "window_seconds"), IotConfig.NO_PULSE_WINDOW_S.toDouble(), 0.0)
        assertEquals(rule("fall", "impact_g"), IotConfig.FALL_IMPACT_G, 0.0)
        assertEquals(rule("fall", "stillness_seconds"), IotConfig.FALL_STILLNESS_S.toDouble(), 0.0)
        assertEquals(rule("fall", "stillness_band_g"), IotConfig.FALL_STILLNESS_BAND_G, 0.0)
        assertEquals(rule("bp_crisis", "systolic_min"), IotConfig.BP_CRISIS_SYSTOLIC_MIN.toDouble(), 0.0)
        assertEquals(rule("bp_crisis", "diastolic_min"), IotConfig.BP_CRISIS_DIASTOLIC_MIN.toDouble(), 0.0)
        assertEquals(rule("bp_low", "systolic_max"), IotConfig.BP_LOW_SYSTOLIC_MAX.toDouble(), 0.0)
        assertEquals(value("countdown_seconds"), IotConfig.COUNTDOWN_SECONDS)
        assertEquals(value("repeat_suppression_minutes"), IotConfig.REPEAT_SUPPRESSION_MINUTES)
    }

    @Test
    fun appConstantsMatchTheYaml() {
        assertEquals(value("signal_quality_min"), IotConfig.SIGNAL_QUALITY_MIN)
        assertEquals(value("battery_low_pct"), IotConfig.BATTERY_LOW_PCT)
        assertEquals(value("battery_critical_pct"), IotConfig.BATTERY_CRITICAL_PCT)
        assertEquals(value("disconnect_seconds"), IotConfig.DISCONNECT_SECONDS)
        assertEquals(value("buffer_minutes"), IotConfig.BUFFER_MINUTES)
        assertEquals(value("ecg_recording_seconds"), IotConfig.ECG_RECORDING_SECONDS)
    }

    private fun number(key: String): Double {
        val m = Regex("""(?m)^\s*$key:\s*([0-9.]+)""").find(yaml) ?: error("$key missing from configs/iot.yaml")
        return m.groupValues[1].toDouble()
    }

    @Test
    fun riskModeMatchesTheYaml() {
        assertEquals(value("summaries_days"), IotConfig.SUMMARIES_DAYS)
        assertEquals(value("min_days"), IotConfig.RISK_MIN_DAYS)
        assertEquals(value("min_wear_hours_per_day"), IotConfig.RISK_MIN_WEAR_HOURS)
        assertEquals(value("device_window_days"), IotConfig.RISK_DEVICE_WINDOW_DAYS)
        assertEquals(number("rest_max_motion_g"), IotConfig.RISK_REST_MAX_MOTION_G, 0.0)
        assertEquals(value("min_bp_readings"), IotConfig.RISK_MIN_BP_READINGS)
        assertEquals(value("bp_window_days"), IotConfig.RISK_BP_WINDOW_DAYS)
        assertEquals(value("recent_days"), IotConfig.TREND_RECENT_DAYS)
        assertEquals(value("baseline_days"), IotConfig.TREND_BASELINE_DAYS)
        assertEquals(value("min_recent_days"), IotConfig.TREND_MIN_RECENT_DAYS)
        assertEquals(value("min_baseline_days"), IotConfig.TREND_MIN_BASELINE_DAYS)
        assertEquals(value("min_recent_bp"), IotConfig.TREND_MIN_RECENT_BP)
        assertEquals(value("min_baseline_bp"), IotConfig.TREND_MIN_BASELINE_BP)
        assertEquals(number("hr_change_bpm"), IotConfig.TREND_HR_CHANGE_BPM, 0.0)
        assertEquals(number("sbp_change_mmhg"), IotConfig.TREND_SBP_CHANGE_MMHG, 0.0)
        assertEquals(number("spo2_change_pct"), IotConfig.TREND_SPO2_CHANGE_PCT, 0.0)
    }
}
