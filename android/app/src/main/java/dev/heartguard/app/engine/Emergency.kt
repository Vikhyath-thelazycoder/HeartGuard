package dev.heartguard.app.engine

import dev.heartguard.app.contract.EventFrame
import dev.heartguard.app.contract.VitalsFrame
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * The one engine and countdown the app runs, fed by [dev.heartguard.app.data.MonitorRepository] as
 * frames arrive and ticked by the monitoring service. Screens and the service observe the flows.
 */
object Emergency {
    private var engine = EmergencyEngine()
    private val flow = EmergencyFlow()

    private val _state = MutableStateFlow<EmergencyState>(EmergencyState.Monitoring)
    val state: StateFlow<EmergencyState> = _state.asStateFlow()

    private val _warnings = MutableStateFlow<Set<Sign>>(emptySet())
    val warnings: StateFlow<Set<Sign>> = _warnings.asStateFlow()

    /** Receives each alert to send to the contacts; set once by the application (T-18.7). */
    @Volatile var onAlert: (AlertRequest) -> Unit = {}

    private val _log = MutableStateFlow<List<AlertLogEntry>>(emptyList())
    val log: StateFlow<List<AlertLogEntry>> = _log.asStateFlow()

    /** Told when a danger sign starts a countdown, with the reading that confirmed it (T-18.10 timing). */
    @Volatile var onAlarm: (Sign, VitalsFrame?, Long) -> Unit = { _, _, _ -> }

    @Synchronized fun onVitals(frames: List<VitalsFrame>, nowMs: Long) =
        frames.forEach { f -> watchAlarm(f, nowMs) { apply(engine.onVitals(f, nowMs)) } }

    @Synchronized fun onEvent(e: EventFrame, nowMs: Long) = watchAlarm(null, nowMs) { apply(engine.onEvent(e, nowMs)) }

    private inline fun watchAlarm(frame: VitalsFrame?, nowMs: Long, step: () -> Unit) {
        val quiet = flow.state == EmergencyState.Monitoring
        step()
        val s = flow.state
        if (quiet && s is EmergencyState.Countdown) onAlarm(s.sign, frame, nowMs)
    }

    /** Once a second: disconnect warning and countdown expiry. */
    @Synchronized fun tick(nowMs: Long) {
        apply(engine.onTick(nowMs))
        if (flow.tick(nowMs)) publish()
    }

    @Synchronized fun imOk(nowMs: Long) { flow.imOk(nowMs); publish() }

    @Synchronized fun resolve(nowMs: Long) { flow.resolve(nowMs); publish() }

    /** Fresh rule state (demo start and end), keeping the countdown and its log. */
    @Synchronized fun restartEngine() {
        engine = EmergencyEngine()
        publish()
    }

    /** "Delete my data" and unpair. */
    @Synchronized fun reset() {
        engine = EmergencyEngine()
        flow.reset()
        publish()
    }

    private fun apply(outputs: List<EngineOutput>) {
        if (outputs.isEmpty()) return
        outputs.filterIsInstance<EngineOutput.Danger>().forEach(flow::onDanger)
        publish()
    }

    private fun publish() {
        val toSend = flow.sends.toList()
        flow.sends.clear()
        toSend.forEach { onAlert(it) }
        _state.value = flow.state
        _warnings.value = engine.activeWarnings
        _log.value = flow.log.toList()
    }
}
