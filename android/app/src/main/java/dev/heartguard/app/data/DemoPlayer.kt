package dev.heartguard.app.data

import android.content.Context
import android.content.pm.ApplicationInfo
import dev.heartguard.app.contract.EventFrame
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.engine.Emergency
import kotlinx.coroutines.Job
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONObject

/**
 * Debug builds only: replays a simulator scenario (tests/fixtures/iot/scenarios.json, seed 0) through
 * the real repository and emergency engine in real time, so the screens and the alarm can be shown
 * without the kit (T-18.8). Kit readings are ignored while a demo runs.
 */
object DemoPlayer {
    private const val ASSET = "scenarios.json"

    /** Scenarios worth showing, with plain names. */
    val SHOWN = linkedMapOf(
        "normal_rest" to "Normal, sitting",
        "fall_still" to "Fall, then no movement",
        "flatline" to "Pulse stops",
        "spo2_fall" to "Oxygen falls",
        "hr_rise_rest" to "Heart rate jumps at rest",
        "finger_removed" to "Finger removed",
        "exercise" to "Exercise (no alarm)",
    )

    private var job: Job? = null
    private val scope = MainScope() // outlives the screen: a demo keeps running if the user leaves it

    fun available(context: Context): Boolean =
        (context.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0 &&
            runCatching { context.assets.open(ASSET).close() }.isSuccess

    fun start(context: Context, scenario: String) {
        stop()
        val deliveries = load(context, scenario)
        MonitorRepository.beginDemo(SHOWN[scenario] ?: scenario)
        Emergency.restartEngine()
        var me: Job? = null
        me = scope.launch {
            try {
                val t0 = System.currentTimeMillis()
                for ((atS, channel, hex) in deliveries) {
                    val wait = t0 + (atS * 1000).toLong() - System.currentTimeMillis()
                    if (wait > 0) delay(wait)
                    val bytes = ByteArray(hex.length / 2) { hex.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
                    if (channel == "event") MonitorRepository.addEvent(EventFrame.decode(bytes), demo = true)
                    else MonitorRepository.add(listOf(VitalsFrame.decode(bytes)), demo = true)
                }
                delay(5_000)
            } finally {
                if (job === me) { // a newer demo has not replaced this one
                    job = null
                    MonitorRepository.endDemo()
                    Emergency.restartEngine()
                }
            }
        }
        job = me
    }

    fun stop() {
        val j = job ?: return
        job = null
        j.cancel()
        MonitorRepository.endDemo()
        Emergency.restartEngine()
    }

    private fun load(context: Context, scenario: String): List<Triple<Double, String, String>> {
        val runs = JSONObject(context.assets.open(ASSET).bufferedReader().readText()).getJSONArray("runs")
        for (i in 0 until runs.length()) {
            val run = runs.getJSONObject(i)
            if (run.getString("name") != scenario || run.getInt("seed") != 0) continue
            val d = run.getJSONArray("deliveries")
            return List(d.length()) {
                val (t, ch, hex) = d.getString(it).split(" ")
                Triple(t.toDouble(), ch, hex)
            }
        }
        error("scenario $scenario not in $ASSET")
    }
}
