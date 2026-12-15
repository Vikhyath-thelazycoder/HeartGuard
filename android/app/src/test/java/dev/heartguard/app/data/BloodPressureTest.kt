package dev.heartguard.app.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class BloodPressureTest {
    @Test
    fun crisisAndLowFollowTheConfiguredLimits() {
        assertEquals(BpAdvice.CRISIS, bpAdvice(180, 100))
        assertEquals(BpAdvice.CRISIS, bpAdvice(150, 120))
        assertEquals(BpAdvice.NONE, bpAdvice(179, 119))
        assertEquals(BpAdvice.LOW, bpAdvice(90, 60))
        assertEquals(BpAdvice.NONE, bpAdvice(91, 60))
        assertEquals(BpAdvice.NONE, bpAdvice(120, 80))
    }

    @Test
    fun implausibleEntriesAreRefused() {
        assertNull(bpInputProblem(120, 80))
        assertNotNull(bpInputProblem(null, 80))
        assertNotNull(bpInputProblem(80, 120)) // swapped
        assertNotNull(bpInputProblem(400, 80))
        assertNotNull(bpInputProblem(120, 10))
    }
}
