package dev.heartguard.app.ecg

import dev.heartguard.app.ble.KitConnection
import dev.heartguard.app.contract.EcgFrame
import kotlinx.coroutines.flow.MutableStateFlow

/** One in-memory capture. Discard incomplete traces, including reconnects and frame gaps. */
object Capture {
    @Volatile var kit: KitConnection? = null
    val progress = MutableStateFlow(-1)
    val leadWarnings = MutableStateFlow(0L)
    private var id = -1
    private val buffer = DoubleArray(7500)

    @Synchronized fun reset(start: Boolean = false) {
        buffer.fill(0.0)
        id = -1
        progress.value = if (start) 0 else -1
    }

    @Synchronized fun receive(frame: EcgFrame) {
        val i = progress.value
        if (i !in buffer.indices) return
        if (i==0) id = frame.recordingId
        if (id!=frame.recordingId || frame.frame*20!=i || frame.samples.size!=20 ||
            frame.samples.any { it.toInt() !in 0..4095 }) {
            reset()
            return
        }
        frame.samples.forEachIndexed { j, v -> buffer[i+j] = v.toDouble() }
        progress.value = i+20
    }

    /** Snapshot only received samples. Never expose the writable buffer or zero padding. */
    @Synchronized fun preview(): DoubleArray {
        val end = progress.value.coerceAtLeast(0)
        return buffer.copyOfRange((end - 1000).coerceAtLeast(0), end)
    }

    @Synchronized fun leadsOff() {
        leadWarnings.value++
        if (progress.value >= 0) reset()
    }

    @Synchronized fun take(): DoubleArray? =
        if (progress.value==buffer.size) buffer.copyOf().also { reset() } else null
}
