package dev.heartguard.app.engine

import dev.heartguard.app.contract.EventFrame
import dev.heartguard.app.contract.VitalsFrame
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * Replays every simulator scenario (tests/fixtures/iot/scenarios.json, written by
 * `heartguard iot fixtures`) through the engine and checks the expected result (docs/28 §11).
 */
class EmergencyEngineTest {
    private val fixture = JSONObject(
        File(File(System.getProperty("repoRoot") ?: "../.."), "tests/fixtures/iot/scenarios.json").readText(),
    )

    private fun hex(s: String) = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }

    private data class Result(val action: String, val sign: String?, val outputs: List<EngineOutput>, val dangerDelayMs: Long?)

    /** Feeds deliveries in arrival order and ticks once a second, as the service does. */
    private fun replay(deliveries: List<String>): Result {
        val engine = EmergencyEngine()
        val out = mutableListOf<EngineOutput>()
        var tickMs = 0L
        var lastMs = 0L
        for (line in deliveries) {
            val (t, channel, h) = line.split(" ")
            val nowMs = (t.toDouble() * 1000).toLong()
            while (tickMs < nowMs) { out += engine.onTick(tickMs); tickMs += 1000 }
            out += when (channel) {
                "event" -> engine.onEvent(EventFrame.decode(hex(h)), nowMs)
                else -> engine.onVitals(VitalsFrame.decode(hex(h)), nowMs)
            }
            lastMs = nowMs
        }
        out += engine.onTick(lastMs + 1000)
        val danger = out.filterIsInstance<EngineOutput.Danger>()
        val warn = out.filterIsInstance<EngineOutput.WarningOn>()
        return when {
            danger.isNotEmpty() -> Result("danger_sign", danger.first().sign.key, out, null)
            warn.isNotEmpty() -> Result("warning", warn.first().sign.key, out, null)
            else -> Result("monitoring", null, out, null)
        }
    }

    @Test
    fun everyScenarioGivesTheExpectedResult() {
        val runs = fixture.getJSONArray("runs")
        val failures = mutableListOf<String>()
        for (i in 0 until runs.length()) {
            val run = runs.getJSONObject(i)
            val d = run.getJSONArray("deliveries")
            val r = replay(List(d.length()) { d.getString(it) })
            val wantSign = if (run.isNull("expected_sign")) null else run.getString("expected_sign")
            if (r.action != run.getString("expected_action") || r.sign != wantSign) {
                failures += "${run.getString("name")} seed ${run.getInt("seed")}: got ${r.action}/${r.sign}, want ${run.getString("expected_action")}/$wantSign"
            }
        }
        assertTrue(failures.joinToString("\n"), failures.isEmpty())
        assertEquals(36, runs.length())
    }

    @Test
    fun sensorOffNeverRaisesAnEmergency() {
        val runs = fixture.getJSONArray("runs")
        for (i in 0 until runs.length()) {
            val run = runs.getJSONObject(i)
            if (run.getString("name") != "finger_removed") continue
            val d = run.getJSONArray("deliveries")
            val r = replay(List(d.length()) { d.getString(it) })
            assertTrue(r.outputs.none { it is EngineOutput.Danger })
        }
    }

    @Test
    fun dangerIsRaisedWithinOneSecondOfTheWindowFilling() {
        // spo2 ≤ 91 from t = 0: the 30-s window is full at the reading taken at t = 29 s.
        val engine = EmergencyEngine()
        var raisedAt = -1L
        for (t in 0..40) {
            val f = VitalsFrame(t.toLong(), t * 1000L, 70, 88, 90, true, 100, 90, 0)
            if (engine.onVitals(f, t * 1000L).any { it is EngineOutput.Danger }) { raisedAt = t * 1000L; break }
        }
        assertEquals(29_000L, raisedAt)
    }

    @Test
    fun repeatsAreSuppressedButAMoreSevereSignReAlerts() {
        val engine = EmergencyEngine()
        var seq = 0L
        fun feed(hr: Int, spo2: Int, seconds: Int, startMs: Long): List<EngineOutput> =
            (0 until seconds).flatMap { s ->
                val t = startMs + s * 1000L
                engine.onVitals(VitalsFrame(seq++, t, hr, spo2, 90, true, 100, 90, 0), t)
            }
        val first = feed(70, 88, 40, 0).filterIsInstance<EngineOutput.Danger>()
        assertEquals(listOf(Sign.LOW_SPO2), first.map { it.sign })
        assertTrue(feed(70, 88, 60, 40_000).none { it is EngineOutput.Danger }) // same sign, same episode
        val severe = feed(70, 0, 1, 100_000) + feed(0, 0, 12, 101_000)
        assertEquals(listOf(Sign.NO_PULSE), severe.filterIsInstance<EngineOutput.Danger>().map { it.sign })
    }

    @Test
    fun countdownAlertsOnlyWhenNobodyAnswers() {
        val flow = EmergencyFlow(countdownMs = 30_000)
        flow.onDanger(EngineOutput.Danger(Sign.FALL, 0))
        assertTrue(flow.state is EmergencyState.Countdown)
        assertEquals(false, flow.tick(29_999))
        flow.imOk(10_000)
        assertEquals(EmergencyState.Monitoring, flow.state)

        flow.onDanger(EngineOutput.Danger(Sign.FALL, 100_000))
        flow.onDanger(EngineOutput.Danger(Sign.NO_PULSE, 105_000)) // more severe: same countdown, new sign
        assertEquals(true, flow.tick(130_000))
        assertEquals(EmergencyState.AlertSent(Sign.NO_PULSE, 130_000), flow.state)
        flow.resolve(200_000)
        assertEquals(EmergencyState.Monitoring, flow.state)
        assertEquals(listOf("resolved", "alert sent (no answer in 30 s)", "user answered I'm OK"), flow.log.map { it.outcome })
    }

    @Test
    fun eachAlertIsQueuedOnceForTheContacts() {
        val flow = EmergencyFlow(countdownMs = 30_000)
        flow.onDanger(EngineOutput.Danger(Sign.LOW_SPO2, 1_000))
        flow.imOk(5_000)
        assertTrue(flow.sends.isEmpty()) // answered: nobody is told

        flow.onDanger(EngineOutput.Danger(Sign.LOW_SPO2, 10_000))
        flow.tick(40_000)
        flow.tick(41_000) // already sent: no second alert
        assertEquals(listOf(AlertRequest(Sign.LOW_SPO2, 10_000, 40_000, moreSevere = false)), flow.sends)

        flow.onDanger(EngineOutput.Danger(Sign.LOW_HR, 50_000))   // same rank: no new alert
        flow.onDanger(EngineOutput.Danger(Sign.NO_PULSE, 60_000)) // worse: a second alert
        assertEquals(AlertRequest(Sign.NO_PULSE, 60_000, 60_000, moreSevere = true), flow.sends.last())
        assertEquals(2, flow.sends.size)
        flow.reset()
        assertTrue(flow.sends.isEmpty())
    }
}
