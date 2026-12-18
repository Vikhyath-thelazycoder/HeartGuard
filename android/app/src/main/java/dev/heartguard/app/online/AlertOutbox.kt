package dev.heartguard.app.online

import android.content.Context
import android.content.SharedPreferences
import android.location.Location
import android.os.SystemClock
import dev.heartguard.app.data.ValidationLog
import dev.heartguard.app.engine.AlertRequest
import dev.heartguard.app.engine.Emergency
import dev.heartguard.app.engine.EmergencyState
import dev.heartguard.app.engine.Sign
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.UUID

enum class OutboxStatus { LOCATING, QUEUED, SENT, LOCAL_ONLY, FAILED }

/** One alert made on this phone, from the countdown to the caregivers' answer. */
data class OutboxAlert(
    val id: String,
    val sign: Sign,
    val startedMs: Long,
    val atMs: Long,
    val moreSevere: Boolean,
    val test: Boolean,
    val status: OutboxStatus,
    val note: String? = null,          // why it stayed on the phone or failed
    val lat: Double? = null,
    val lon: Double? = null,
    val accuracyM: Float? = null,
    val locationMs: Long? = null,
    val tries: Int = 0,
    val relayStatus: String? = null,   // pending, sending, sent, suppressed, no_contacts, failed
    val responder: String? = null,
    val resolvedRemote: Boolean = false,
    val resolveWanted: Boolean = false,
) {
    /** The insert for public.alerts: only the columns the app may write. No vital values. */
    fun row(): JSONObject = JSONObject()
        .put("id", id)
        .put("sign", sign.key)
        .put("started_at", Instant.ofEpochMilli(startedMs).toString())
        .put("countdown_result", if (moreSevere) "more_severe" else "no_answer")
        .put("is_test", test)
        .apply {
            if (lat != null && lon != null) {
                put("lat", lat); put("lon", lon)
                accuracyM?.let { put("accuracy_m", it.toDouble()) }
                locationMs?.let { put("location_at", Instant.ofEpochMilli(it).toString()) }
            }
        }

    fun toJson(): JSONObject = JSONObject()
        .put("id", id).put("sign", sign.name).put("started", startedMs).put("at", atMs).put("more", moreSevere)
        .put("test", test).put("status", status.name).put("note", note).put("lat", lat).put("lon", lon)
        .put("acc", accuracyM?.toDouble()).put("loc_at", locationMs).put("tries", tries).put("relay", relayStatus)
        .put("responder", responder).put("resolved", resolvedRemote).put("resolve", resolveWanted)

    companion object {
        fun fromJson(j: JSONObject) = OutboxAlert(
            id = j.getString("id"),
            sign = Sign.valueOf(j.getString("sign")),
            startedMs = j.getLong("started"),
            atMs = j.getLong("at"),
            moreSevere = j.getBoolean("more"),
            test = j.getBoolean("test"),
            status = OutboxStatus.valueOf(j.getString("status")),
            note = j.optNullableString("note"),
            lat = j.optNullableDouble("lat"),
            lon = j.optNullableDouble("lon"),
            accuracyM = j.optNullableDouble("acc")?.toFloat(),
            locationMs = if (j.has("loc_at") && !j.isNull("loc_at")) j.getLong("loc_at") else null,
            tries = j.optInt("tries"),
            relayStatus = j.optNullableString("relay"),
            responder = j.optNullableString("responder"),
            resolvedRemote = j.optBoolean("resolved"),
            resolveWanted = j.optBoolean("resolve"),
        )

        private fun JSONObject.optNullableString(k: String) = if (has(k) && !isNull(k)) getString(k) else null
        private fun JSONObject.optNullableDouble(k: String) = if (has(k) && !isNull(k)) getDouble(k) else null

        /** Why an alert stays on the phone, or null when it should go to the contacts. */
        fun localOnlyReason(configured: Boolean, signedIn: Boolean, demo: Boolean, demoAlerts: Boolean): String? = when {
            demo && !demoAlerts -> "Demo: your contacts were not alerted."
            !configured -> "Online alerts are not set up in this build, so no contact was told."
            !signedIn -> "Emergency contacts are not set up, so no contact was told."
            else -> null
        }
    }
}

/**
 * Alerts on their way to the contacts (T-18.7). Each is stored on the phone first, gets the
 * location if the patient allowed it, is uploaded with retries (the id makes a retry harmless),
 * and is then watched for the caregivers' answer. The Render relay sends the pushes.
 */
object AlertOutbox {
    private const val KEEP = 50
    private const val WATCH_MS = 60 * 60 * 1000L    // follow a sent alert for an hour
    private const val PREFETCH_FRESH_MS = 2 * 60 * 1000L

    private lateinit var app: Context
    private lateinit var prefs: SharedPreferences
    private val wake = Channel<Unit>(Channel.CONFLATED)
    private var prefetch: Job? = null
    @Volatile private var prefetched: Location? = null

    private val _items = MutableStateFlow<List<OutboxAlert>>(emptyList())
    val items: StateFlow<List<OutboxAlert>> = _items.asStateFlow()

    fun init(context: Context) {
        app = context.applicationContext
        prefs = app.getSharedPreferences(projectStore("heartguard_outbox", dev.heartguard.app.BuildConfig.SUPABASE_URL), Context.MODE_PRIVATE)
        val saved = runCatching {
            val arr = JSONArray(prefs.getString("items", "[]"))
            List(arr.length()) { OutboxAlert.fromJson(arr.getJSONObject(it)) }
        }.getOrDefault(emptyList())
        // A fix that was being taken when the app died is not coming: send without it.
        _items.value = saved.map { if (it.status == OutboxStatus.LOCATING) it.copy(status = OutboxStatus.QUEUED) else it }
    }

    /** The countdown started: take a location fix now, so it is ready if the alert goes out. */
    fun prefetchLocation() {
        if (!Online.shareLocation || !LocationFix.permitted(app) || prefetch?.isActive == true) return
        prefetch = Online.scope.launch { LocationFix.current(app)?.let { prefetched = it } }
    }

    /** Called by the engine for each alert to send. Never blocks. */
    fun enqueue(req: AlertRequest, demo: Boolean) {
        val reason = OutboxAlert.localOnlyReason(Online.configured, Online.session.value != null, demo, Online.demoAlerts)
        val alert = OutboxAlert(
            id = UUID.randomUUID().toString(), sign = req.sign, startedMs = req.startedMs, atMs = req.atMs,
            moreSevere = req.moreSevere, test = demo,
            status = if (reason == null) OutboxStatus.LOCATING else OutboxStatus.LOCAL_ONLY, note = reason,
        )
        change { listOf(alert) + it }
        if (reason != null) return
        Online.scope.launch {
            val loc = if (Online.shareLocation) location() else null
            change(alert.id) {
                it.copy(
                    status = OutboxStatus.QUEUED, lat = loc?.latitude, lon = loc?.longitude,
                    accuracyM = loc?.takeIf { l -> l.hasAccuracy() }?.accuracy, locationMs = loc?.time,
                )
            }
            wake.trySend(Unit)
        }
    }

    /** The patient tapped "I'm safe now": tell the caregivers too. */
    fun resolveLatest() {
        val latest = _items.value.firstOrNull() ?: return
        change(latest.id) { it.copy(resolveWanted = true) }
        wake.trySend(Unit)
    }

    fun clear() {
        _items.value = emptyList()
        prefs.edit().clear().apply()
    }

    /** Runs while the monitoring service runs: uploads, retries and follows the answers. */
    suspend fun run() {
        while (true) {
            for (a in _items.value) step(a)
            endAlarmIfCaregiverResolved()
            withTimeoutOrNull(if (busy()) 10_000L else 60_000L) { wake.receive() }
        }
    }

    private suspend fun step(a: OutboxAlert) {
        val now = System.currentTimeMillis()
        try {
            when {
                a.status == OutboxStatus.QUEUED -> {
                    change(a.id) { it.copy(tries = it.tries + 1) }
                    Online.insertAlert(a.row())
                    change(a.id) { it.copy(status = OutboxStatus.SENT, relayStatus = "pending") }
                    ValidationLog.uploaded(a.id, a.atMs, System.currentTimeMillis(), a.test)
                }
                a.status != OutboxStatus.SENT || a.resolvedRemote -> Unit
                a.resolveWanted -> {
                    Online.resolve(a.id)
                    change(a.id) { it.copy(resolvedRemote = true) }
                }
                now - a.atMs < WATCH_MS -> Online.fetchAlert(a.id)?.let { row ->
                    change(a.id) {
                        it.copy(
                            relayStatus = row.optString("relay_status").ifBlank { it.relayStatus },
                            responder = row.optString("responder_name").takeIf { s -> s.isNotBlank() && s != "null" } ?: it.responder,
                            resolvedRemote = !row.isNull("resolved_at"),
                        )
                    }
                }
            }
        } catch (e: NotSignedInException) {
            if (a.status == OutboxStatus.QUEUED) {
                change(a.id) { it.copy(status = OutboxStatus.LOCAL_ONLY, note = "You were signed out, so no contact was told.") }
            }
        } catch (e: ApiException) {
            val final = a.status == OutboxStatus.QUEUED && e.status in 400..499 && e.status !in setOf(401, 408, 429)
            if (final) {
                val note = if (e.code == "23514") "Too many alerts in the last hour; this one was not sent." else friendlyError(e)
                change(a.id) { it.copy(status = OutboxStatus.FAILED, note = note) }
            }
        } catch (_: java.io.IOException) {
            // offline: the next round tries again
        }
    }

    /** A caregiver marked the alert resolved: the patient's alarm screen closes too. */
    private fun endAlarmIfCaregiverResolved() {
        val latest = _items.value.firstOrNull() ?: return
        val shown = Emergency.state.value as? EmergencyState.AlertSent ?: return
        if (latest.resolvedRemote && !latest.resolveWanted && shown.atMs == latest.atMs) {
            change(latest.id) { it.copy(resolveWanted = true) }
            Emergency.resolve(System.currentTimeMillis())
        }
    }

    private fun busy(): Boolean {
        val now = System.currentTimeMillis()
        return _items.value.any {
            it.status == OutboxStatus.QUEUED || it.status == OutboxStatus.LOCATING ||
                (it.status == OutboxStatus.SENT && !it.resolvedRemote && (it.resolveWanted || now - it.atMs < WATCH_MS))
        }
    }

    private suspend fun location(): Location? {
        val ready = prefetched
        if (ready != null && ageMs(ready) < PREFETCH_FRESH_MS) return ready
        return LocationFix.current(app, waitMs = 8_000)
    }

    private fun ageMs(l: Location) = (SystemClock.elapsedRealtimeNanos() - l.elapsedRealtimeNanos) / 1_000_000

    private fun change(id: String, f: (OutboxAlert) -> OutboxAlert) = change { list -> list.map { if (it.id == id) f(it) else it } }

    @Synchronized private fun change(f: (List<OutboxAlert>) -> List<OutboxAlert>) {
        _items.update { f(it).take(KEEP) }
        val arr = JSONArray()
        _items.value.forEach { arr.put(it.toJson()) }
        prefs.edit().putString("items", arr.toString()).apply()
    }
}
