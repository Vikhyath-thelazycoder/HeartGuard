package dev.heartguard.app.data

import android.content.Context
import dev.heartguard.app.contract.VitalsFlag
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.engine.Sign
import java.io.File
import java.time.LocalDate

/**
 * Timing rows for the T-18.10 validation (docs/28 §12). Kept on the phone only, never uploaded, no
 * vital values; removed by "Delete my data". Debug builds export them as CSV for
 * `heartguard iot validate`.
 *
 * Alarm latency without a shared clock: for the kit's live readings, phone time minus kit time is
 * smallest for the fastest Bluetooth delivery. A danger reading's delay is measured against that
 * fastest delivery, so the true device → alarm latency is this value plus the minimum Bluetooth
 * transit (a few tens of ms), which cannot be seen from one clock.
 */
object ValidationLog {
    private const val KEEP = 2000
    private const val KEY_ALARMS = "val_alarms"
    private const val KEY_UPLOADS = "val_uploads"
    private const val KEY_PUSHES = "val_pushes"

    /** One alarm (countdown started): [latencyMs] null for buffered readings and kit events. */
    data class Alarm(val atMs: Long, val sign: String, val demo: Boolean, val latencyMs: Long?)
    data class Upload(val alertId: String, val decidedMs: Long, val uploadedMs: Long, val test: Boolean)
    data class Push(val alertId: String, val serverSentMs: Long, val receivedMs: Long, val test: Boolean)

    private var context: Context? = null
    private val alarms = ArrayDeque<String>()
    private val uploads = ArrayDeque<String>()
    private val pushes = ArrayDeque<String>()

    private var minOffsetMs = Long.MAX_VALUE
    private var lastDeviceMs = -1L

    fun init(context: Context) {
        this.context = context.applicationContext
        val p = prefs() ?: return
        for ((key, list) in listOf(KEY_ALARMS to alarms, KEY_UPLOADS to uploads, KEY_PUSHES to pushes)) {
            list.clear()
            p.getString(key, "")!!.split("\n").filter { it.isNotBlank() }.forEach(list::addLast)
        }
    }

    /** Called with every new reading; tracks the fastest phone − kit time seen since the kit (re)started. */
    @Synchronized
    fun observe(frames: List<VitalsFrame>, nowMs: Long) {
        for (f in frames) {
            if (f.has(VitalsFlag.BUFFERED)) continue // stored while away: arrival time says nothing
            if (f.deviceTimeMs < lastDeviceMs) resetClock() // the kit rebooted
            lastDeviceMs = f.deviceTimeMs
            minOffsetMs = minOf(minOffsetMs, nowMs - f.deviceTimeMs)
        }
    }

    /** A different clock starts (demo begins or ends, kit reboots). */
    @Synchronized
    fun resetClock() {
        minOffsetMs = Long.MAX_VALUE
        lastDeviceMs = -1L
    }

    /** Excess delay of [frame] over the fastest delivery seen, or null when it cannot be told. */
    @Synchronized
    fun latencyOf(frame: VitalsFrame?, nowMs: Long): Long? {
        if (frame == null || frame.has(VitalsFlag.BUFFERED) || minOffsetMs == Long.MAX_VALUE) return null
        return nowMs - (frame.deviceTimeMs + minOffsetMs)
    }

    @Synchronized
    fun alarm(sign: Sign, frame: VitalsFrame?, nowMs: Long, demo: Boolean) =
        add(KEY_ALARMS, alarms, "$nowMs,${sign.key},${if (demo) 1 else 0},${latencyOf(frame, nowMs) ?: ""}")

    @Synchronized
    fun uploaded(alertId: String, decidedMs: Long, uploadedMs: Long, test: Boolean) =
        add(KEY_UPLOADS, uploads, "$alertId,$decidedMs,$uploadedMs,${if (test) 1 else 0}")

    @Synchronized
    fun pushReceived(alertId: String, serverSentMs: Long, receivedMs: Long, test: Boolean) =
        add(KEY_PUSHES, pushes, "$alertId,$serverSentMs,$receivedMs,${if (test) 1 else 0}")

    /** Writes the CSV files `heartguard iot validate` reads into [dir]; returns the files written. */
    @Synchronized
    fun export(dir: File, days: List<DaySummary>): List<File> {
        dir.mkdirs()
        fun write(name: String, header: String, rows: Iterable<String>) =
            File(dir, name).apply { writeText(header + "\n" + rows.joinToString("") { it + "\n" }) }
        return listOf(
            write("app_alarms.csv", "at_ms,sign,demo,latency_ms", alarms),
            write("app_uploads.csv", "alert_id,decided_ms,uploaded_ms,test", uploads),
            write("app_pushes.csv", "alert_id,server_sent_ms,received_ms,test", pushes),
            write(
                "app_wear.csv", "date,wear_hours",
                days.map { "${LocalDate.ofEpochDay(it.day)},${"%.3f".format(java.util.Locale.ROOT, it.wearHours)}" },
            ),
        )
    }

    @Synchronized
    fun clear() {
        alarms.clear(); uploads.clear(); pushes.clear()
        resetClock()
    }

    private fun add(key: String, list: ArrayDeque<String>, row: String) {
        list.addLast(row)
        while (list.size > KEEP) list.removeFirst()
        prefs()?.edit()?.putString(key, list.joinToString("\n"))?.apply()
    }

    private fun prefs() = context?.getSharedPreferences("heartguard", Context.MODE_PRIVATE)
}