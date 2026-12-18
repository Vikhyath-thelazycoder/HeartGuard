package dev.heartguard.app.data

import dev.heartguard.app.contract.EventFrame
import dev.heartguard.app.contract.VitalsFlag
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.engine.Emergency
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

enum class LinkState { IDLE, SCANNING, CONNECTING, CONNECTED, DISCONNECTED, BLUETOOTH_OFF, NO_PERMISSION }

data class LoggedEvent(val atMillis: Long, val event: EventFrame)

/**
 * In-memory live state shared by the service and the screens. Holds the last [IotConfig.BUFFER_MINUTES]
 * of readings, de-duplicated by seq (docs/28 §4). Consent-gated storage on disk comes with T-18.6.
 */
object MonitorRepository {
    private const val KEEP = IotConfig.BUFFER_MINUTES * 60

    private val _link = MutableStateFlow(LinkState.IDLE)
    val link: StateFlow<LinkState> = _link.asStateFlow()

    private val _history = MutableStateFlow<List<VitalsFrame>>(emptyList())
    val history: StateFlow<List<VitalsFrame>> = _history.asStateFlow()

    private val _events = MutableStateFlow<List<LoggedEvent>>(emptyList())
    val events: StateFlow<List<LoggedEvent>> = _events.asStateFlow()

    private val _lastSeenMillis = MutableStateFlow(0L)
    val lastSeenMillis: StateFlow<Long> = _lastSeenMillis.asStateFlow()

    fun setLink(state: LinkState) = _link.update { state }

    /** Name of the simulator scenario being replayed (debug builds), or null for the real kit. */
    private val _demo = MutableStateFlow<String?>(null)
    val demo: StateFlow<String?> = _demo.asStateFlow()

    @Volatile private var demoFromMs = Long.MAX_VALUE
    @Volatile private var demoToMs = Long.MIN_VALUE

    /**
     * True if a demo was running at [ms]. A demo ends a few seconds after its last reading, before
     * the countdown it caused runs out, so an alert asks about the moment its countdown began.
     */
    fun wasDemoAt(ms: Long): Boolean = ms in demoFromMs..demoToMs

    /** Starts a demo on an empty screen; kit readings are ignored until [endDemo]. */
    fun beginDemo(name: String) {
        demoFromMs = System.currentTimeMillis(); demoToMs = Long.MAX_VALUE
        ValidationLog.resetClock()
        _history.value = emptyList()
        _events.value = emptyList()
        _demo.value = name
    }

    fun endDemo() {
        if (_demo.value != null) demoToMs = System.currentTimeMillis()
        ValidationLog.resetClock()
        _demo.value = null
        _history.value = emptyList()
        _events.value = emptyList()
    }

    /** Last seq held, for the buffer request after a reconnect (0 = ask for everything). */
    fun lastSeq(): Long = _history.value.lastOrNull()?.seq ?: 0L

    fun add(frames: List<VitalsFrame>, demo: Boolean = false) {
        if (frames.isEmpty() || (_demo.value != null) != demo) return
        ValidationLog.observe(frames, System.currentTimeMillis())
        Emergency.onVitals(frames, System.currentTimeMillis())
        var fresh: List<VitalsFrame> = emptyList()
        _history.update { old ->
            // A reboot restarts seq at 0: device time going backwards starts a new series.
            val first = frames.first()
            val base = old.lastOrNull()
            val reboot = base != null && !first.has(VitalsFlag.BUFFERED) && first.deviceTimeMs < base.deviceTimeMs
            val kept = if (reboot) emptyList() else old
            val known = kept.mapTo(HashSet()) { it.seq }
            fresh = frames.filter { it.seq !in known } // a resent buffer must not be counted twice
            (kept + frames).associateBy { it.seq }.values.sortedBy { it.seq }.takeLast(KEEP)
        }
        if (!demo) DailySummaries.record(fresh)
        _lastSeenMillis.value = System.currentTimeMillis()
    }

    /** "Delete my data": empties the in-memory readings and events. */
    fun clear() {
        _history.value = emptyList()
        _events.value = emptyList()
        _lastSeenMillis.value = 0L
    }

    fun addEvent(e: EventFrame, demo: Boolean = false) {
        if ((_demo.value != null) != demo) return
        Emergency.onEvent(e, System.currentTimeMillis())
        _events.update { (listOf(LoggedEvent(System.currentTimeMillis(), e)) + it).take(100) }
    }
}
