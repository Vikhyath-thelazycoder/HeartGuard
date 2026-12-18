package dev.heartguard.app.data

import dev.heartguard.app.contract.VitalsFlag
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.engine.Sign
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.nio.file.Files

class ValidationLogTest {
    private fun frame(seq: Long, deviceMs: Long, flags: Int = 0) = VitalsFrame(seq, deviceMs, 70, 97, 90, true, 100, 80, flags)

    @Before fun fresh() = ValidationLog.clear()

    @Test
    fun latencyIsTheDelayBeyondTheFastestDelivery() {
        // phone − kit offsets: 1040, 1020 (fastest), 1100
        ValidationLog.observe(listOf(frame(1, 1000)), 2040)
        ValidationLog.observe(listOf(frame(2, 2000)), 3020)
        val late = frame(3, 3000)
        ValidationLog.observe(listOf(late), 4100)
        assertEquals(80L, ValidationLog.latencyOf(late, 4100))
    }

    @Test
    fun bufferedReadingsHaveNoLatency() {
        ValidationLog.observe(listOf(frame(1, 1000)), 2000)
        val old = frame(2, 500, VitalsFlag.BUFFERED)
        ValidationLog.observe(listOf(old), 9000) // must not move the fastest offset either
        assertNull(ValidationLog.latencyOf(old, 9000))
        assertEquals(0L, ValidationLog.latencyOf(frame(3, 2000), 3000))
    }

    @Test
    fun rebootStartsANewClock() {
        ValidationLog.observe(listOf(frame(1, 50_000)), 60_000) // offset 10 000
        ValidationLog.observe(listOf(frame(1, 1_000)), 70_000)  // rebooted: offset 69 000
        assertEquals(0L, ValidationLog.latencyOf(frame(2, 2_000), 71_000))
    }

    @Test
    fun exportWritesTheFilesTheReportReads() {
        ValidationLog.observe(listOf(frame(1, 1000)), 2000)
        ValidationLog.alarm(Sign.values().first { it.danger }, frame(2, 2000), 3050, demo = false)
        ValidationLog.alarm(Sign.values().first { it.danger }, null, 4000, demo = true)
        ValidationLog.uploaded("a1", 5000, 5600, test = true)
        ValidationLog.pushReceived("a1", 5590, 6400, test = true)
        val dir = Files.createTempDirectory("val").toFile()
        val files = ValidationLog.export(dir, listOf(DaySummary(20_000, 7200)))
        assertEquals(listOf("app_alarms.csv", "app_uploads.csv", "app_pushes.csv", "app_wear.csv"), files.map { it.name })
        val alarms = files[0].readLines()
        assertEquals("at_ms,sign,demo,latency_ms", alarms[0])
        assertTrue(alarms[1].endsWith(",0,50"))
        assertTrue(alarms[2].endsWith(",1,"))
        assertEquals("2024-10-04,2.000", files[3].readLines()[1])
        assertEquals("a1,5590,6400,1", files[2].readLines()[1])
    }
}
