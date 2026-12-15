package dev.heartguard.app.engine

import dev.heartguard.app.contract.EventFrame
import dev.heartguard.app.contract.EventType
import dev.heartguard.app.contract.VitalsFlag
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.data.IotConfig
import kotlin.math.abs

/**
 * What the engine can report (docs/28 §6). Danger signs start the "I'm OK" countdown; warnings are
 * shown to the user only. [rank] orders danger signs: a higher one re-alerts inside the suppression time.
 */
enum class Sign(val danger: Boolean, val rank: Int, val key: String, val label: String) {
    FALL(true, 1, "fall", "Fall and no movement"),
    LOW_SPO2(true, 2, "low_spo2", "Very low oxygen"),
    HIGH_HR_REST(true, 2, "high_hr_rest", "Very high heart rate at rest"),
    LOW_HR(true, 2, "low_hr", "Very low heart rate"),
    NO_PULSE(true, 3, "no_pulse", "No pulse detected"),
    SENSOR_OFF(false, 0, "sensor_off", "Sensor off"),
    LOW_BATTERY(false, 0, "low_battery", "Kit battery low"),
    DISCONNECTED(false, 0, "disconnected", "Kit disconnected"),
}

sealed interface EngineOutput {
    /** A danger sign confirmed at phone time [atMs]. */
    data class Danger(val sign: Sign, val atMs: Long) : EngineOutput
    data class WarningOn(val sign: Sign, val atMs: Long) : EngineOutput
    data class WarningOff(val sign: Sign, val atMs: Long) : EngineOutput
}

/**
 * The on-phone emergency engine (T-18.6). Feed it every frame from the kit with the phone time it
 * arrived, and call [onTick] about once a second. It has no Android dependencies and works offline.
 *
 * Rules use the kit's clock (device_time_ms) so a burst of buffered readings is judged on the times
 * they were measured. "Sustained" means every valid reading in the window meets the rule (docs/28 §6.1);
 * a reading is valid when contact = 1 and signal quality ≥ the cut-off. A sensor that comes off is a
 * warning, never an emergency (§6.2).
 */
class EmergencyEngine {
    private val frames = ArrayDeque<VitalsFrame>()
    private var lastSeq = -1L
    private var lastDeviceMs = -1L
    private var lastArrivalMs = 0L
    private var fallAtDeviceMs: Long? = null
    private var sensorOffAtDeviceMs = -1L
    private val warnings = mutableSetOf<Sign>()
    private val lastRaisedMs = mutableMapOf<Sign, Long>()

    val activeWarnings: Set<Sign> get() = warnings.toSet()

    fun onVitals(f: VitalsFrame, nowMs: Long): List<EngineOutput> {
        val out = mutableListOf<EngineOutput>()
        lastArrivalMs = nowMs
        if (warnings.remove(Sign.DISCONNECTED)) out += EngineOutput.WarningOff(Sign.DISCONNECTED, nowMs)

        val reboot = !f.has(VitalsFlag.BUFFERED) && f.seq < lastSeq && f.deviceTimeMs < lastDeviceMs
        if (reboot) {
            frames.clear(); fallAtDeviceMs = null; sensorOffAtDeviceMs = -1L
        } else if (f.seq <= lastSeq) {
            return out // already seen, or an older buffered reading: history only, not judged again
        }
        lastSeq = f.seq
        lastDeviceMs = f.deviceTimeMs
        frames.addLast(f)
        while (frames.isNotEmpty() && f.deviceTimeMs - frames.first().deviceTimeMs > KEEP_MS) frames.removeFirst()

        warning(out, Sign.SENSOR_OFF, !f.contact, nowMs)
        val batteryOn = Sign.LOW_BATTERY in warnings
        warning(
            out, Sign.LOW_BATTERY,
            if (batteryOn) f.batteryPct <= IotConfig.BATTERY_LOW_PCT + BATTERY_HYSTERESIS else f.batteryPct <= IotConfig.BATTERY_LOW_PCT,
            nowMs,
        )

        checkFall(f, nowMs, out)
        if (sustained(IotConfig.LOW_SPO2_WINDOW_S) { it.spo2Pct in 1..IotConfig.LOW_SPO2_MAX_PCT }) raise(out, Sign.LOW_SPO2, nowMs)
        if (sustained(IotConfig.HIGH_HR_WINDOW_S) { it.hrBpm >= IotConfig.HIGH_HR_MIN_BPM && it.motionG <= IotConfig.HIGH_HR_MAX_MOTION_G }) {
            raise(out, Sign.HIGH_HR_REST, nowMs)
        }
        if (sustained(IotConfig.LOW_HR_WINDOW_S) { it.hrBpm in 1..IotConfig.LOW_HR_MAX_BPM }) raise(out, Sign.LOW_HR, nowMs)
        if (noPulse()) raise(out, Sign.NO_PULSE, nowMs)
        return out
    }

    fun onEvent(e: EventFrame, nowMs: Long): List<EngineOutput> {
        val out = mutableListOf<EngineOutput>()
        lastArrivalMs = nowMs
        when (e.type) {
            EventType.SENSOR_OFF -> {
                sensorOffAtDeviceMs = e.deviceTimeMs
                warning(out, Sign.SENSOR_OFF, true, nowMs)
            }
            EventType.LOW_BATTERY -> warning(out, Sign.LOW_BATTERY, true, nowMs)
            EventType.FALL_CANDIDATE -> if (e.value >= IotConfig.FALL_IMPACT_G * 100 && fallAtDeviceMs == null) fallAtDeviceMs = e.deviceTimeMs
            else -> Unit
        }
        return out
    }

    /** Disconnect warning: nothing from the kit for longer than the configured time. */
    fun onTick(nowMs: Long): List<EngineOutput> {
        val out = mutableListOf<EngineOutput>()
        if (lastArrivalMs > 0 && nowMs - lastArrivalMs > IotConfig.DISCONNECT_SECONDS * 1000L) {
            warning(out, Sign.DISCONNECTED, true, nowMs)
        }
        return out
    }

    private fun valid(f: VitalsFrame) = f.contact && f.signalQuality >= IotConfig.SIGNAL_QUALITY_MIN

    /**
     * True when the valid readings, newest first, meet [meets] back over [windowS] seconds with no valid
     * reading breaking the run, and at least half the seconds in the window had a valid reading.
     */
    private fun sustained(windowS: Int, meets: (VitalsFrame) -> Boolean): Boolean {
        val newest = frames.lastOrNull() ?: return false
        if (!valid(newest) || !meets(newest)) return false
        var count = 0
        for (i in frames.indices.reversed()) {
            val f = frames[i]
            if (!valid(f)) continue
            if (!meets(f)) return false
            count++
            if (newest.deviceTimeMs - f.deviceTimeMs >= (windowS - 1) * 1000L) return count * 2 >= windowS
        }
        return false
    }

    /**
     * No valid beat for the window while contact stays 1, a good reading just before, and no sensor-off
     * event since then (docs/28 §6.1, §6.2).
     */
    private fun noPulse(): Boolean {
        val newest = frames.lastOrNull() ?: return false
        var i = frames.size - 1
        while (i >= 0 && frames[i].contact && frames[i].hrBpm == 0) i--
        if (i < 0 || i == frames.size - 1) return false
        val before = frames[i]
        val runStart = frames[i + 1]
        return valid(before) && before.hrBpm > 0 &&
            newest.deviceTimeMs - runStart.deviceTimeMs >= (IotConfig.NO_PULSE_WINDOW_S - 1) * 1000L &&
            sensorOffAtDeviceMs < before.deviceTimeMs
    }

    /** Impact ≥ the limit, then the body stays within the stillness band for the stillness time. */
    private fun checkFall(f: VitalsFrame, nowMs: Long, out: MutableList<EngineOutput>) {
        val impact = f.has(VitalsFlag.FALL_CANDIDATE) && f.motionG >= IotConfig.FALL_IMPACT_G
        val start = fallAtDeviceMs
        when {
            impact -> fallAtDeviceMs = f.deviceTimeMs // a new impact restarts the stillness clock
            start == null || f.deviceTimeMs <= start -> Unit
            abs(f.motionG - 1.0) > IotConfig.FALL_STILLNESS_BAND_G -> fallAtDeviceMs = null // got up and moved
            f.deviceTimeMs - start >= IotConfig.FALL_STILLNESS_S * 1000L -> {
                fallAtDeviceMs = null
                raise(out, Sign.FALL, nowMs)
            }
        }
    }

    /** Suppresses a repeat within the suppression time unless the new sign is more severe. */
    private fun raise(out: MutableList<EngineOutput>, sign: Sign, nowMs: Long) {
        val windowMs = IotConfig.REPEAT_SUPPRESSION_MINUTES * 60_000L
        val recent = lastRaisedMs.filterValues { nowMs - it < windowMs }.keys
        if (recent.any { it == sign || it.rank >= sign.rank }) return
        lastRaisedMs[sign] = nowMs
        out += EngineOutput.Danger(sign, nowMs)
    }

    private fun warning(out: MutableList<EngineOutput>, sign: Sign, on: Boolean, nowMs: Long) {
        if (on && warnings.add(sign)) out += EngineOutput.WarningOn(sign, nowMs)
        if (!on && warnings.remove(sign)) out += EngineOutput.WarningOff(sign, nowMs)
    }

    private companion object {
        const val KEEP_MS = 180_000L
        const val BATTERY_HYSTERESIS = 5
    }
}
