package dev.heartguard.app.ecg

import dev.heartguard.app.contract.EcgFrame
import org.junit.Assert.*
import org.junit.Test

class CaptureTest {
    private fun frame(n: Int, id: Int = 1) = EcgFrame(id,n,ShortArray(20) { n.toShort() })

    @Test fun acceptsOnlyCompleteTraceOnce() {
        Capture.reset(true)
        repeat(375) { Capture.receive(frame(it)) }
        val result = Capture.take()!!
        assertEquals(7500,result.size)
        assertEquals(374.0,result.last(),0.0)
        assertNull(Capture.take())
    }

    @Test fun rejectsLostDuplicateMixedAndInvalidFrames() {
        for (bad in listOf(frame(2),frame(0),frame(1,2),EcgFrame(1,1,ShortArray(20) { -1 }))) {
            Capture.reset(true)
            Capture.receive(frame(0))
            Capture.receive(bad)
            assertEquals(-1,Capture.progress.value)
            assertNull(Capture.take())
        }
    }

    @Test fun previewRollsWithoutMutatingCaptureAndLeadLossDiscardsIt() {
        Capture.reset(true)
        assertTrue(Capture.preview().isEmpty())
        Capture.receive(frame(0))
        assertEquals(20, Capture.preview().size)
        repeat(50) { Capture.receive(frame(it+1)) }
        val window = Capture.preview()
        assertEquals(1000, window.size)
        assertEquals(1.0, window.first(), 0.0)
        assertEquals(50.0, window.last(), 0.0)
        window.fill(0.0)
        assertEquals(50.0, Capture.preview().last(), 0.0)
        Capture.leadsOff()
        Capture.receive(frame(51))
        assertEquals(-1, Capture.progress.value)
        assertTrue(Capture.preview().isEmpty())
        assertNull(Capture.take())
    }

    @Test fun disconnectedPadCheckNeverEnablesCapture() {
        Capture.reset()
        val before = Capture.leadWarnings.value
        Capture.receive(frame(0))
        Capture.leadsOff()
        assertEquals(before + 1, Capture.leadWarnings.value)
        assertTrue(Capture.preview().isEmpty())
        assertNull(Capture.take())
    }
}
