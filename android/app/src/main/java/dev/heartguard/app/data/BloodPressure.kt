package dev.heartguard.app.data

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** One reading typed in from a home BP cuff (docs/28 §6.1, T-18.8). */
data class BpReading(val atMs: Long, val systolic: Int, val diastolic: Int)

enum class BpAdvice { CRISIS, LOW, NONE }

/**
 * The two cuff rules in configs/iot.yaml. Advice on screen only: BP never starts the countdown,
 * because it is typed in, not measured live (docs/28 §6.1).
 */
fun bpAdvice(systolic: Int, diastolic: Int): BpAdvice = when {
    systolic >= IotConfig.BP_CRISIS_SYSTOLIC_MIN || diastolic >= IotConfig.BP_CRISIS_DIASTOLIC_MIN -> BpAdvice.CRISIS
    systolic <= IotConfig.BP_LOW_SYSTOLIC_MAX -> BpAdvice.LOW
    else -> BpAdvice.NONE
}

/** Null when the pair is a plausible cuff reading, else the reason it is refused. */
fun bpInputProblem(systolic: Int?, diastolic: Int?): String? = when {
    systolic == null || diastolic == null -> "Type both numbers."
    systolic !in 60..260 -> "Top number (systolic) should be between 60 and 260."
    diastolic !in 30..160 -> "Bottom number (diastolic) should be between 30 and 160."
    diastolic >= systolic -> "The top number must be higher than the bottom number."
    else -> null
}

/** Last [KEEP] cuff readings, newest first, kept on the phone only. */
object BpStore {
    private const val KEEP = 30
    private const val KEY = "bp_readings"
    private val _readings = MutableStateFlow<List<BpReading>>(emptyList())
    val readings: StateFlow<List<BpReading>> = _readings.asStateFlow()

    fun load(context: Context) {
        val raw = prefs(context).getString(KEY, "") ?: ""
        _readings.value = raw.split(";").mapNotNull { item ->
            val parts = item.split(":")
            if (parts.size != 3) return@mapNotNull null
            val at = parts[0].toLongOrNull()
            val sys = parts[1].toIntOrNull()
            val dia = parts[2].toIntOrNull()
            if (at == null || sys == null || dia == null) null else BpReading(at, sys, dia)
        }
    }

    fun add(context: Context, r: BpReading) {
        _readings.value = (listOf(r) + _readings.value).take(KEEP)
        prefs(context).edit()
            .putString(KEY, _readings.value.joinToString(";") { "${it.atMs}:${it.systolic}:${it.diastolic}" })
            .apply()
    }

    /** "Delete my data": the prefs file itself is cleared by [AppPrefs.clearAll]. */
    fun clear() { _readings.value = emptyList() }

    private fun prefs(context: Context) = context.getSharedPreferences("heartguard", Context.MODE_PRIVATE)
}
