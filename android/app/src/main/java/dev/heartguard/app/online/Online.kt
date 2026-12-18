package dev.heartguard.app.online

import android.content.Context
import android.content.SharedPreferences
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import dev.heartguard.app.BuildConfig
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.time.Instant

class NotSignedInException : IOException("not signed in")

/** One of the patient's emergency contacts. [accepted] = they installed the app and agreed. */
data class Contact(val id: String, val name: String, val phone: String, val accepted: Boolean)

/** A patient who listed the caregiver's number. */
data class PatientLink(val contactId: String, val patientId: String, val patientName: String, val accepted: Boolean)

/** An alert as a caregiver sees it. No vital values: the sign names which rule fired. */
data class RemoteAlert(
    val id: String,
    val patientId: String,
    val signKey: String,
    val sentAtMs: Long,
    val lat: Double?,
    val lon: Double?,
    val accuracyM: Float?,
    val moreSevere: Boolean,
    val test: Boolean,
    val responderName: String?,
    val resolved: Boolean,
) {
    val mapsUrl: String? get() = if (lat != null && lon != null) "https://maps.google.com/?q=%.5f,%.5f".format(java.util.Locale.ROOT, lat, lon) else null
}

/**
 * Everything online (T-18.7, docs/28 §7): phone sign-in, the patient's contacts, the caregiver's
 * links and alerts, and the FCM token. Works only when the build has Supabase keys (docs/30); the
 * monitoring and the alarm never depend on it.
 */
object Online {
    private lateinit var app: Context
    private lateinit var prefs: SharedPreferences
    private var api: SupabaseApi? = null
    private val tokenLock = Mutex()
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val _session = MutableStateFlow<Session?>(null)
    val session: StateFlow<Session?> = _session.asStateFlow()

    private val _contacts = MutableStateFlow<List<Contact>>(emptyList())
    val contacts: StateFlow<List<Contact>> = _contacts.asStateFlow()

    private val _links = MutableStateFlow<List<PatientLink>>(emptyList())
    val links: StateFlow<List<PatientLink>> = _links.asStateFlow()

    private val _alerts = MutableStateFlow<List<RemoteAlert>>(emptyList())
    val caregiverAlerts: StateFlow<List<RemoteAlert>> = _alerts.asStateFlow()

    private val _refresh = MutableSharedFlow<Unit>(extraBufferCapacity = 1)
    /** Fires when a push arrives, so an open caregiver screen reloads. */
    val refreshRequests: SharedFlow<Unit> = _refresh.asSharedFlow()

    fun init(context: Context) {
        app = context.applicationContext
        prefs = app.getSharedPreferences(projectStore("heartguard_online", BuildConfig.SUPABASE_URL), Context.MODE_PRIVATE)
        if (BuildConfig.SUPABASE_URL.isNotBlank() && BuildConfig.SUPABASE_ANON_KEY.isNotBlank()) {
            api = SupabaseApi(BuildConfig.SUPABASE_URL, BuildConfig.SUPABASE_ANON_KEY)
        }
        _session.value = loadSession()
        // Upgrading a previously offline build does not repeat OTP sign-in.
        if (configured) registerPush()
    }

    /** This build has the Supabase keys. */
    val configured: Boolean get() = api != null

    /** This build has the Firebase keys, so caregiver pushes can arrive. */
    val pushConfigured: Boolean get() = FirebaseApp.getApps(app).isNotEmpty()

    var displayName: String
        get() = prefs.getString("name", "") ?: ""
        set(v) = prefs.edit().putString("name", v).apply()

    /** Patient: attach the phone's location to an alert. */
    var shareLocation: Boolean
        get() = prefs.getBoolean("share_location", false)
        set(v) = prefs.edit().putBoolean("share_location", v).apply()

    /** Patient, test builds: demo alarms really alert the contacts, marked TEST. Off by default. */
    var demoAlerts: Boolean
        get() = prefs.getBoolean("demo_alerts", false)
        set(v) = prefs.edit().putBoolean("demo_alerts", v).apply()

    private fun nowS() = System.currentTimeMillis() / 1000

    // ---- Session --------------------------------------------------------------------------------

    /** A valid access token, refreshed when it is about to expire; null when signed out. */
    suspend fun token(): String? = tokenLock.withLock {
        val s = _session.value ?: return null
        if (s.expiresAtS - nowS() > 60) return s.accessToken
        val api = api ?: return null
        try {
            val fresh = withContext(Dispatchers.IO) { api.refresh(s.refreshToken, nowS()) }
            saveSession(fresh)
            fresh.accessToken
        } catch (e: ApiException) {
            if (e.status in 400..401) saveSession(null) // refresh token revoked or used up: sign in again
            null
        }
    }

    private suspend fun <T> authed(block: (api: SupabaseApi, token: String, session: Session) -> T): T =
        withContext(Dispatchers.IO) {
            val api = api ?: throw IOException("online alerts are not set up in this build")
            val token = token() ?: throw NotSignedInException()
            block(api, token, _session.value ?: throw NotSignedInException())
        }

    suspend fun sendCode(phone: String) = withContext(Dispatchers.IO) {
        (api ?: throw IOException("online alerts are not set up in this build")).sendCode(phone)
    }

    /**
     * Checks the code, then stores the profile. [role] is "patient" or "caregiver"; a patient's
     * sign-in is their consent to store alerts online and share them with the contacts they add.
     */
    suspend fun signIn(phone: String, code: String, name: String, role: String) = withContext(Dispatchers.IO) {
        val api = api ?: throw IOException("online alerts are not set up in this build")
        val s = api.verifyCode(phone, code.trim(), nowS())
        saveSession(s)
        displayName = name.trim()
        val now = Instant.now().toString()
        val profile = JSONObject().put("id", s.userId).put("role", role).put("display_name", name.trim())
        if (role == "patient") profile.put("consent_online_at", now).put("consent_sharing_at", now)
        api.insert(s.accessToken, "profiles", profile, upsert = true)
        registerPush()
    }

    suspend fun signOut() {
        // Best effort: signing out on this phone must work offline too.
        try { authed { api, t, s -> api.delete(t, Queries.pushTokens(s.userId)) } } catch (_: IOException) {}
        try { authed { api, t, _ -> api.logout(t) } } catch (_: IOException) {}
        saveSession(null)
    }

    /** Removes the account and every row it owns (delete_my_data). Signed-out is a no-op. */
    suspend fun deleteMyData() {
        if (_session.value == null) return
        authed { api, t, _ -> api.rpc(t, "delete_my_data", JSONObject()) }
        saveSession(null)
    }

    /** "Delete my data": name and settings too (the session is already gone). */
    fun clearLocal() {
        saveSession(null)
        prefs.edit().clear().apply()
    }

    // ---- Push -----------------------------------------------------------------------------------

    private val pushLock = Mutex()
    @Volatile private var uploaded: Pair<String, String>? = null

    /** Sync even if Firebase already has a token from a previous app version. */
    fun registerPush() {
        val user = _session.value?.userId ?: return
        if (!pushConfigured) return
        val client = FirebaseMessaging.getInstance()
        client.token
            .addOnSuccessListener { token ->
                if (_session.value?.userId == user) onNewPushToken(token)
            }
            .addOnFailureListener {
                android.util.Log.w("HeartGuardPush", "Registration unavailable: ${it.javaClass.simpleName}")
            }
    }

    fun onNewPushToken(token: String) {
        val user = _session.value?.userId ?: return
        scope.launch {
            pushLock.withLock {
                if (_session.value?.userId != user || uploaded == (user to token)) return@withLock
                try {
                    authed { api, t, s ->
                        if (s.userId != user) throw NotSignedInException()
                        api.insert(t, "push_tokens", JSONObject().put("user_id", user).put("token", token)
                            .put("updated_at", Instant.now().toString()), upsert = true)
                    }
                    uploaded = user to token
                } catch (e: IOException) {
                    // No sensitive values in logs. Retry on the next screen opening or startup.
                    android.util.Log.w("HeartGuardPush", "Token sync failed: ${e.javaClass.simpleName}")
                }
            }
        }
    }

    fun requestRefresh() { _refresh.tryEmit(Unit) }

    // ---- Patient --------------------------------------------------------------------------------

    suspend fun refreshContacts() {
        _contacts.value = authed { api, t, s ->
            parseContacts(api.select(t, Queries.myContacts(s.userId)))
        }
    }

    suspend fun addContact(name: String, phone: String) {
        authed { api, t, s ->
            api.insert(t, "contacts", JSONObject().put("patient_id", s.userId).put("contact_name", name.trim()).put("contact_phone", phone))
        }
        refreshContacts()
    }

    suspend fun removeContact(id: String) {
        authed { api, t, _ -> api.delete(t, Queries.contact(id)) }
        refreshContacts()
    }

    /** Stores an alert made on this phone. A retry of one already stored counts as done. */
    suspend fun insertAlert(row: JSONObject) {
        try {
            authed { api, t, s -> api.insert(t, "alerts", row.put("patient_id", s.userId)) }
        } catch (e: ApiException) {
            if (e.code != "23505") throw e // 23505: the id is already there
        }
    }

    /** relay_status, responder_name and resolved_at of one alert, or null if it is not visible. */
    suspend fun fetchAlert(id: String): JSONObject? = authed { api, t, _ ->
        api.select(t, Queries.alertStatus(id)).optJSONObject(0)
    }

    // ---- Caregiver ------------------------------------------------------------------------------

    suspend fun refreshCaregiver() {
        val (links, alerts) = authed { api, t, s ->
            parseLinks(api.select(t, Queries.linksFor(s.phone))) to
                parseAlerts(api.select(t, Queries.caregiverAlerts(s.userId)))
        }
        _links.value = links
        _alerts.value = alerts
    }

    suspend fun setLink(contactId: String, accept: Boolean) {
        authed { api, t, _ -> api.rpc(t, "set_contact_link", JSONObject().put("contact", contactId).put("accept", accept)) }
        refreshCaregiver()
    }

    /** "I'm on it". Returns whoever answered first (the caller, or someone quicker). */
    suspend fun respond(alertId: String): String? =
        authed { api, t, _ -> api.rpc(t, "respond_to_alert", JSONObject().put("alert", alertId)) }
            .trim().removeSurrounding("\"").takeIf { it.isNotBlank() && it != "null" }

    suspend fun resolve(alertId: String) {
        authed { api, t, _ -> api.rpc(t, "resolve_alert", JSONObject().put("alert", alertId)) }
    }

    // ---- Storage --------------------------------------------------------------------------------

    private fun saveSession(s: Session?) {
        if (s == null) uploaded = null
        _session.value = s
        if (s == null) {
            prefs.edit().remove("access").remove("refresh").remove("expires").remove("uid").remove("phone").apply()
            _contacts.value = emptyList()
            _links.value = emptyList()
            _alerts.value = emptyList()
        } else {
            prefs.edit().putString("access", s.accessToken).putString("refresh", s.refreshToken).putLong("expires", s.expiresAtS)
                .putString("uid", s.userId).putString("phone", s.phone).apply()
        }
    }

    private fun loadSession(): Session? {
        val access = prefs.getString("access", null) ?: return null
        return Session(
            access, prefs.getString("refresh", "") ?: "", prefs.getLong("expires", 0L),
            prefs.getString("uid", "") ?: "", prefs.getString("phone", "") ?: "",
        )
    }

    // ---- Parsing (pure, unit-tested) ------------------------------------------------------------

    fun parseContacts(rows: JSONArray): List<Contact> = List(rows.length()) {
        val r = rows.getJSONObject(it)
        Contact(r.getString("id"), r.getString("contact_name"), r.getString("contact_phone"), r.optBoolean("accepted"))
    }

    fun parseLinks(rows: JSONArray): List<PatientLink> = List(rows.length()) {
        val r = rows.getJSONObject(it)
        PatientLink(r.getString("id"), r.getString("patient_id"), r.optString("patient_name").ifBlank { "Someone" }, r.optBoolean("accepted"))
    }

    fun parseAlerts(rows: JSONArray): List<RemoteAlert> = List(rows.length()) {
        val r = rows.getJSONObject(it)
        RemoteAlert(
            id = r.getString("id"),
            patientId = r.getString("patient_id"),
            signKey = r.getString("sign"),
            sentAtMs = parseTime(r.getString("sent_at")),
            lat = r.optDoubleOrNull("lat"),
            lon = r.optDoubleOrNull("lon"),
            accuracyM = r.optDoubleOrNull("accuracy_m")?.toFloat(),
            moreSevere = r.optString("countdown_result") == "more_severe",
            test = r.optBoolean("is_test"),
            responderName = r.optStringOrNull("responder_name"),
            resolved = r.optStringOrNull("resolved_at") != null,
        )
    }

    /** Postgres timestamptz text, e.g. 2026-12-15T10:20:30.123456+00:00. */
    fun parseTime(text: String): Long {
        val iso = text.trim().replace(' ', 'T').let { if (Regex("[+-]\\d\\d$").containsMatchIn(it)) "$it:00" else it }
        return java.time.OffsetDateTime.parse(iso).toInstant().toEpochMilli()
    }

    private fun JSONObject.optDoubleOrNull(key: String): Double? = if (isNull(key) || !has(key)) null else optDouble(key).takeIf { !it.isNaN() }
    private fun JSONObject.optStringOrNull(key: String): String? = if (isNull(key) || !has(key)) null else optString(key).ifBlank { null }
}

/** PostgREST queries the app makes, shared with the local-Supabase test. */
object Queries {
    fun myContacts(uid: String) = "contacts?select=id,contact_name,contact_phone,accepted&patient_id=eq.$uid&order=created_at"
    fun contact(id: String) = "contacts?id=eq.$id"
    fun linksFor(phone: String) = "contacts?select=id,patient_id,patient_name,accepted&contact_phone=eq.$phone&order=created_at"
    fun alertStatus(id: String) = "alerts?select=relay_status,responder_name,resolved_at&id=eq.$id"
    fun caregiverAlerts(uid: String) = "alerts?select=id,patient_id,sign,sent_at,lat,lon,accuracy_m,countdown_result,is_test," +
        "responder_name,resolved_at&patient_id=neq.$uid&order=sent_at.desc&limit=20"
    fun pushTokens(uid: String) = "push_tokens?user_id=eq.$uid"
}

/** Plain words for a failed online call. */
fun friendlyError(e: Throwable): String = when {
    e is NotSignedInException -> "You are signed out. Sign in again."
    e is ApiException && e.code in setOf("otp_expired", "invalid_credentials") -> "That code is wrong or has expired. Ask for a new one."
    e is ApiException && (e.status == 429 || e.code == "over_sms_send_rate_limit") -> "Too many tries. Wait a minute and try again."
    e is ApiException && e.code == "phone_provider_disabled" -> "Phone sign-in is not turned on in Supabase yet (docs/30, step 2)."
    e is ApiException && e.code == "sms_send_failed" -> "The code could not be sent. Check the number."
    e is ApiException && e.code == "23505" -> "That number is already on your list."
    e is ApiException && e.code == "23514" -> e.message.orEmpty().replaceFirstChar { it.uppercase() } + "."
    e is ApiException -> "The server refused: ${e.message}"
    e is IOException -> "No connection to the server. Check the internet and try again."
    else -> e.message ?: "Something went wrong."
}

// Preserve existing local accounts. Never carry a local session or queued location
// into a cloud project, or send one project's refresh token to another.
internal fun projectStore(name: String, url: String): String {
    if (!url.startsWith("https://", ignoreCase = true)) return name
    val origin = java.net.URI(url).authority.lowercase()
    return name + "_" + java.util.UUID.nameUUIDFromBytes(origin.toByteArray())
}
