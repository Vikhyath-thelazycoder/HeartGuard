package dev.heartguard.app.online

import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** A Supabase call that the server refused. [code] is GoTrue's error_code or the Postgres SQLSTATE. */
class ApiException(val status: Int, val code: String?, message: String) : IOException(message)

/** A signed-in phone. Times in epoch seconds. */
data class Session(
    val accessToken: String,
    val refreshToken: String,
    val expiresAtS: Long,
    val userId: String,
    val phone: String,
) {
    companion object {
        /** From a GoTrue /verify or /token answer. */
        fun fromAuth(json: JSONObject, nowS: Long): Session {
            val user = json.getJSONObject("user")
            val expiresAt = json.optLong("expires_at", 0L).takeIf { it > 0 } ?: (nowS + json.optLong("expires_in", 3600L))
            return Session(
                accessToken = json.getString("access_token"),
                refreshToken = json.getString("refresh_token"),
                expiresAtS = expiresAt,
                userId = user.getString("id"),
                phone = user.optString("phone").filter(Char::isDigit),
            )
        }
    }
}

/**
 * Supabase Auth (phone one-time code) and PostgREST over plain HTTPS. The app holds the anon key
 * only; every table it touches has row-level security (supabase/migrations). Blocking: call from
 * Dispatchers.IO.
 */
class SupabaseApi(baseUrl: String, private val anonKey: String) {
    private val base = baseUrl.trimEnd('/')

    // Project publishable keys are opaque. Only a signed-in user or a legacy JWT
    // should supply the Authorization header.
    internal fun authorization(bearer: String?): String? = when {
        bearer != null -> "Bearer $bearer"
        anonKey.startsWith("sb_publishable_") -> null
        else -> "Bearer $anonKey"
    }

    // ---- Auth -----------------------------------------------------------------------------------

    fun sendCode(phone: String) {
        call("POST", "/auth/v1/otp", JSONObject().put("phone", "+$phone").put("create_user", true))
    }

    fun verifyCode(phone: String, code: String, nowS: Long): Session =
        Session.fromAuth(
            JSONObject(call("POST", "/auth/v1/verify", JSONObject().put("type", "sms").put("phone", "+$phone").put("token", code))),
            nowS,
        )

    fun refresh(refreshToken: String, nowS: Long): Session =
        Session.fromAuth(
            JSONObject(call("POST", "/auth/v1/token?grant_type=refresh_token", JSONObject().put("refresh_token", refreshToken))),
            nowS,
        )

    fun logout(token: String) {
        call("POST", "/auth/v1/logout", JSONObject(), bearer = token)
    }

    // ---- Data -----------------------------------------------------------------------------------

    /** GET /rest/v1/[query], e.g. "contacts?select=*&patient_id=eq.<id>". */
    fun select(token: String, query: String): JSONArray = JSONArray(call("GET", "/rest/v1/$query", null, bearer = token))

    /** Insert one row; [upsert] merges on the primary key. Returns nothing (column grants are narrow). */
    fun insert(token: String, table: String, row: JSONObject, upsert: Boolean = false) {
        val prefer = if (upsert) "resolution=merge-duplicates,return=minimal" else "return=minimal"
        call("POST", "/rest/v1/$table", row, bearer = token, prefer = prefer)
    }

    fun delete(token: String, query: String) {
        call("DELETE", "/rest/v1/$query", null, bearer = token, prefer = "return=minimal")
    }

    /** Calls a SQL function; returns its raw JSON answer. */
    fun rpc(token: String, function: String, args: JSONObject): String =
        call("POST", "/rest/v1/rpc/$function", args, bearer = token)

    // ---- HTTP -----------------------------------------------------------------------------------

    private fun call(method: String, path: String, body: JSONObject?, bearer: String? = null, prefer: String? = null): String {
        val conn = URL(base + path).openConnection() as HttpURLConnection
        try {
            conn.requestMethod = method
            conn.connectTimeout = 15_000
            conn.readTimeout = 20_000
            conn.setRequestProperty("apikey", anonKey)
            authorization(bearer)?.let { conn.setRequestProperty("Authorization", it) }
            conn.setRequestProperty("Accept", "application/json")
            if (prefer != null) conn.setRequestProperty("Prefer", prefer)
            if (body != null) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json")
                conn.outputStream.use { it.write(body.toString().toByteArray()) }
            }
            val status = conn.responseCode
            val text = (if (status < 400) conn.inputStream else conn.errorStream)?.bufferedReader()?.use { it.readText() }.orEmpty()
            if (status >= 400) throw parseError(status, text)
            return text
        } finally {
            conn.disconnect()
        }
    }

    companion object {
        /** GoTrue: {error_code, msg} or {error, error_description}; PostgREST: {code, message}. */
        fun parseError(status: Int, text: String): ApiException {
            val json = runCatching { JSONObject(text) }.getOrNull()
                ?: return ApiException(status, null, text.take(200).ifBlank { "HTTP $status" })
            val code = json.optString("error_code").ifBlank { null }
                ?: json.opt("code")?.toString()?.takeIf { it.isNotBlank() && it.toIntOrNull() != status }
                ?: json.optString("error").ifBlank { null }
            val message = listOf("msg", "message", "error_description", "error")
                .firstNotNullOfOrNull { json.optString(it).ifBlank { null } } ?: "HTTP $status"
            return ApiException(status, code, message)
        }
    }
}
