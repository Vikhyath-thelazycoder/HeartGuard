package dev.heartguard.app.risk

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** The phone must give the same multi-year risks as Python (shared SYNTHETIC vectors, T-19.5). */
class SurvivalModelTest {
    private val root = File(System.getProperty("repoRoot") ?: "../..")
    private val fixture = JSONObject(File(root, "tests/fixtures/survival/export_vectors.json").readText())
    private val modelJson = fixture.getJSONObject("model")
    private val model = SurvivalModel.parse(modelJson.toString())

    private fun input(o: JSONObject) = SurvivalModel.Input(
        age = o.getDouble("age"), male = o.getInt("male") == 1, sbp = o.getDouble("sbp"), bmi = o.getDouble("bmi"),
        diabetes = o.getInt("diabetes") == 1, smoker = o.getInt("smoker") == 1, pulse = o.getDouble("pulse"),
    )

    @Test
    fun matchesPythonOnEveryCase() {
        val cases = fixture.getJSONArray("cases")
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            val r = model.risk(input(c.getJSONObject("input")))
            for (k in model.horizons.indices) {
                assertEquals("case $i us $k", c.getJSONArray("us").getDouble(k), r.us[k], 1e-9)
                assertEquals("case $i india $k", c.getJSONArray("india").getDouble(k), r.india!![k], 1e-9)
            }
            assertTrue(r.us.zipWithNext().all { (a, b) -> b >= a })
        }
    }

    @Test
    fun noIndianRatesMeansNoIndianNumber() {
        val m = SurvivalModel.parse(JSONObject(modelJson.toString()).put("india", JSONObject.NULL).toString())
        assertNull(m.risk(input(fixture.getJSONArray("cases").getJSONObject(1).getJSONObject("input"))).india)
    }

    @Test
    fun rejectsDamagedExports() {
        val bad = listOf(
            JSONObject(modelJson.toString()).put("format", 2),
            JSONObject(modelJson.toString()).put("features", org.json.JSONArray(listOf("age", "cholesterol"))),
            JSONObject(modelJson.toString()).put("grid_per_step", 7),
            JSONObject(modelJson.toString()).put("horizons_years", org.json.JSONArray(listOf(1, 15))),
        )
        for (b in bad) assertThrows(Exception::class.java) { SurvivalModel.parse(b.toString()) }
    }

    @Test
    fun ageBandsAndRange() {
        assertEquals("30-39", SurvivalModel.ageBand(30.0))
        assertEquals("70-79", SurvivalModel.ageBand(79.0))
        assertTrue(!model.applicable(input(JSONObject("""{"age":25,"male":0,"sbp":120,"bmi":22,"diabetes":0,"smoker":0,"pulse":70}"""))))
    }
}
