package dev.heartguard.app.risk

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** The Kotlin WHO copy must give the same numbers as the published charts and the Python engine. */
class WhoCvdTest {
    private val root = File(System.getProperty("repoRoot") ?: "../..")
    private val charts = JSONObject(File(root, "configs/who_cvd_south_asia_charts.json").readText())

    // chart_representative_values in configs/who_cvd_coefficients.yaml
    private val sbp = mapOf("<120" to 110.0, "120-139" to 130.0, "140-159" to 150.0, "160-179" to 170.0, "≥180" to 190.0)
    private val chol = mapOf("<4" to 3.5, "4-4.9" to 4.5, "5-5.9" to 5.5, "6-6.9" to 6.5, "≥7" to 7.5)
    private val bmi = mapOf("<20" to 17.5, "20-24" to 22.5, "25-29" to 27.5, "30-35" to 32.5, "≥35" to 37.5)

    private fun checkCharts(key: String, model: WhoCvd.Model, count: Int) {
        val cells = charts.getJSONArray(key)
        assertEquals(count, cells.length())
        val wrong = mutableListOf<String>()
        for (i in 0 until cells.length()) {
            val c = cells.getJSONObject(i)
            val lab = model == WhoCvd.Model.LABORATORY
            val input = WhoCvd.Input(
                age = c.getString("age_band").take(2).toDouble() + 2.5,
                male = c.getString("sex") == "male",
                smoker = c.getBoolean("smoker"),
                sbp = sbp.getValue(c.getString("sbp_band")),
                bmi = if (lab) null else bmi.getValue(c.getString("bmi_band")),
                diabetes = if (lab) c.getBoolean("diabetes") else null,
                cholesterolMmol = if (lab) chol.getValue(c.getString("chol_band")) else null,
            )
            val r = WhoCvd.compute(input, model)
            if (r.riskPercent != c.getInt("risk_percent")) wrong += "$c -> ${r.riskPercent}"
        }
        assertEquals(emptyList<String>(), wrong)
    }

    @Test fun reproducesEveryLaboratoryChartCell() = checkCharts("laboratory", WhoCvd.Model.LABORATORY, 1400)

    @Test fun reproducesEveryBmiChartCell() = checkCharts("non_laboratory", WhoCvd.Model.NON_LABORATORY, 700)

    /** Values printed by src/heartguard/risk/who_cvd.py (WhoCvdEngine.compute_risk) on 2026-12-18. */
    @Test
    fun matchesThePythonEngine() {
        val cases = listOf(
            WhoCvd.Input(52.0, true, true, 138.4, bmi = 27.3) to Triple(0.0957214758229803, 10, "10% to <20%"),
            WhoCvd.Input(47.0, false, false, 121.0, bmi = 23.1) to Triple(0.022471990475250392, 2, "<5%"),
            WhoCvd.Input(66.0, true, false, 152.0, diabetes = true, cholesterolMmol = 5.4) to Triple(0.19953661494484343, 20, "20% to <30%"),
            WhoCvd.Input(58.0, false, true, 146.0, diabetes = false, cholesterolMmol = 6.2) to Triple(0.11464761435880721, 11, "10% to <20%"),
        )
        for ((input, want) in cases) {
            val r = WhoCvd.compute(input)
            assertEquals(want.first, r.tenYearRisk!!, 1e-12)
            assertEquals(want.second, r.riskPercent)
            assertEquals(want.third, r.band)
        }
    }

    @Test
    fun picksTheModelLikeTheWebsite() {
        assertEquals(WhoCvd.Model.NON_LABORATORY, WhoCvd.compute(WhoCvd.Input(50.0, true, false, 130.0, bmi = 24.0)).model)
        val lab = WhoCvd.compute(WhoCvd.Input(50.0, true, false, 130.0, bmi = 24.0, diabetes = false, cholesterolMmol = 5.0))
        assertEquals(WhoCvd.Model.LABORATORY, lab.model)
        assertTrue("bmi_model_used_cholesterol_unknown" !in lab.notes)
    }

    @Test
    fun noNumberOutsideTheAgeRangeOrWithoutInputs() {
        val young = WhoCvd.compute(WhoCvd.Input(35.0, true, false, 130.0, bmi = 24.0))
        assertFalse(young.applicable)
        assertNull(young.riskPercent)
        assertEquals(listOf("age_outside_model_range"), young.notes)
        assertFalse(WhoCvd.compute(WhoCvd.Input(50.0, true, false, 130.0)).applicable)
    }

    @Test
    fun flagsUnusualBloodPressure() {
        assertTrue("sbp_unusual_please_recheck" in WhoCvd.compute(WhoCvd.Input(50.0, true, false, 215.0, bmi = 24.0)).notes)
    }
}