package dev.heartguard.app.engine

import dev.heartguard.app.data.IotConfig

/** Countdown and escalation (docs/28 §6.3). */
sealed interface EmergencyState {
    data object Monitoring : EmergencyState
    data class Countdown(val sign: Sign, val startedMs: Long, val endsMs: Long) : EmergencyState
    data class AlertSent(val sign: Sign, val atMs: Long) : EmergencyState
}

data class AlertLogEntry(val atMs: Long, val sign: Sign, val outcome: String)

/** An alert the phone must send to the contacts (T-18.7); [moreSevere] = a worse sign after one was sent. */
data class AlertRequest(val sign: Sign, val startedMs: Long, val atMs: Long, val moreSevere: Boolean)

/**
 * Danger sign → alarm and "I'm OK?" countdown → alert if nobody answers. Pure state machine: the
 * service plays the alarm and shows the screen. Each alert to send is queued in [sends]; the caller
 * drains it and hands it to the outbox (T-18.7).
 */
class EmergencyFlow(private val countdownMs: Long = IotConfig.COUNTDOWN_SECONDS * 1000L) {
    var state: EmergencyState = EmergencyState.Monitoring
        private set
    val log = mutableListOf<AlertLogEntry>()
    val sends = mutableListOf<AlertRequest>()

    fun onDanger(d: EngineOutput.Danger) {
        state = when (val s = state) {
            EmergencyState.Monitoring -> EmergencyState.Countdown(d.sign, d.atMs, d.atMs + countdownMs)
            is EmergencyState.Countdown -> if (d.sign.rank > s.sign.rank) s.copy(sign = d.sign) else s
            is EmergencyState.AlertSent ->
                if (d.sign.rank > s.sign.rank) {
                    sends.add(AlertRequest(d.sign, d.atMs, d.atMs, moreSevere = true))
                    record(d.atMs, d.sign, "alert sent (more severe)")
                    EmergencyState.AlertSent(d.sign, d.atMs)
                } else s
        }
    }

    /** Ends the countdown; returns true when this moment sends the alert. */
    fun tick(nowMs: Long): Boolean {
        val s = state as? EmergencyState.Countdown ?: return false
        if (nowMs < s.endsMs) return false
        state = EmergencyState.AlertSent(s.sign, nowMs)
        sends.add(AlertRequest(s.sign, s.startedMs, nowMs, moreSevere = false))
        record(nowMs, s.sign, "alert sent (no answer in ${countdownMs / 1000} s)")
        return true
    }

    /** The user tapped "I'm OK": logged, nobody contacted. */
    fun imOk(nowMs: Long) {
        val s = state as? EmergencyState.Countdown ?: return
        record(nowMs, s.sign, "user answered I'm OK")
        state = EmergencyState.Monitoring
    }

    /** The user or a caregiver marked the alert resolved. */
    fun resolve(nowMs: Long) {
        val s = state as? EmergencyState.AlertSent ?: return
        record(nowMs, s.sign, "resolved")
        state = EmergencyState.Monitoring
    }

    /** Back to monitoring with an empty log ("Delete my data"). */
    fun reset() {
        state = EmergencyState.Monitoring
        log.clear()
        sends.clear()
    }

    private fun record(atMs: Long, sign: Sign, outcome: String) {
        log.add(0, AlertLogEntry(atMs, sign, outcome))
        if (log.size > 100) log.removeAt(log.lastIndex)
    }
}
