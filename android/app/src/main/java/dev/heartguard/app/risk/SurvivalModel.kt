package dev.heartguard.app.risk

import android.content.Context
import org.json.JSONObject
import kotlin.math.exp
import kotlin.math.expm1
import kotlin.math.ln
import kotlin.math.pow

/**
 * P19 multi-year risk (T-19.5): the exported NHANES Cox model (assets/survival_model.json, written by
 * `heartguard survival export`). Same arithmetic as heartguard.survival.model.export_risk; the shared
 * vectors in tests/fixtures/survival/export_vectors.json keep the two in step.
 * Outcome: death from heart disease, not a heart attack or stroke that a person survives.
 */
class SurvivalModel private constructor(
    val version: String,
    val caveat: String,
    val horizons: List<Double>,
    private val features: List<String>,
    private val mean: DoubleArray,
    private val sd: DoubleArray,
    private val betaEvent: DoubleArray,
    private val betaOther: DoubleArray,
    private val baseEvent: DoubleArray,
    private val baseOther: DoubleArray,
    private val gridPerStep: Int,
    private val stepsPerYear: Int,
    private val recalibration: Pair<Double, Double>?,
    private val indiaRatios: Map<String, Map<String, Double>>?,
) {
    data class Input(val age: Double, val male: Boolean, val sbp: Double, val bmi: Double, val diabetes: Boolean, val smoker: Boolean, val pulse: Double)

    /** Risk (0–1) at each of [horizons]; [india] is null until Indian rates were supplied at export. */
    data class Result(val us: List<Double>, val india: List<Double>?)

    fun applicable(input: Input) = input.age in AGE_MIN..AGE_MAX

    fun risk(input: Input): Result {
        val values = mapOf(
            "age" to input.age, "male" to if (input.male) 1.0 else 0.0, "sbp" to input.sbp, "bmi" to input.bmi,
            "diabetes" to if (input.diabetes) 1.0 else 0.0, "smoker" to if (input.smoker) 1.0 else 0.0, "pulse" to input.pulse,
        )
        val z = DoubleArray(features.size) { (values.getValue(features[it]) - mean[it]) / sd[it] }
        val rEvent = exp(z.indices.sumOf { z[it] * betaEvent[it] })
        val rOther = exp(z.indices.sumOf { z[it] * betaOther[it] })
        val steps = baseEvent.size / gridPerStep
        val cif = DoubleArray(steps)
        var alive = 1.0
        var fine = 0.0
        for (t in baseEvent.indices) {
            val hEvent = -expm1(-rEvent * baseEvent[t])
            val hOther = -expm1(-rOther * baseOther[t])
            fine += alive * hEvent
            alive *= 1.0 - hEvent - hOther
            if ((t + 1) % gridPerStep == 0) cif[t / gridPerStep] = fine
        }
        recalibration?.let { (a, b) ->
            var top = 0.0
            for (i in cif.indices) {
                val p = cif[i].coerceIn(1e-9, 1 - 1e-9)
                top = maxOf(top, 1.0 / (1.0 + exp(-(a + b * ln(p / (1 - p))))))
                cif[i] = top
            }
        }
        val us = horizons.map { cif[Math.round(it * stepsPerYear).toInt() - 1] }
        val ratio = indiaRatios?.get(if (input.male) "male" else "female")?.get(ageBand(input.age))
        return Result(us, ratio?.let { r -> us.map { 1.0 - (1.0 - it).pow(r) } })
    }

    companion object {
        const val ASSET = "survival_model.json"
        const val AGE_MIN = 30.0
        const val AGE_MAX = 79.0
        private val BANDS = listOf("30-39", "40-49", "50-59", "60-69", "70-79")
        private val FEATURES = setOf("age", "male", "sbp", "bmi", "diabetes", "smoker", "pulse")

        fun ageBand(age: Double): String = BANDS[((age.toInt() - 30) / 10).coerceIn(0, BANDS.size - 1)]

        /** The bundled model, or null when no export ships with this build or it is damaged (fails closed). */
        fun load(context: Context): SurvivalModel? = runCatching {
            parse(context.assets.open(ASSET).bufferedReader().use { it.readText() })
        }.getOrNull()

        fun parse(text: String): SurvivalModel {
            val o = JSONObject(text)
            require(o.getInt("format") == 1) { "unknown format" }
            fun arr(key: String) = o.getJSONArray(key).let { a -> DoubleArray(a.length()) { a.getDouble(it) } }
            val features = o.getJSONArray("features").let { a -> List(a.length()) { a.getString(it) } }
            require(features.all { it in FEATURES }) { "unknown feature" }
            val n = features.size
            val (mean, sd, be, bo) = listOf(arr("mean"), arr("sd"), arr("beta_event"), arr("beta_other"))
            require(listOf(mean, sd, be, bo).all { it.size == n } && sd.all { it > 0 }) { "bad coefficients" }
            val baseEvent = arr("base_event")
            val baseOther = arr("base_other")
            val grid = o.getInt("grid_per_step")
            val stepsPerYear = o.getInt("steps_per_year")
            require(grid > 0 && baseEvent.size == baseOther.size && baseEvent.size % grid == 0) { "bad baseline" }
            require((baseEvent + baseOther).all { it.isFinite() && it >= 0 }) { "bad baseline" }
            val horizons = o.getJSONArray("horizons_years").let { a -> List(a.length()) { a.getDouble(it) } }
            require(horizons.all { val s = Math.round(it * stepsPerYear); s >= 1 && s <= baseEvent.size / grid }) { "bad horizons" }
            val recal = o.optJSONArray("recalibration")?.let { it.getDouble(0) to it.getDouble(1) }
            val india = o.optJSONObject("india")?.getJSONObject("ratios")?.let { r ->
                listOf("male", "female").associateWith { sex ->
                    val bands = r.getJSONObject(sex)
                    BANDS.associateWith { b -> bands.getDouble(b).also { v -> require(v > 0 && v.isFinite()) { "bad ratio" } } }
                }
            }
            return SurvivalModel(
                o.getString("version"), o.getString("caveat"), horizons, features, mean, sd, be, bo,
                baseEvent, baseOther, grid, stepsPerYear, recal, india,
            )
        }
    }
}
