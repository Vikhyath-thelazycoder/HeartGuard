package dev.heartguard.app.online

import dev.heartguard.app.engine.Sign
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.util.UUID

/**
 * The app's own HTTP client and queries against a local Supabase (`supabase start`, docs/30).
 * Skipped unless run with -PlocalSupabase=<API URL> -PlocalAnonKey=<anon key>. Uses the two
 * test_otp numbers in supabase/config.toml, so no SMS is sent.
 */
class LocalSupabaseTest {
    private val url = System.getProperty("localSupabase").orEmpty()
    private val key = System.getProperty("localAnonKey").orEmpty()
    private val patientPhone = "919000000001"
    private val caregiverPhone = "919000000002"

    private fun nowS() = System.currentTimeMillis() / 1000

    private fun signIn(api: SupabaseApi, phone: String, name: String, role: String): Session {
        api.sendCode(phone)
        val s = api.verifyCode(phone, "123456", nowS())
        val profile = JSONObject().put("id", s.userId).put("role", role).put("display_name", name)
        if (role == "patient") profile.put("consent_online_at", java.time.Instant.now().toString()).put("consent_sharing_at", java.time.Instant.now().toString())
        api.insert(s.accessToken, "profiles", profile, upsert = true)
        return s
    }

    private fun code(block: () -> Unit): String? = try { block(); null } catch (e: ApiException) { e.code }

    @Test
    fun patientAndCaregiverRoundTrip() {
        assumeTrue("set -PlocalSupabase to run", url.isNotBlank() && key.isNotBlank())
        val api = SupabaseApi(url, key)

        // Start clean: a failed earlier run may have left rows behind.
        for (phone in listOf(patientPhone, caregiverPhone)) {
            api.sendCode(phone)
            api.rpc(api.verifyCode(phone, "123456", nowS()).accessToken, "delete_my_data", JSONObject())
            Thread.sleep(5_500) // max_frequency between codes to one number
        }

        val p = signIn(api, patientPhone, "Ravi", "patient")
        assertEquals(patientPhone, p.phone)
        val c = signIn(api, caregiverPhone, "Asha", "caregiver")

        // Patient adds the caregiver; duplicates and self are refused by the database.
        api.insert(p.accessToken, "contacts", JSONObject().put("patient_id", p.userId).put("contact_name", "Asha (daughter)").put("contact_phone", caregiverPhone))
        assertEquals("23505", code { api.insert(p.accessToken, "contacts", JSONObject().put("patient_id", p.userId).put("contact_name", "Again").put("contact_phone", caregiverPhone)) })
        assertEquals("23514", code { api.insert(p.accessToken, "contacts", JSONObject().put("patient_id", p.userId).put("contact_name", "Me").put("contact_phone", patientPhone)) })
        val mine = Online.parseContacts(api.select(p.accessToken, Queries.myContacts(p.userId)))
        assertEquals(listOf("Asha (daughter)"), mine.map { it.name })
        assertFalse(mine.single().accepted)

        // Caregiver sees the request by phone number and accepts.
        val link = Online.parseLinks(api.select(c.accessToken, Queries.linksFor(c.phone))).single()
        assertEquals(PatientLink(mine.single().id, p.userId, "Ravi", false), link)
        assertEquals("true", api.rpc(c.accessToken, "set_contact_link", JSONObject().put("contact", link.contactId).put("accept", true)).trim())
        assertTrue(Online.parseContacts(api.select(p.accessToken, Queries.myContacts(p.userId))).single().accepted)

        // Push token upsert is repeatable.
        repeat(2) {
            api.insert(c.accessToken, "push_tokens", JSONObject().put("user_id", c.userId).put("token", "local-test-token-0123456789"), upsert = true)
        }

        // Patient's phone uploads an alert; a retry of the same id is a duplicate, not a second alert.
        val now = System.currentTimeMillis()
        val alert = OutboxAlert(
            UUID.randomUUID().toString(), Sign.NO_PULSE, now - 40_000, now, moreSevere = false, test = true,
            status = OutboxStatus.QUEUED, lat = 12.9716, lon = 77.5946, accuracyM = 12f, locationMs = now - 5_000,
        )
        api.insert(p.accessToken, "alerts", alert.row().put("patient_id", p.userId))
        assertEquals("23505", code { api.insert(p.accessToken, "alerts", alert.row().put("patient_id", p.userId)) })

        // Caregiver sees it, without any vital value, and answers.
        val seen = Online.parseAlerts(api.select(c.accessToken, Queries.caregiverAlerts(c.userId))).single()
        assertEquals(alert.id, seen.id)
        assertEquals("no_pulse", seen.signKey)
        assertTrue(seen.test)
        assertEquals("https://maps.google.com/?q=12.97160,77.59460", seen.mapsUrl)
        assertEquals("\"Asha\"", api.rpc(c.accessToken, "respond_to_alert", JSONObject().put("alert", alert.id)).trim())

        // Patient's outbox follows it: responder, then the caregiver resolves.
        val status = api.select(p.accessToken, Queries.alertStatus(alert.id)).getJSONObject(0)
        assertEquals("Asha", status.getString("responder_name"))
        assertEquals("pending", status.getString("relay_status")) // no relay secrets locally
        api.rpc(c.accessToken, "resolve_alert", JSONObject().put("alert", alert.id))
        assertFalse(api.select(p.accessToken, Queries.alertStatus(alert.id)).getJSONObject(0).isNull("resolved_at"))
        assertTrue(Online.parseAlerts(api.select(c.accessToken, Queries.caregiverAlerts(c.userId))).single().resolved)

        // Refresh works; sign-out removes the push token.
        val fresh = api.refresh(c.refreshToken, nowS())
        assertNotNull(fresh.accessToken)
        api.delete(fresh.accessToken, Queries.pushTokens(c.userId))
        assertEquals(0, api.select(fresh.accessToken, Queries.pushTokens(c.userId)).length())

        // Delete my data: the patient's rows go, and the caregiver no longer sees the alert.
        api.rpc(p.accessToken, "delete_my_data", JSONObject())
        assertEquals(0, api.select(fresh.accessToken, Queries.caregiverAlerts(c.userId)).length())
        api.rpc(fresh.accessToken, "delete_my_data", JSONObject())
    }
}
