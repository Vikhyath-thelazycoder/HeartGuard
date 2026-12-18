package dev.heartguard.app.risk

import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.round

/**
 * Kotlin copy of the WHO 2019 engine in src/heartguard/risk/who_cvd.py (South Asia recalibration),
 * so the IoT risk screen works on the phone without a server (T-18.9). Only the 10-year risk and
 * its chart band; heart age and What-If stay on the website.
 *
 * Coefficients come from configs/who_cvd_coefficients.yaml. WhoCvdTest checks this copy against all
 * 2,100 published chart cells (configs/who_cvd_south_asia_charts.json) and against the Python engine.
 */
object WhoCvd {
    enum class Model { LABORATORY, NON_LABORATORY }

    /** One person's values. There is no heart-rate field: HR is not an input of the WHO model. */
    data class Input(
        val age: Double,
        val male: Boolean,
        val smoker: Boolean,
        val sbp: Double,
        val bmi: Double? = null,
        val diabetes: Boolean? = null,
        val cholesterolMmol: Double? = null,
    )

    data class Result(
        val model: Model?,
        /** 0–1, null when no number may be shown. */
        val tenYearRisk: Double?,
        val riskPercent: Int?,
        val band: String?,
        val notes: List<String>,
    ) {
        val applicable: Boolean get() = tenYearRisk != null
    }

    const val AGE_MIN = 40.0
    const val AGE_MAX = 74.0
    const val MG_DL_PER_MMOL = 38.67
    private val SBP_PLAUSIBLE = 90.0..200.0

    private const val C_AGE = 60.0
    private const val C_SBP = 120.0
    private const val C_CHOL = 6.0
    private const val C_BMI = 25.0

    private class Terms(val main: Map<String, Double>, val age: Double)
    private class Scale(val s1: Double, val s2: Double)

    // [model][outcome][sex] → factor → (main, age interaction)
    private fun t(age: Double, vararg f: Pair<String, Pair<Double, Double>>) =
        Terms(f.associate { it.first to it.second.first } + f.associate { it.first + "_age" to it.second.second }, age)

    private val BETA: Map<Model, Map<String, Map<Boolean, Terms>>> = mapOf(
        Model.LABORATORY to mapOf(
            "mi" to mapOf(
                true to t(0.0719227, "cholesterol" to (0.2284944 to -0.0045806), "sbp" to (0.0132183 to -0.0001576),
                    "diabetes" to (0.6410114 to -0.0124966), "smoking" to (0.5638109 to -0.0182545)),
                false to t(0.1020713, "cholesterol" to (0.2050377 to -0.0051932), "sbp" to (0.015823 to -0.0001378),
                    "diabetes" to (1.070358 to -0.0234174), "smoking" to (1.053223 to -0.0332666)),
            ),
            "stroke" to mapOf(
                true to t(0.0986578, "cholesterol" to (0.029526 to 0.00142), "sbp" to (0.0222629 to -0.0004147),
                    "diabetes" to (0.6268712 to -0.026302), "smoking" to (0.4981217 to -0.0150561)),
                false to t(0.1056632, "cholesterol" to (0.0257782 to -0.0021387), "sbp" to (0.0206278 to -0.0004897),
                    "diabetes" to (0.8581998 to -0.0209826), "smoking" to (0.7443627 to -0.0200822)),
            ),
        ),
        Model.NON_LABORATORY to mapOf(
            "mi" to mapOf(
                true to t(0.073593, "bmi" to (0.0337219 to -0.0010432), "sbp" to (0.0133937 to -0.0001837),
                    "smoking" to (0.5954767 to -0.0200831)),
                false to t(0.1049418, "bmi" to (0.0257616 to -0.0006537), "sbp" to (0.016726 to -0.0001966),
                    "smoking" to (1.093132 to -0.0343739)),
            ),
            "stroke" to mapOf(
                true to t(0.097674, "bmi" to (0.0159518 to -0.0003516), "sbp" to (0.0227294 to -0.0004374),
                    "smoking" to (0.4999862 to -0.0153895)),
                false to t(0.1046105, "bmi" to (0.0036406 to -0.0000129), "sbp" to (0.0216741 to -0.0005311),
                    "smoking" to (0.7399405 to -0.0203997)),
            ),
        ),
    )

    private val S0 = mapOf("mi" to mapOf(true to 0.954, false to 0.989), "stroke" to mapOf(true to 0.985, false to 0.989))

    private val SCALE: Map<Model, Map<String, Map<Boolean, Scale>>> = mapOf(
        Model.LABORATORY to mapOf(
            "mi" to mapOf(true to Scale(-0.18382836, 0.93699309), false to Scale(-0.48554604, 0.67232148)),
            "stroke" to mapOf(true to Scale(-1.30686557, 0.55695523), false to Scale(-1.15089911, 0.56948246)),
        ),
        Model.NON_LABORATORY to mapOf(
            "mi" to mapOf(true to Scale(-0.21052811, 0.99877115), false to Scale(-0.42031449, 0.69845246)),
            "stroke" to mapOf(true to Scale(-1.35835936, 0.52060507), false to Scale(-1.01943418, 0.58001821)),
        ),
    )

    private fun factors(m: Model) =
        if (m == Model.LABORATORY) listOf("cholesterol", "sbp", "diabetes", "smoking") else listOf("bmi", "sbp", "smoking")

    private fun centred(factor: String, v: Double) = when (factor) {
        "cholesterol" -> v - C_CHOL
        "sbp" -> v - C_SBP
        "bmi" -> v - C_BMI
        else -> v
    }

    private fun outcomeRisk(m: Model, outcome: String, male: Boolean, values: Map<String, Double>): Double {
        val b = BETA.getValue(m).getValue(outcome).getValue(male)
        val ageC = values.getValue("age") - C_AGE
        var lp = b.age * ageC
        for (f in factors(m)) {
            val x = centred(f, values.getValue(f))
            lp += b.main.getValue(f) * x + b.main.getValue(f + "_age") * x * ageC
        }
        val s = SCALE.getValue(m).getValue(outcome).getValue(male)
        val cloglog = ln(-ln(S0.getValue(outcome).getValue(male))) + lp
        return 1.0 - exp(-exp(s.s1 + s.s2 * cloglog))
    }

    fun band(percent: Int): String = when {
        percent < 5 -> "<5%"
        percent < 10 -> "5% to <10%"
        percent < 20 -> "10% to <20%"
        percent < 30 -> "20% to <30%"
        else -> "≥30%"
    }

    /** Laboratory model when cholesterol and diabetes are known, else the BMI model (as on the website). */
    fun compute(input: Input, force: Model? = null): Result {
        val model = force ?: when {
            input.cholesterolMmol != null && input.diabetes != null -> Model.LABORATORY
            input.bmi != null -> Model.NON_LABORATORY
            else -> null
        } ?: return Result(null, null, null, null, listOf("needs_cholesterol_and_diabetes_or_bmi"))
        val missing = buildList {
            if (model == Model.LABORATORY && input.cholesterolMmol == null) add("missing_total_cholesterol_mmol")
            if (model == Model.LABORATORY && input.diabetes == null) add("missing_diabetes")
            if (model == Model.NON_LABORATORY && input.bmi == null) add("missing_bmi")
        }
        if (missing.isNotEmpty()) return Result(model, null, null, null, missing)
        if (input.age !in AGE_MIN..AGE_MAX) return Result(model, null, null, null, listOf("age_outside_model_range"))
        val notes = buildList {
            if (input.sbp !in SBP_PLAUSIBLE) add("sbp_unusual_please_recheck")
            if (model == Model.NON_LABORATORY) add("bmi_model_used_cholesterol_unknown")
        }
        val values = buildMap {
            put("age", input.age); put("sbp", input.sbp); put("smoking", if (input.smoker) 1.0 else 0.0)
            if (model == Model.LABORATORY) {
                put("cholesterol", input.cholesterolMmol!!); put("diabetes", if (input.diabetes!!) 1.0 else 0.0)
            } else {
                put("bmi", input.bmi!!)
            }
        }
        val mi = outcomeRisk(model, "mi", input.male, values)
        val stroke = outcomeRisk(model, "stroke", input.male, values)
        val risk = 1.0 - (1.0 - mi) * (1.0 - stroke)
        val pct = round(risk * 100).toInt() // half to even, like Python's round()
        return Result(model, risk, pct, band(pct), notes)
    }
}