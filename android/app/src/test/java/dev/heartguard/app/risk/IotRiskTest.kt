package dev.heartguard.app.risk

import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.data.BpReading
import dev.heartguard.app.data.DaySummary
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.Profile
import dev.heartguard.app.data.addToSummaries
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneOffset

class IotRiskTest {
    private val zone = ZoneOffset.UTC
    private val now = LocalDate.of(2026, 12, 18).atTime(12, 0).toInstant(zone).toEpochMilli()
    private val today = LocalDate.of(2026, 12, 18).toEpochDay()
    private val person = Profile(52, "Male", smoker = true, diabetes = false, heightCm = 170, weightKg = 79)

    private fun day(back: Int, hours: Int = 6, hr: Int = 70, spo2: Int = 97): DaySummary {
        val s = hours * 3600
        return DaySummary(today - back, s, hr.toLong() * s, s, spo2.toLong() * s, s)
    }

    private fun bp(back: Int, sys: Int) = BpReading(now - back * IotRisk.DAY_MS, sys, sys - 45)

    private fun frame(seq: Long, hr: Int = 70, contact: Boolean = true, quality: Int = 90, motion: Int = 100) =
        VitalsFrame(seq, seq * 1000, hr, 97, quality, contact, motion, 80, 0)

    // --- minimum readings (acceptance: uses ≥ the configured minimum) ---

    @Test
    fun deviceAveragesNeedEnoughWornDays() {
        val two = listOf(day(0), day(1))
        assertFalse(IotRisk.device(two, today).enough)
        assertNull(IotRisk.device(two, today).restingHr)
        val short = two + day(2, hours = IotConfig.RISK_MIN_WEAR_HOURS - 1) // too short to count
        assertEquals(2, IotRisk.device(short, today).goodDays)
        val three = two + day(2, hr = 76)
        assertEquals(72.0, IotRisk.device(three, today).restingHr!!, 1e-9)
    }

    @Test
    fun oldDaysAreOutsideTheWindow() {
        val days = listOf(day(0), day(1), day(IotConfig.RISK_DEVICE_WINDOW_DAYS))
        assertEquals(2, IotRisk.device(days, today).goodDays)
    }

    @Test
    fun noRiskBeforeTheMinimumCuffReadings() {
        val two = listOf(bp(0, 130), bp(1, 134))
        val avg = IotRisk.bp(two, now)
        assertFalse(avg.enough)
        assertNull(IotRisk.risk(person, avg, null))
        val three = IotRisk.bp(two + bp(2, 138), now)
        assertTrue(three.enough)
        assertEquals(134.0, three.systolic!!, 1e-9)
        assertNotNull(IotRisk.risk(person, three, null)!!.riskPercent)
    }

    @Test
    fun cuffReadingsOlderThanTheWindowDoNotCount() {
        val r = listOf(bp(0, 130), bp(1, 130), bp(IotConfig.RISK_BP_WINDOW_DAYS + 1, 200))
        assertEquals(2, IotRisk.bp(r, now).count)
    }

    @Test
    fun oneOddReadingMovesTheAverageNotTheWholeRisk() {
        val base = (0 until 6).map { bp(it, 130) }
        val calm = IotRisk.risk(person, IotRisk.bp(base, now), null)!!.riskPercent!!
        val odd = IotRisk.risk(person, IotRisk.bp(base + bp(0, 170), now), null)!!.riskPercent!!
        val single = WhoCvd.compute(IotRisk.whoInput(person, 170.0, null)).riskPercent!!
        assertTrue(odd - calm < single - calm)
    }

    // --- inputs ---

    @Test
    fun whoInputUsesTheConfirmedCuffAverageAndProfile() {
        val input = IotRisk.whoInput(person, 136.0, null)
        assertEquals(136.0, input.sbp, 0.0)
        assertEquals(79 / (1.7 * 1.7), input.bmi!!, 1e-9)
        assertTrue(input.male && input.smoker)
        assertNull(input.cholesterolMmol) // BMI model unless cholesterol is typed in
        val lab = IotRisk.whoInput(person, 136.0, 193.35)
        assertEquals(5.0, lab.cholesterolMmol!!, 1e-9)
        assertEquals(false, lab.diabetes)
    }

    @Test
    fun heartRateNeverChangesTheRisk() {
        // WhoCvd.Input has no heart-rate field; risk depends on the profile and the cuff only.
        val bpAvg = IotRisk.bp((0 until 3).map { bp(it, 135) }, now)
        val a = IotRisk.risk(person, bpAvg, null)
        val fastDays = (0 until 7).map { day(it, hr = 110) }
        assertEquals(a, IotRisk.risk(person, bpAvg, null))
        assertTrue(IotRisk.device(fastDays, today).restingHr!! > 100)
        assertTrue(WhoCvd.Input::class.java.declaredFields.none { it.name.contains("hr", true) || it.name.contains("heart", true) })
    }

    // --- trend (acceptance: never shown as a probability) ---

    private fun history(recentHr: Int, recentSys: Int, recentSpo2: Int = 97): Pair<List<DaySummary>, List<BpReading>> {
        val days = (0 until 60).map { if (it < 14) day(it, hr = recentHr, spo2 = recentSpo2) else day(it) }
        val bps = (0 until 60 step 3).map { bp(it, if (it < 14) recentSys else 128) }
        return days to bps
    }

    @Test
    fun trendRisingWhenHeartRateAndPressureClimb() {
        val (d, b) = history(recentHr = 78, recentSys = 138)
        val t = IotRisk.trend(d, b, now, zone)
        assertEquals(IotRisk.Direction.RISING, t.overall)
        assertEquals(2, t.score)
        assertTrue(t.score in 0..3)
    }

    @Test
    fun oxygenFallingCountsAsWorse() {
        val (d, b) = history(recentHr = 70, recentSys = 128, recentSpo2 = 94)
        val t = IotRisk.trend(d, b, now, zone)
        assertEquals(1, t.score)
        assertEquals(IotRisk.Direction.RISING, t.signals.single { it.unit == "%" }.direction)
    }

    @Test
    fun trendStableAndImproving() {
        val (d, b) = history(recentHr = 72, recentSys = 130)
        assertEquals(IotRisk.Direction.STABLE, IotRisk.trend(d, b, now, zone).overall)
        val (d2, b2) = history(recentHr = 62, recentSys = 120)
        assertEquals(IotRisk.Direction.IMPROVING, IotRisk.trend(d2, b2, now, zone).overall)
    }

    @Test
    fun trendNeedsHistory() {
        val t = IotRisk.trend((0 until 10).map { day(it) }, listOf(bp(0, 140)), now, zone)
        assertEquals(IotRisk.Direction.NOT_ENOUGH_DATA, t.overall)
        assertEquals(0, t.score)
    }

    @Test
    fun demoDataShowsEveryPanel() {
        val d = RiskDemo.days(today)
        val b = RiskDemo.readings(now)
        assertTrue(IotRisk.device(d, today).enough)
        val avg = IotRisk.bp(b, now)
        assertTrue(avg.enough)
        assertTrue(IotRisk.risk(RiskDemo.person, avg, null)!!.applicable)
        assertEquals(IotRisk.Direction.RISING, IotRisk.trend(d, b, now, zone).overall)
        assertEquals(d, RiskDemo.days(today)) // same every time
    }

    // --- daily summaries ---

    @Test
    fun summariesCountOnlyGoodWornSeconds() {
        val frames = listOf(
            frame(1), frame(2, hr = 80),
            frame(3, contact = false),             // finger off
            frame(4, quality = 10),                // bad signal
            frame(5, hr = 120, motion = 160),      // moving: worn but not resting
        )
        val d = addToSummaries(emptyList(), frames, now, zone).single()
        assertEquals(today, d.day)
        assertEquals(3, d.wearSeconds)
        assertEquals(75.0, d.restingHr!!, 1e-9)
        assertEquals(97.0, d.spo2!!, 1e-9)
    }

    @Test
    fun summariesAddUpAndDropOldDays() {
        val old = DaySummary(today - IotConfig.SUMMARIES_DAYS, 3600)
        var days = addToSummaries(listOf(old), listOf(frame(1)), now, zone)
        days = addToSummaries(days, listOf(frame(2)), now, zone)
        assertEquals(1, days.size)
        assertEquals(2, days.single().wearSeconds)
    }

    @Test
    fun summaryEncodingRoundTrips() {
        val d = DaySummary(today, 100, 7000, 100, 9700, 100)
        assertEquals(d, DaySummary.decode(d.encode()))
        assertNull(DaySummary.decode("bad"))
    }
}