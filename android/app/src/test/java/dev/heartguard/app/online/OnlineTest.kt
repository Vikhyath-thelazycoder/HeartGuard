package dev.heartguard.app.online

import dev.heartguard.app.engine.Sign
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The pure parts of the online layer (T-18.7): numbers, Supabase answers, the alert row. */
class OnlineTest {
    @Test fun cloudProjectsIsolateLocalStateAndUseJwtForUserOnly() {
        val host = "https://first.supabase.co"
        val api = SupabaseApi(host, "sb_publishable_example")
        assertNull(api.authorization(null))
        assertEquals("Bearer session", api.authorization("session"))
        assertEquals("Bearer legacy", SupabaseApi(host,"legacy").authorization(null))
        for (name in listOf("heartguard_online","heartguard_outbox")) {
            assertEquals(name, projectStore(name, "http://127.0.0.1:57421"))
            assertFalse(name == projectStore(name, host))
            assertFalse(projectStore(name,host) == projectStore(name,"https://second.supabase.co"))
            assertEquals(projectStore(name,host),projectStore(name,"$host/"))
        }
    }

    @Test
    fun phoneNumbersMatchTheContactsCheck() {
        assertEquals("919876543210", Phone.normalize("98765 43210"))
        assertEquals("919876543210", Phone.normalize("09876543210"))
        assertEquals("919876543210", Phone.normalize("+91 98765-43210"))
        assertEquals("447700900123", Phone.normalize("+44 7700 900123"))
        assertEquals("447700900123", Phone.normalize("0044 7700 900123"))
        assertNull(Phone.normalize("12345"))
        assertNull(Phone.normalize("+0 1234567890"))
        assertNull(Phone.normalize(""))
        val check = Regex("^[1-9][0-9]{7,14}$") // contacts.contact_phone in the migration
        listOf("98765 43210", "+44 7700 900123").forEach { assertTrue(check.matches(Phone.normalize(it)!!)) }
        assertEquals("+91 98765 43210", Phone.display("919876543210"))
        assertEquals("+447700900123", Phone.display("447700900123"))
    }

    @Test
    fun sessionFromVerifyAnswer() {
        val json = JSONObject(
            """{"access_token":"a","refresh_token":"r","expires_in":3600,"expires_at":1800003600,
               "user":{"id":"u-1","phone":"919876543210"}}""",
        )
        assertEquals(Session("a", "r", 1800003600, "u-1", "919876543210"), Session.fromAuth(json, 1_800_000_000))
        json.remove("expires_at")
        assertEquals(1_800_003_600, Session.fromAuth(json, 1_800_000_000).expiresAtS)
    }

    @Test
    fun serverErrorsKeepTheirCode() {
        val otp = SupabaseApi.parseError(403, """{"code":403,"error_code":"otp_expired","msg":"Token has expired or is invalid"}""")
        assertEquals("otp_expired", otp.code)
        assertEquals("Token has expired or is invalid", otp.message)
        val pg = SupabaseApi.parseError(400, """{"code":"23514","message":"at most 5 emergency contacts","details":null}""")
        assertEquals("23514", pg.code)
        assertEquals("At most 5 emergency contacts.", friendlyError(pg))
        val dup = SupabaseApi.parseError(409, """{"code":"23505","message":"duplicate key"}""")
        assertEquals("That number is already on your list.", friendlyError(dup))
        val refresh = SupabaseApi.parseError(400, """{"error":"invalid_grant","error_description":"Refresh Token Not Found"}""")
        assertEquals("invalid_grant", refresh.code)
        assertEquals("Refresh Token Not Found", refresh.message)
        assertEquals("HTTP 502", SupabaseApi.parseError(502, "").message)
    }

    @Test
    fun caregiverRowsParse() {
        val alerts = Online.parseAlerts(
            JSONArray(
                """[{"id":"a1","patient_id":"p1","sign":"no_pulse","sent_at":"2026-12-15T10:20:30.123456+00:00",
                     "lat":12.97160,"lon":77.59460,"accuracy_m":15,"countdown_result":"no_answer","is_test":true,
                     "responder_name":null,"resolved_at":null},
                    {"id":"a2","patient_id":"p1","sign":"fall","sent_at":"2026-12-15 10:00:00+00",
                     "lat":null,"lon":null,"accuracy_m":null,"countdown_result":"more_severe","is_test":false,
                     "responder_name":"Asha","resolved_at":"2026-12-15T10:30:00+00:00"}]""",
            ),
        )
        val a = alerts[0]
        assertEquals(1_797_330_030_123L, a.sentAtMs)
        assertEquals("https://maps.google.com/?q=12.97160,77.59460", a.mapsUrl)
        assertEquals(15f, a.accuracyM)
        assertTrue(a.test)
        assertFalse(a.resolved)
        assertNull(a.responderName)
        val b = alerts[1]
        assertNull(b.mapsUrl)
        assertTrue(b.moreSevere)
        assertEquals("Asha", b.responderName)
        assertTrue(b.resolved)

        val links = Online.parseLinks(JSONArray("""[{"id":"c1","patient_id":"p1","patient_name":"","accepted":false}]"""))
        assertEquals(PatientLink("c1", "p1", "Someone", false), links.single())
    }

    @Test
    fun alertRowHoldsOnlyWritableColumnsAndNoVitals() {
        val alert = OutboxAlert(
            id = "6f1c0d7e-0000-4000-8000-000000000001", sign = Sign.LOW_SPO2, startedMs = 1_797_330_000_000,
            atMs = 1_797_330_030_000, moreSevere = false, test = true, status = OutboxStatus.QUEUED,
            lat = 12.9716, lon = 77.5946, accuracyM = 15f, locationMs = 1_797_330_020_000,
        )
        val row = alert.row()
        // Columns granted to the app in 20261215000001_t21_1_schema.sql (patient_id is added on upload).
        val allowed = setOf("id", "sign", "started_at", "lat", "lon", "accuracy_m", "location_at", "countdown_result", "is_test")
        assertTrue(row.keys().asSequence().all { it in allowed })
        assertEquals("low_spo2", row.getString("sign"))
        assertEquals("2026-12-15T10:20:00Z", row.getString("started_at"))
        assertEquals("no_answer", row.getString("countdown_result"))
        assertTrue(row.getBoolean("is_test"))

        val noLocation = alert.copy(lat = null, lon = null, moreSevere = true).row()
        assertFalse(noLocation.has("lat") || noLocation.has("accuracy_m") || noLocation.has("location_at"))
        assertEquals("more_severe", noLocation.getString("countdown_result"))
    }

    @Test
    fun outboxSurvivesARestart() {
        val alert = OutboxAlert(
            "id-1", Sign.FALL, 1, 2, moreSevere = false, test = false, status = OutboxStatus.SENT,
            relayStatus = "sent", responder = "Asha", resolveWanted = true,
        )
        assertEquals(alert, OutboxAlert.fromJson(JSONObject(alert.toJson().toString())))
        val local = alert.copy(status = OutboxStatus.LOCAL_ONLY, note = "why", lat = 1.5, lon = 2.5, accuracyM = 3f, locationMs = 4)
        assertEquals(local, OutboxAlert.fromJson(JSONObject(local.toJson().toString())))
    }

    @Test
    fun demoAlarmsStayOnThePhoneUnlessOptedIn() {
        assertNull(OutboxAlert.localOnlyReason(configured = true, signedIn = true, demo = false, demoAlerts = false))
        assertNull(OutboxAlert.localOnlyReason(configured = true, signedIn = true, demo = true, demoAlerts = true))
        assertEquals("Demo: your contacts were not alerted.", OutboxAlert.localOnlyReason(true, true, demo = true, demoAlerts = false))
        assertTrue(OutboxAlert.localOnlyReason(configured = true, signedIn = false, demo = false, demoAlerts = false)!!.contains("not set up"))
        assertTrue(OutboxAlert.localOnlyReason(configured = false, signedIn = false, demo = false, demoAlerts = false)!!.contains("build"))
    }
}
