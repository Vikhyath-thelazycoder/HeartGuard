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
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.heartguard.app.contract.EventType
import dev.heartguard.app.contract.VitalsFlag
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.LinkState
import dev.heartguard.app.data.LoggedEvent
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.ui.theme.Tokens
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.warningColor
import kotlinx.coroutines.delay
import java.text.DateFormat
import java.util.Date

/** Live monitor (docs/28 §5): phone = one column, tablet (≥ 600 dp) = two columns. */
@Composable
fun LiveScreen(onStop: () -> Unit, onDeleteData: () -> Unit) {
    val link by MonitorRepository.link.collectAsStateWithLifecycle()
    val history by MonitorRepository.history.collectAsStateWithLifecycle()
    val events by MonitorRepository.events.collectAsStateWithLifecycle()
    val lastSeen by MonitorRepository.lastSeenMillis.collectAsStateWithLifecycle()
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(1_000)
            now = System.currentTimeMillis()
        }
    }
    val last = history.lastOrNull()
    val silentSeconds = if (lastSeen == 0L) 0 else ((now - lastSeen) / 1000).toInt()

    BoxWithConstraints(Modifier.padding(Tokens.s4)) {
        val wide = maxWidth >= 600.dp
        val status: @Composable () -> Unit = { StatusPanel(link, last, silentSeconds) }
        val vitals: @Composable () -> Unit = { VitalsPanel(last, history) }
        val side: @Composable () -> Unit = { EventsPanel(events, onStop, onDeleteData) }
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

@Composable
private fun StatusPanel(link: LinkState, last: VitalsFrame?, silentSeconds: Int) {
    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s3)) {
        SectionHeader("Live", "Your heart now")
        Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            val linkColor = if (link == LinkState.CONNECTED) successColor else warningColor
            Chip(linkWord(link), linkColor)
            if (last != null) {
                val batt = last.batteryPct
                Chip("Battery $batt %", if (batt <= IotConfig.BATTERY_LOW_PCT) warningColor else MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        when {
            link == LinkState.NO_PERMISSION -> Notice(Tone.ERROR, "Cannot connect:", "Bluetooth permission was turned off. Allow it in Settings.")
            link == LinkState.BLUETOOTH_OFF -> Notice(Tone.ERROR, "Cannot connect:", "Bluetooth is off. Turn it on to keep monitoring.")
            silentSeconds > IotConfig.DISCONNECT_SECONDS -> Notice(
                Tone.WARNING, "Kit disconnected",
                "No readings for $silentSeconds s. Bring the kit closer. Readings it stores meanwhile are added when it reconnects.",
            )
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
    HrChart(history.takeLast(300))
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

/** Heart rate over the last 5 minutes; gaps where there was no reliable value. */
@Composable
private fun HrChart(points: List<VitalsFrame>) {
    val line = MaterialTheme.colorScheme.primary
    val grid = MaterialTheme.colorScheme.outlineVariant
    val valid = points.filter { it.contact && it.hrBpm > 0 }
    val summary = if (valid.isEmpty()) "No heart-rate readings yet" else
        "Heart rate last ${points.size / 60 + 1} min: ${valid.minOf { it.hrBpm }} to ${valid.maxOf { it.hrBpm }} bpm"
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text("HEART RATE, LAST 5 MIN", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Canvas(Modifier.fillMaxWidth().height(140.dp).semantics { contentDescription = summary }) {
                val lo = 40f
                val hi = 160f
                for (bpm in listOf(60f, 100f, 140f)) {
                    val y = size.height * (1 - (bpm - lo) / (hi - lo))
                    drawLine(grid, Offset(0f, y), Offset(size.width, y), 1f)
                }
                if (points.size < 2) return@Canvas
                val path = Path()
                var drawing = false
                points.forEachIndexed { i, p ->
                    val x = size.width * i / (points.size - 1)
                    if (!p.contact || p.hrBpm == 0) {
                        drawing = false
                    } else {
                        val y = size.height * (1 - ((p.hrBpm.toFloat() - lo) / (hi - lo)).coerceIn(0f, 1f))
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
private fun EventsPanel(events: List<LoggedEvent>, onStop: () -> Unit, onDeleteData: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s3)) {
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
