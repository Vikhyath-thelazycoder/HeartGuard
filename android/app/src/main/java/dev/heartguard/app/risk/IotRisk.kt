package dev.heartguard.app.risk

import dev.heartguard.app.data.BpReading
import dev.heartguard.app.data.DaySummary
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.Profile
import java.time.Instant
import java.time.ZoneId
import kotlin.random.Random

/**
 * IoT risk mode (T-18.9, docs/28 §8): averages from the kit and the cuff, the WHO 10-year risk from
 * the confirmed cuff average, and a trend warning. No function here returns a probability except
 * [risk], and heart rate never reaches it.
 */
object IotRisk {
    /** Kit days with at least [IotConfig.RISK_MIN_WEAR_HOURS] of good readings in the last window. */
    data class DeviceAverages(val goodDays: Int, val restingHr: Double?, val spo2: Double?) {
        val enough: Boolean get() = goodDays >= IotConfig.RISK_MIN_DAYS
    }

    data class BpAverage(val count: Int, val systolic: Double?, val diastolic: Double?) {
        val enough: Boolean get() = count >= IotConfig.RISK_MIN_BP_READINGS
    }

    enum class Direction { RISING, STABLE, IMPROVING, NOT_ENOUGH_DATA }

    data class Signal(val name: String, val unit: String, val before: Double?, val recent: Double?, val direction: Direction)

    /** [score] = how many of the three signs are getting worse (0–3). Never a probability. */
    data class Trend(val score: Int, val overall: Direction, val signals: List<Signal>)

    private fun goodDay(d: DaySummary) = d.wearSeconds >= IotConfig.RISK_MIN_WEAR_HOURS * 3600

    private fun pooled(days: List<DaySummary>, sum: (DaySummary) -> Long, n: (DaySummary) -> Int): Double? {
        val count = days.sumOf(n)
        return if (count == 0) null else days.sumOf(sum).toDouble() / count
    }

    fun device(days: List<DaySummary>, today: Long): DeviceAverages {
        val good = days.filter { it.day in (today - IotConfig.RISK_DEVICE_WINDOW_DAYS + 1)..today && goodDay(it) }
        if (good.size < IotConfig.RISK_MIN_DAYS) return DeviceAverages(good.size, null, null)
        return DeviceAverages(
            good.size,
            pooled(good, { it.restHrSum }, { it.restHrCount }),
            pooled(good, { it.spo2Sum }, { it.spo2Count }),
        )
    }

    fun bp(readings: List<BpReading>, nowMs: Long): BpAverage {
        val from = nowMs - IotConfig.RISK_BP_WINDOW_DAYS * DAY_MS
        val inWindow = readings.filter { it.atMs in from..nowMs }
        if (inWindow.size < IotConfig.RISK_MIN_BP_READINGS) return BpAverage(inWindow.size, null, null)
        return BpAverage(inWindow.size, inWindow.map { it.systolic }.average(), inWindow.map { it.diastolic }.average())
    }

    /** WHO input from the profile and the cuff average the user confirmed. */
    fun whoInput(profile: Profile, confirmedSystolic: Double, cholesterolMgDl: Double?): WhoCvd.Input {
        val m = profile.heightCm / 100.0
        return WhoCvd.Input(
            age = profile.age.toDouble(),
            male = profile.sex.equals("male", ignoreCase = true),
            smoker = profile.smoker,
            sbp = confirmedSystolic,
            bmi = if (m > 0) profile.weightKg / (m * m) else null,
            diabetes = if (cholesterolMgDl != null) profile.diabetes else null,
            cholesterolMmol = cholesterolMgDl?.div(WhoCvd.MG_DL_PER_MMOL),
        )
    }

    /** Refuses to give a number until the minimum cuff readings exist (docs/28 §8). */
    fun risk(profile: Profile, bp: BpAverage, cholesterolMgDl: Double?): WhoCvd.Result? {
        val sbp = bp.systolic ?: return null
        if (!bp.enough) return null
        return WhoCvd.compute(whoInput(profile, sbp, cholesterolMgDl))
    }

    fun trend(days: List<DaySummary>, readings: List<BpReading>, nowMs: Long, zone: ZoneId): Trend {
        val today = Instant.ofEpochMilli(nowMs).atZone(zone).toLocalDate().toEpochDay()
        val recentFrom = today - IotConfig.TREND_RECENT_DAYS + 1
        val baseFrom = today - IotConfig.TREND_BASELINE_DAYS + 1
        val recentDays = days.filter { it.day in recentFrom..today && goodDay(it) }
        val baseDays = days.filter { it.day in baseFrom until recentFrom && goodDay(it) }
        val daysOk = recentDays.size >= IotConfig.TREND_MIN_RECENT_DAYS && baseDays.size >= IotConfig.TREND_MIN_BASELINE_DAYS

        fun dayOf(ms: Long) = Instant.ofEpochMilli(ms).atZone(zone).toLocalDate().toEpochDay()
        val recentBp = readings.filter { dayOf(it.atMs) in recentFrom..today }
        val baseBp = readings.filter { dayOf(it.atMs) in baseFrom until recentFrom }
        val bpOk = recentBp.size >= IotConfig.TREND_MIN_RECENT_BP && baseBp.size >= IotConfig.TREND_MIN_BASELINE_BP

        fun signal(name: String, unit: String, ok: Boolean, before: Double?, recent: Double?, limit: Double, worseIsUp: Boolean): Signal {
            if (!ok || before == null || recent == null) return Signal(name, unit, before, recent, Direction.NOT_ENOUGH_DATA)
            val change = (recent - before) * if (worseIsUp) 1 else -1
            val dir = when {
                change >= limit -> Direction.RISING
                change <= -limit -> Direction.IMPROVING
                else -> Direction.STABLE
            }
            return Signal(name, unit, before, recent, dir)
        }

        val signals = listOf(
            signal("Resting heart rate", "bpm", daysOk,
                pooled(baseDays, { it.restHrSum }, { it.restHrCount }), pooled(recentDays, { it.restHrSum }, { it.restHrCount }),
                IotConfig.TREND_HR_CHANGE_BPM, worseIsUp = true),
            signal("Blood pressure (top)", "mmHg", bpOk,
                baseBp.takeIf { it.isNotEmpty() }?.map { it.systolic }?.average(),
                recentBp.takeIf { it.isNotEmpty() }?.map { it.systolic }?.average(),
                IotConfig.TREND_SBP_CHANGE_MMHG, worseIsUp = true),
            // For oxygen "rising" means getting worse, i.e. SpO₂ falling.
            signal("Oxygen (SpO₂)", "%", daysOk,
                pooled(baseDays, { it.spo2Sum }, { it.spo2Count }), pooled(recentDays, { it.spo2Sum }, { it.spo2Count }),
                IotConfig.TREND_SPO2_CHANGE_PCT, worseIsUp = false),
        )
        val checked = signals.filter { it.direction != Direction.NOT_ENOUGH_DATA }
        val worse = checked.count { it.direction == Direction.RISING }
        val overall = when {
            checked.isEmpty() -> Direction.NOT_ENOUGH_DATA
            worse > 0 -> Direction.RISING
            checked.any { it.direction == Direction.IMPROVING } -> Direction.IMPROVING
            else -> Direction.STABLE
        }
        return Trend(worse, overall, signals)
    }

    const val DAY_MS = 86_400_000L
}

/**
 * Sample data for the demo button: a made-up person with 12 weeks of kit days and cuff readings,
 * resting HR and BP creeping up in the last 2 weeks. Nothing is saved; the user's data is untouched.
 */
object RiskDemo {
    val person = Profile(age = 52, sex = "Male", smoker = true, diabetes = false, heightCm = 170, weightKg = 79)

    fun days(today: Long, seed: Int = 7): List<DaySummary> {
        val r = Random(seed)
        return (0 until IotConfig.TREND_BASELINE_DAYS).mapNotNull { back ->
            if (r.nextInt(10) == 0) return@mapNotNull null // some days the kit was not worn
            val recent = back < IotConfig.TREND_RECENT_DAYS
            val wear = (4 + r.nextInt(6)) * 3600 + r.nextInt(3600)
            val hr = (if (recent) 79.0 else 72.0) + r.nextDouble(-2.0, 2.0)
            val spo2 = (if (recent) 96.6 else 97.2) + r.nextDouble(-0.4, 0.4)
            val restN = wear * 3 / 5
            DaySummary(today - back, wear, (hr * restN).toLong(), restN, (spo2 * wear).toLong(), wear)
        }.sortedBy { it.day }
    }

    fun readings(nowMs: Long, seed: Int = 7): List<BpReading> {
        val r = Random(seed)
        return (0 until IotConfig.TREND_BASELINE_DAYS step 2).map { back ->
            val recent = back < IotConfig.TREND_RECENT_DAYS
            val sys = (if (recent) 137 else 128) + r.nextInt(-4, 5)
            BpReading(nowMs - back * IotRisk.DAY_MS - r.nextLong(3_600_000), sys, sys - 46 + r.nextInt(-3, 4))
        }
    }
}