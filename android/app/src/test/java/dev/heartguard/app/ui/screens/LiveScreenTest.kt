package dev.heartguard.app.ui.screens

import dev.heartguard.app.data.LinkState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LiveScreenTest {
    @Test fun staleOrReplayedDataIsNeverShownAsLive() {
        assertTrue(isCurrentReading(LinkState.CONNECTED, 1, false, false))
        assertFalse(isCurrentReading(LinkState.CONNECTING, 1, false, false))
        assertFalse(isCurrentReading(LinkState.DISCONNECTED, 0, false, false))
        assertFalse(isCurrentReading(LinkState.CONNECTED, 900, false, false))
        assertFalse(isCurrentReading(LinkState.CONNECTED, 0, false, true))
        assertTrue(isCurrentReading(LinkState.IDLE, 0, true, false))
    }

    @Test fun formatsGaps() {
        assertEquals("0 s", elapsedLabel(-1))
        assertEquals("59 s", elapsedLabel(59))
        assertEquals("1 min 0 s", elapsedLabel(60))
        assertEquals("4 h 25 min", elapsedLabel(15948))
    }
}
