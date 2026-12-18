package dev.heartguard.app.data

import android.content.Context
import dev.heartguard.app.contract.VitalsFrame
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.time.Instant
import java.time.ZoneId

/**
 * One day of kit readings, reduced to sums (docs/28 §9.1 daily_summaries). Raw 1 Hz readings are
 * not kept; these sums feed the IoT risk screen (T-18.9). [day] is the local epoch day.
 */
data class DaySummary(
    val day: Long,
    val wearSeconds: Int = 0,
    val restHrSum: Long = 0,
    val restHrCount: Int = 0,
    val spo2Sum: Long = 0,
    val spo2Count: Int = 0,
) {
    val restingHr: Double? get() = if (restHrCount == 0) null else restHrSum.toDouble() / restHrCount
    val spo2: Double? get() = if (spo2Count == 0) null else spo2Sum.toDouble() / spo2Count
    val wearHours: Double get() = wearSeconds / 3600.0

    /** Adds one 1 Hz reading. Worn = finger on and signal good; resting = worn and the hand still. */
    fun plus(f: VitalsFrame): DaySummary {
        val worn = f.contact && f.signalQuality >= IotConfig.SIGNAL_QUALITY_MIN
        if (!worn) return this
        val rest = f.hrBpm > 0 && f.motionG <= IotConfig.RISK_REST_MAX_MOTION_G
        val spo2 = f.spo2Pct > 0
        return copy(
            wearSeconds = wearSeconds + 1,
            restHrSum = restHrSum + if (rest) f.hrBpm else 0,
            restHrCount = restHrCount + if (rest) 1 else 0,
            spo2Sum = spo2Sum + if (spo2) f.spo2Pct else 0,
            spo2Count = spo2Count + if (spo2) 1 else 0,
        )
    }

    fun encode() = "$day:$wearSeconds:$restHrSum:$restHrCount:$spo2Sum:$spo2Count"

    companion object {
        fun decode(s: String): DaySummary? {
            val p = s.split(":").map { it.toLongOrNull() ?: return null }
            if (p.size != 6) return null
            return DaySummary(p[0], p[1].toInt(), p[2], p[3].toInt(), p[4], p[5].toInt())
        }
    }
}

/** Adds [frames] (received at [atMs]) to [days], keeping the last [IotConfig.SUMMARIES_DAYS] days. */
fun addToSummaries(days: List<DaySummary>, frames: List<VitalsFrame>, atMs: Long, zone: ZoneId): List<DaySummary> {
    if (frames.isEmpty()) return days
    val today = Instant.ofEpochMilli(atMs).atZone(zone).toLocalDate().toEpochDay()
    val byDay = days.associateBy { it.day }.toMutableMap()
    var d = byDay[today] ?: DaySummary(today)
    for (f in frames) d = d.plus(f)
    byDay[today] = d
    return byDay.values.filter { it.day > today - IotConfig.SUMMARIES_DAYS }.sortedBy { it.day }
}

/** Daily sums kept on the phone (retention.summaries_days). Kit readings only, never demo ones. */
object DailySummaries {
    private const val KEY = "daily_summaries"
    private const val FLUSH_EVERY = 60 // readings; at most a minute is lost if the app is killed

    private val _days = MutableStateFlow<List<DaySummary>>(emptyList())
    val days: StateFlow<List<DaySummary>> = _days.asStateFlow()

    private var context: Context? = null
    private var unsaved = 0

    fun init(context: Context) {
        this.context = context.applicationContext
        val raw = prefs()?.getString(KEY, "") ?: ""
        _days.value = raw.split(";").mapNotNull(DaySummary::decode).sortedBy { it.day }
    }

    @Synchronized
    fun record(frames: List<VitalsFrame>, atMs: Long = System.currentTimeMillis()) {
        _days.value = addToSummaries(_days.value, frames, atMs, ZoneId.systemDefault())
        unsaved += frames.size
        if (unsaved >= FLUSH_EVERY) flush()
    }

    @Synchronized
    fun flush() {
        unsaved = 0
        prefs()?.edit()?.putString(KEY, _days.value.joinToString(";") { it.encode() })?.apply()
    }

    /** "Delete my data": the prefs file itself is cleared by [AppPrefs.clearAll]. */
    @Synchronized
    fun clear() {
        unsaved = 0
        _days.value = emptyList()
    }

    private fun prefs() = context?.getSharedPreferences("heartguard", Context.MODE_PRIVATE)
}