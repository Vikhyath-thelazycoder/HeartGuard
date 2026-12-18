package dev.heartguard.app.ui.screens

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.heartguard.app.contract.EventType
import dev.heartguard.app.contract.VitalsFlag
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.data.BpAdvice
import dev.heartguard.app.data.BpReading
import dev.heartguard.app.data.BpStore
import dev.heartguard.app.data.DailySummaries
import dev.heartguard.app.data.DemoPlayer
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.bpAdvice
import dev.heartguard.app.data.bpInputProblem
import dev.heartguard.app.data.LinkState
import dev.heartguard.app.data.LoggedEvent
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.data.ValidationLog
import dev.heartguard.app.engine.AlertLogEntry
import dev.heartguard.app.engine.Emergency
import dev.heartguard.app.online.Online
import dev.heartguard.app.ui.theme.Tokens
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.warningColor
import kotlinx.coroutines.delay
import java.text.DateFormat
import java.util.Date

/** Live monitor (docs/28 §5): phone = one column, tablet (≥ 600 dp) = two columns. */
@Composable
fun LiveScreen(onRetry: () -> Unit, onEcg: () -> Unit, onContacts: () -> Unit, onRisk: () -> Unit, onStop: () -> Unit, onDeleteData: () -> Unit) {
    val link by MonitorRepository.link.collectAsStateWithLifecycle()
    val history by MonitorRepository.history.collectAsStateWithLifecycle()
    val events by MonitorRepository.events.collectAsStateWithLifecycle()
    val lastSeen by MonitorRepository.lastSeenMillis.collectAsStateWithLifecycle()
    val alerts by Emergency.log.collectAsStateWithLifecycle()
    val demo by MonitorRepository.demo.collectAsStateWithLifecycle()
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(1_000)
            now = System.currentTimeMillis()
        }
    }
    val last = history.lastOrNull()
    val silentSeconds = if (lastSeen == 0L) 0 else ((now - lastSeen) / 1000).toInt()

    val current = isCurrentReading(link, silentSeconds, demo != null, last?.has(VitalsFlag.BUFFERED) == true)

    BoxWithConstraints(Modifier.padding(Tokens.s4)) {
        val wide = maxWidth >= 600.dp
        val status: @Composable () -> Unit = {
            StatusPanel(link, last, silentSeconds, demo, current)
            if (demo == null && link != LinkState.CONNECTED) {
                var showRetry by remember { mutableStateOf(false) }
                var attempt by remember { mutableStateOf(0) }
                LaunchedEffect(link, attempt) {
                    if (link == LinkState.CONNECTING || attempt > 0) delay(8_000)
                    showRetry = true
                }
                if (showRetry) {
                    if (link == LinkState.CONNECTING) {
                        Text("Waiting for the saved kit. Check its power and keep it near this phone.")
                    }
                    OutlinedButton(onClick = {
                        showRetry = false
                        attempt++
                        onRetry()
                    }, modifier = Modifier.fillMaxWidth()) {
                        Text(if (link == LinkState.IDLE) "Resume monitoring" else "Retry connection")
                    }
                }
            }
            ContactsPanel(onContacts) // near the top: without contacts an alarm tells nobody
        }
        val vitals: @Composable () -> Unit = { VitalsPanel(last.takeIf { current }, history) }
        val side: @Composable () -> Unit = {
            BloodPressurePanel()
            OutlinedButton(onClick = onRisk, modifier = Modifier.fillMaxWidth()) { Text("IoT risk: my 10-year risk") }
            OutlinedButton(onClick = onEcg, modifier = Modifier.fillMaxWidth()) { Text("Record a 30-second ECG") }
            DemoPanel(demo)
            EventsPanel(events, alerts, onStop, onDeleteData)
        }
        if (wide) {
            Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s5)) {
                Column(Modifier.weight(1.4f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(Tokens.s4)) {
                    status(); vitals()
                }
                Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(Tokens.s4)) {
                    side()
                }
            }
        } else {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(Tokens.s4)) {
                status(); vitals(); side()
            }
        }
    }
}

internal fun isCurrentReading(link: LinkState, age: Int, demo: Boolean, buffered: Boolean): Boolean =
    demo || (link == LinkState.CONNECTED && !buffered && age in 0..IotConfig.DISCONNECT_SECONDS)

internal fun elapsedLabel(seconds: Int): String = when {
    seconds >= 3600 -> "${seconds / 3600} h ${seconds % 3600 / 60} min"
    seconds >= 60 -> "${seconds / 60} min ${seconds % 60} s"
    else -> "${seconds.coerceAtLeast(0)} s"
}

@Composable
private fun StatusPanel(link: LinkState, last: VitalsFrame?, silentSeconds: Int, demo: String?, current: Boolean) {
    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s3)) {
        SectionHeader("Live", "Your heart now")
        if (demo != null) {
            Notice(Tone.WARNING, "Demo: simulated readings", "Playing \"$demo\". These are not your readings. Kit readings resume when it ends.")
        }
        Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            val linkColor = if (link == LinkState.CONNECTED) successColor else warningColor
            Chip(linkWord(link), linkColor)
            if (last != null) {
                val batt = last.batteryPct
                Chip(if (current) "Battery $batt %" else "Last battery $batt %", if (batt <= IotConfig.BATTERY_LOW_PCT) warningColor else MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        when {
            link == LinkState.NO_PERMISSION -> Notice(Tone.ERROR, "Cannot connect:", "Bluetooth permission was turned off. Allow it in Settings.")
            link == LinkState.BLUETOOTH_OFF -> Notice(Tone.ERROR, "Cannot connect:", "Bluetooth is off. Turn it on to keep monitoring.")
            silentSeconds > IotConfig.DISCONNECT_SECONDS -> Notice(
                Tone.WARNING, "Kit disconnected",
                "No readings for ${elapsedLabel(silentSeconds)}. Bring the kit closer. Readings it stores meanwhile are added when it reconnects.",
            )
            last != null && !current -> Notice(Tone.WARNING, "Waiting for live readings", "Check the kit power and connection.")
            last != null && !last.contact -> Notice(Tone.WARNING, "Sensor off", "Put your finger back on the sensor. This is not an emergency.")
            last != null && last.batteryPct <= IotConfig.BATTERY_CRITICAL_PCT -> Notice(Tone.WARNING, "Battery almost empty", "Monitoring will stop soon. Charge the kit.")
        }
    }
}

@Composable
private fun VitalsPanel(last: VitalsFrame?, history: List<VitalsFrame>) {
    val reliable = last != null && last.contact && last.signalQuality >= IotConfig.SIGNAL_QUALITY_MIN
    Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s3)) {
        Metric("Heart rate", last?.takeIf { it.contact && it.hrBpm > 0 }?.hrBpm?.toString() ?: "—", "bpm", Modifier.weight(1f))
        Metric("Oxygen (SpO₂)", last?.takeIf { it.contact && it.spo2Pct > 0 }?.spo2Pct?.toString() ?: "—", "%", Modifier.weight(1f))
    }
    if (last != null && last.contact) {
        Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Chip(
                if (reliable) "✓ Signal good (${last.signalQuality})" else "⚠ Unreliable signal (${last.signalQuality})",
                if (reliable) successColor else warningColor,
            )
            Chip("Movement ${"%.2f".format(last.motionG)} g", MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (last.has(VitalsFlag.FALL_CANDIDATE)) Notice(Tone.WARNING, "Strong impact detected", "If you fell and are hurt, call 112.")
    }
    val recent = history.takeLast(300)
    TrendChart("HEART RATE, LAST 5 MIN", "Heart rate", "bpm", recent, 40f, 160f, listOf(60f, 100f, 140f)) { it.hrBpm }
    TrendChart("OXYGEN (SpO₂), LAST 5 MIN", "Oxygen", "%", recent, 80f, 100f, listOf(85f, 90f, 95f)) { it.spo2Pct }
    EmergencyBanner()
}

@Composable
private fun Metric(label: String, value: String, unit: String, modifier: Modifier) {
    Card(modifier) {
        Column(Modifier.padding(Tokens.s4)) {
            Text(label.uppercase(), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(verticalAlignment = androidx.compose.ui.Alignment.Bottom) {
                Text(value, style = MaterialTheme.typography.displayLarge)
                Text(" $unit", style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(bottom = 10.dp))
            }
        }
    }
}

/** One vital over the last 5 minutes; gaps where there was no reliable value. */
@Composable
private fun TrendChart(
    title: String, name: String, unit: String, points: List<VitalsFrame>,
    lo: Float, hi: Float, gridAt: List<Float>, value: (VitalsFrame) -> Int,
) {
    val line = MaterialTheme.colorScheme.primary
    val grid = MaterialTheme.colorScheme.outlineVariant
    val ok = { p: VitalsFrame -> p.contact && p.signalQuality >= IotConfig.SIGNAL_QUALITY_MIN && value(p) > 0 }
    val valid = points.filter(ok)
    val summary = if (valid.isEmpty()) "No ${name.lowercase()} readings yet" else
        "$name last ${(points.size + 59) / 60} min: ${valid.minOf(value)} to ${valid.maxOf(value)} $unit"
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text(title, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Canvas(Modifier.fillMaxWidth().height(120.dp).semantics { contentDescription = summary }) {
                for (g in gridAt) {
                    val y = size.height * (1 - (g - lo) / (hi - lo))
                    drawLine(grid, Offset(0f, y), Offset(size.width, y), 1f)
                }
                if (points.size < 2) return@Canvas
                val path = Path()
                var drawing = false
                points.forEachIndexed { i, p ->
                    val x = size.width * i / (points.size - 1)
                    if (!ok(p)) {
                        drawing = false
                    } else {
                        val y = size.height * (1 - ((value(p).toFloat() - lo) / (hi - lo)).coerceIn(0f, 1f))
                        if (drawing) path.lineTo(x, y) else path.moveTo(x, y)
                        drawing = true
                    }
                }
                drawPath(path, line, style = Stroke(width = 4f))
            }
            Text(summary, style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun EventsPanel(events: List<LoggedEvent>, alerts: List<AlertLogEntry>, onStop: () -> Unit, onDeleteData: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s3)) {
        Text("ALERT HISTORY", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (alerts.isEmpty()) Text("No danger signs so far.", style = MaterialTheme.typography.bodySmall)
        val clock = DateFormat.getTimeInstance(DateFormat.SHORT)
        for (a in alerts.take(10)) {
            Text("${clock.format(Date(a.atMs))} · ${a.sign.label}: ${a.outcome}", style = MaterialTheme.typography.bodyMedium)
        }
        Text("RECENT EVENTS", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (events.isEmpty()) Text("None yet.", style = MaterialTheme.typography.bodySmall)
        val time = DateFormat.getTimeInstance(DateFormat.SHORT)
        for (e in events.take(10)) {
            Text("${time.format(Date(e.atMillis))} · ${eventWord(e.event.type, e.event.value)}", style = MaterialTheme.typography.bodyMedium)
        }
        OutlinedButton(onClick = onStop, modifier = Modifier.fillMaxWidth()) { Text("Stop monitoring") }
        OutlinedButton(onClick = onDeleteData, modifier = Modifier.fillMaxWidth()) { Text("Delete my data and unpair") }
    }
}

private fun eventWord(type: EventType, value: Int) = when (type) {
    EventType.FALL_CANDIDATE -> "Strong impact (${value / 100.0} g)"
    EventType.SENSOR_OFF -> "Sensor came off"
    EventType.LOW_BATTERY -> "Battery low ($value %)"
    EventType.BUFFER_FULL -> "Kit storage full after $value min away"
}

private fun linkWord(link: LinkState) = when (link) {
    LinkState.CONNECTED -> "✓ Connected"
    LinkState.CONNECTING -> "Connecting…"
    LinkState.SCANNING -> "Searching…"
    LinkState.DISCONNECTED -> "⚠ Reconnecting…"
    LinkState.BLUETOOTH_OFF -> "⚠ Bluetooth off"
    LinkState.NO_PERMISSION -> "✕ No permission"
    LinkState.IDLE -> "Not monitoring"
}

/** Who gets an alert if the countdown runs out (T-18.7). */
@Composable
private fun ContactsPanel(onOpen: () -> Unit) {
    val session by Online.session.collectAsStateWithLifecycle()
    val contacts by Online.contacts.collectAsStateWithLifecycle()
    LaunchedEffect(session) {
        if (session != null) try { Online.refreshContacts() } catch (_: java.io.IOException) {} // shown as last known
    }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text("EMERGENCY CONTACTS", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            val linked = contacts.count { it.accepted }
            when {
                session == null -> Text("Not set up. If you don’t answer the countdown, nobody is told.", style = MaterialTheme.typography.bodyMedium)
                contacts.isEmpty() -> Text("No contacts yet. If you don’t answer the countdown, nobody is told.", style = MaterialTheme.typography.bodyMedium)
                else -> Text(
                    "$linked of ${contacts.size} linked: " + contacts.joinToString { (if (it.accepted) "✓ " else "") + it.name },
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            OutlinedButton(onClick = onOpen, modifier = Modifier.fillMaxWidth()) {
                Text(if (session == null) "Set up contacts" else "Manage contacts")
            }
        }
    }
}

/** Cuff readings typed in by the user, with advice from the two BP rules (docs/28 §6.1). */
@Composable
private fun BloodPressurePanel() {
    val context = LocalContext.current
    val readings by BpStore.readings.collectAsStateWithLifecycle()
    var sys by remember { mutableStateOf("") }
    var dia by remember { mutableStateOf("") }
    var problem by remember { mutableStateOf<String?>(null) }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text("BLOOD PRESSURE (FROM A CUFF)", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
                OutlinedTextField(
                    sys, { sys = it.filter(Char::isDigit).take(3) }, label = { Text("Top") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.weight(1f),
                )
                OutlinedTextField(
                    dia, { dia = it.filter(Char::isDigit).take(3) }, label = { Text("Bottom") }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.weight(1f),
                )
            }
            Button(
                onClick = {
                    problem = bpInputProblem(sys.toIntOrNull(), dia.toIntOrNull())
                    if (problem == null) {
                        BpStore.add(context, BpReading(System.currentTimeMillis(), sys.toInt(), dia.toInt()))
                        sys = ""; dia = ""
                    }
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Save reading") }
            problem?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            readings.firstOrNull()?.let { r ->
                when (bpAdvice(r.systolic, r.diastolic)) {
                    BpAdvice.CRISIS -> Notice(
                        Tone.ERROR, "Very high: ${r.systolic}/${r.diastolic}",
                        "Sit quietly 5 minutes and measure again. If it stays this high, or you have chest pain, breathlessness, weakness or trouble speaking, call 112.",
                    )
                    BpAdvice.LOW -> Notice(
                        Tone.WARNING, "Low: ${r.systolic}/${r.diastolic}",
                        "Sit or lie down and measure again. If you feel faint, confused or short of breath, call 112.",
                    )
                    BpAdvice.NONE -> Unit
                }
            }
            val clock = DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT)
            for (r in readings.take(5)) {
                Text("${clock.format(Date(r.atMs))} · ${r.systolic}/${r.diastolic} mmHg", style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

/** Debug builds: replay a simulator scenario to show the screens and the alarm without the kit. */
@Composable
private fun DemoPanel(demo: String?) {
    val context = LocalContext.current
    if (!remember { DemoPlayer.available(context) }) return
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text("DEMO (TEST BUILD ONLY)", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("Plays simulated readings through the real alarm. Danger demos sound the alarm after about 1–2 minutes.", style = MaterialTheme.typography.bodySmall)
            if (demo != null) {
                OutlinedButton(onClick = { DemoPlayer.stop() }, modifier = Modifier.fillMaxWidth()) { Text("Stop demo") }
            } else {
                for ((key, label) in DemoPlayer.SHOWN) {
                    OutlinedButton(onClick = { DemoPlayer.start(context, key) }, modifier = Modifier.fillMaxWidth()) { Text(label) }
                }
            }
            // T-18.10: timing rows for `heartguard iot validate` (docs/28 §12).
            var exported by remember { mutableStateOf<String?>(null) }
            OutlinedButton(
                onClick = {
                    val dir = java.io.File(context.filesDir, "validation")
                    exported = try {
                        val files = ValidationLog.export(dir, DailySummaries.days.value)
                        "Wrote ${files.size} files. On the Mac: tools/iot/pull_validation.sh patient (or caregiver)"
                    } catch (e: java.io.IOException) {
                        "Could not write the files: ${e.message}"
                    }
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Export validation log") }
            exported?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        }
    }
}
