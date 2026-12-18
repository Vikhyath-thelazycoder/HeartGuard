package dev.heartguard.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.heartguard.app.data.BpStore
import dev.heartguard.app.data.DailySummaries
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.Profile
import dev.heartguard.app.risk.IotRisk
import dev.heartguard.app.risk.RiskDemo
import dev.heartguard.app.risk.SurvivalModel
import dev.heartguard.app.risk.WhoCvd
import dev.heartguard.app.ui.theme.Tokens
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.warningColor
import java.time.LocalDate
import java.time.ZoneId
import kotlin.math.roundToInt

/**
 * IoT risk mode (T-18.9, docs/28 §8). The 10-year number is the WHO 2019 engine (South Asia) with the
 * cuff average the user confirms. When the P19 NHANES export ships in the app (assets/survival_model.json),
 * risk of dying from heart disease at 1-10 years is shown too (T-19.5); without it the WHO number stays
 * alone (D-62). A demo shows the whole screen with a made-up person and sample data.
 */
@Composable
fun RiskScreen(profile: Profile?, onBack: () -> Unit) {
    var demo by rememberSaveable { mutableStateOf(false) }
    val myDays by DailySummaries.days.collectAsStateWithLifecycle()
    val myBp by BpStore.readings.collectAsStateWithLifecycle()
    val now = remember(demo) { System.currentTimeMillis() }
    val zone = ZoneId.systemDefault()
    val today = LocalDate.now(zone).toEpochDay()
    val days = if (demo) remember(today) { RiskDemo.days(today) } else myDays
    val bpReadings = if (demo) remember(now) { RiskDemo.readings(now) } else myBp
    val person = if (demo) RiskDemo.person else profile

    val device = IotRisk.device(days, today)
    val bp = IotRisk.bp(bpReadings, now)
    val trend = IotRisk.trend(days, bpReadings, now, zone)
    val context = LocalContext.current
    val survival = remember { SurvivalModel.load(context) }

    Column(
        Modifier.widthIn(max = 720.dp).padding(Tokens.s4).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4),
    ) {
        SectionHeader("IoT risk", "Your 10-year risk from home readings", "Uses your profile and the average of your own cuff readings.")
        if (demo) Notice(Tone.WARNING, "Demo: sample data", "A made-up person (52, male, smoker, BMI 27) with 12 weeks of sample readings. Your own data is not shown or changed.")
        if (person == null) {
            Notice(Tone.WARNING, "No profile yet", "Fill in your profile first.")
        } else {
            DevicePanel(device)
            BpPanel(bp)
            ResultPanel(person, bp, device, survival, key = demo)
            TrendPanel(trend)
        }
        OutlinedButton(onClick = { demo = !demo }, modifier = Modifier.fillMaxWidth()) {
            Text(if (demo) "Back to my data" else "Try demo")
        }
        OutlinedButton(onClick = onBack, modifier = Modifier.fillMaxWidth()) { Text("Back to Live") }
        EmergencyBanner()
    }
}

@Composable
private fun Label(text: String) =
    Text(text, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)

@Composable
private fun DevicePanel(device: IotRisk.DeviceAverages) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Label("FROM THE KIT, LAST ${IotConfig.RISK_DEVICE_WINDOW_DAYS} DAYS")
            Text(
                "${device.goodDays} of ${IotConfig.RISK_DEVICE_WINDOW_DAYS} days worn ${IotConfig.RISK_MIN_WEAR_HOURS} h or more " +
                    "(needs ${IotConfig.RISK_MIN_DAYS}).",
                style = MaterialTheme.typography.bodyMedium,
            )
            if (device.enough) {
                Text("Resting heart rate: ${device.restingHr?.roundToInt() ?: "—"} bpm", style = MaterialTheme.typography.bodyLarge)
                Text("Oxygen (SpO₂): ${device.spo2?.let { "%.1f".format(it) } ?: "—"} %", style = MaterialTheme.typography.bodyLarge)
            } else {
                Text("Wear the kit more to see your averages.", style = MaterialTheme.typography.bodySmall)
            }
            Text("Shown for you only. Heart rate and oxygen are not used in the WHO 10-year risk; the resting heart rate is one input of the multi-year risk below.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun BpPanel(bp: IotRisk.BpAverage) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Label("BLOOD PRESSURE FROM YOUR CUFF, LAST ${IotConfig.RISK_BP_WINDOW_DAYS} DAYS")
            if (bp.enough) {
                Text("Average ${bp.systolic!!.roundToInt()}/${bp.diastolic!!.roundToInt()} mmHg from ${bp.count} readings", style = MaterialTheme.typography.bodyLarge)
            } else {
                val more = IotConfig.RISK_MIN_BP_READINGS - bp.count
                Text(
                    "${bp.count} reading${if (bp.count == 1) "" else "s"}. Add $more more on the Live screen " +
                        "(at least ${IotConfig.RISK_MIN_BP_READINGS} in ${IotConfig.RISK_BP_WINDOW_DAYS} days, so one odd reading does not change your risk).",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
    }
}

@Composable
private fun ResultPanel(person: Profile, bp: IotRisk.BpAverage, device: IotRisk.DeviceAverages, survival: SurvivalModel?, key: Boolean) {
    // Confirmation is per average: a new reading or switching demo asks again.
    var confirmed by remember(key, bp.systolic) { mutableStateOf(false) }
    var chol by remember(key) { mutableStateOf("") }
    val cholValue = chol.toDoubleOrNull()?.takeIf { it in 70.0..500.0 }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Label("10-YEAR RISK OF HEART ATTACK OR STROKE")
            OutlinedTextField(
                chol, { chol = it.filter(Char::isDigit).take(3) },
                label = { Text("Total cholesterol, mg/dL (optional, from a lab report)") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.fillMaxWidth(),
            )
            if (chol.isNotEmpty() && cholValue == null) {
                Text("Cholesterol should be between 70 and 500 mg/dL.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
            }
            if (!bp.enough) {
                Text("Needs ${IotConfig.RISK_MIN_BP_READINGS} cuff readings first.", style = MaterialTheme.typography.bodyMedium)
                return@Column
            }
            val sbp = bp.systolic!!.roundToInt()
            if (!confirmed) {
                Text("Is $sbp mmHg (the top number) your usual blood pressure? It is the average of your last ${bp.count} readings.", style = MaterialTheme.typography.bodyMedium)
                Button(onClick = { confirmed = true }, modifier = Modifier.fillMaxWidth()) { Text("Yes, use $sbp mmHg") }
                return@Column
            }
            val result = IotRisk.risk(person, bp, cholValue) ?: return@Column
            if (!result.applicable) {
                val why = if ("age_outside_model_range" in result.notes)
                    "The WHO model covers ages ${WhoCvd.AGE_MIN.toInt()}–${WhoCvd.AGE_MAX.toInt()}, so no number is shown for your age."
                else "Some profile values are missing."
                Notice(Tone.NEUTRAL, "No risk number", why)
                return@Column
            }
            val pct = result.riskPercent!!
            val color = if (pct >= 10) warningColor else successColor
            Row(verticalAlignment = androidx.compose.ui.Alignment.Bottom) {
                Text("$pct", style = MaterialTheme.typography.displayLarge, color = color)
                Text(" %  ·  band ${result.band}", style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(bottom = 10.dp))
            }
            Text(
                "About $pct in 100 people with these values have a heart attack or stroke within 10 years.",
                style = MaterialTheme.typography.bodyMedium,
            )
            val model = if (result.model == WhoCvd.Model.LABORATORY) "with cholesterol and diabetes" else "BMI-based (no cholesterol)"
            Text(
                "WHO 2019 risk chart model, South Asia, $model. Uses age, sex, smoking and your cuff average $sbp mmHg. " +
                    "Not a diagnosis.",
                style = MaterialTheme.typography.bodySmall,
            )
            MultiYear(person, sbp.toDouble(), device, survival)
            if ("sbp_unusual_please_recheck" in result.notes) {
                Notice(Tone.WARNING, "Unusual blood pressure", "Check the cuff readings; very high or low values make the estimate less reliable.")
            }
            OutlinedButton(onClick = { confirmed = false }, modifier = Modifier.fillMaxWidth()) { Text("Change") }
        }
    }
}

@Composable
private fun TrendPanel(trend: IotRisk.Trend) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Label("TREND: LAST ${IotConfig.TREND_RECENT_DAYS} DAYS VS YOUR EARLIER WEEKS")
            val (word, tone) = when (trend.overall) {
                IotRisk.Direction.RISING -> "Rising (${trend.score} of 3 signs)" to Tone.WARNING
                IotRisk.Direction.STABLE -> "Stable" to Tone.SUCCESS
                IotRisk.Direction.IMPROVING -> "Improving" to Tone.SUCCESS
                IotRisk.Direction.NOT_ENOUGH_DATA -> "Not enough data yet" to Tone.NEUTRAL
            }
            Notice(
                tone, word,
                if (trend.overall == IotRisk.Direction.NOT_ENOUGH_DATA)
                    "Needs about ${IotConfig.TREND_MIN_BASELINE_DAYS + IotConfig.TREND_MIN_RECENT_DAYS} worn days over several weeks, or cuff readings across them."
                else "A comparison with your own past readings. It is not a probability or a diagnosis. If you are worried, see a doctor.",
            )
            for (s in trend.signals) {
                val dir = when (s.direction) {
                    IotRisk.Direction.RISING -> if (s.unit == "%") "falling" else "rising"
                    IotRisk.Direction.IMPROVING -> "better"
                    IotRisk.Direction.STABLE -> "stable"
                    IotRisk.Direction.NOT_ENOUGH_DATA -> "not enough data"
                }
                val values = if (s.before != null && s.recent != null)
                    ": ${fmt(s.before, s.unit)} → ${fmt(s.recent, s.unit)} ${s.unit}" else ""
                Text("${s.name}$values ($dir)", style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

private fun fmt(v: Double, unit: String) = if (unit == "%") "%.1f".format(v) else v.roundToInt().toString()

/** P19 numbers at every horizon, or why they are not shown. */
@Composable
private fun MultiYear(person: Profile, sbp: Double, device: IotRisk.DeviceAverages, survival: SurvivalModel?) {
    Label("RISK OF DYING FROM HEART DISEASE, 1 TO 10 YEARS")
    if (survival == null) {
        Text("Not in this version of the app yet. It needs the NHANES model to be trained and checked first.", style = MaterialTheme.typography.bodySmall)
        return
    }
    val m = person.heightCm / 100.0
    val hr = device.restingHr
    if (m <= 0 || person.weightKg <= 0 || hr == null) {
        Text("Needs your height and weight in the profile and a resting heart rate from the kit (wear it more).", style = MaterialTheme.typography.bodySmall)
        return
    }
    val input = SurvivalModel.Input(
        age = person.age.toDouble(), male = person.sex.equals("male", ignoreCase = true), sbp = sbp,
        bmi = person.weightKg / (m * m), diabetes = person.diabetes, smoker = person.smoker, pulse = hr,
    )
    if (!survival.applicable(input)) {
        Text("The model covers ages ${SurvivalModel.AGE_MIN.toInt()}–${SurvivalModel.AGE_MAX.toInt()}, so no number is shown for your age.", style = MaterialTheme.typography.bodySmall)
        return
    }
    val r = survival.risk(input)
    val shown = r.india ?: r.us
    for ((i, h) in survival.horizons.withIndex()) {
        val years = if (h % 1.0 == 0.0) "${h.toInt()}" else "$h"
        Text("$years year${if (h == 1.0) "" else "s"}: ${"%.1f".format(shown[i] * 100)} %", style = MaterialTheme.typography.bodyLarge)
    }
    Text(
        (if (r.india != null) "Adjusted to Indian heart-disease death rates for your age and sex. " else "US level: Indian rates are not added yet. ") +
            survival.caveat,
        style = MaterialTheme.typography.bodySmall,
    )
}
