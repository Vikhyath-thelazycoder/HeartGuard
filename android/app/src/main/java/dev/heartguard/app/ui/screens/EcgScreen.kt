package dev.heartguard.app.ui.screens

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import dev.heartguard.app.data.LinkState
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.ecg.Capture
import dev.heartguard.app.ecg.EcgModel
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first
import org.json.JSONArray
import org.json.JSONObject

@Composable
fun EcgScreen(back: () -> Unit) {
    val assets = LocalContext.current.assets
    val scope = rememberCoroutineScope()
    val link by MonitorRepository.link.collectAsState()
    val progress by Capture.progress.collectAsState()
    var task by remember { mutableStateOf<Job?>(null) }
    var trace by remember { mutableStateOf<DoubleArray?>(null) }
    var message by remember { mutableStateOf("") }
    var source by remember { mutableStateOf("") }
    var confirm by remember { mutableStateOf(false) }
    fun load(file: String) = assets.open(file).bufferedReader().use { it.readText() }

    fun checkLoosePads() {
        if (task != null || link != LinkState.CONNECTED) return
        trace = null
        source = "Pads-off test · No rhythm analysis"
        message = "Keep all electrodes off your body. Checking for a lead warning…"
        task = scope.launch {
            val kit = Capture.kit
            try {
                // Keep the capture buffer inactive throughout this hardware check.
                Capture.reset()
                val before = Capture.leadWarnings.value
                val detected = withTimeoutOrNull(8000) {
                    requireNotNull(kit).startEcg()
                    Capture.leadWarnings.first { it != before }
                }
                message = if (detected != null) "Disconnected leads detected. No ECG saved."
                    else "No lead warning received. Check the connection and lead detection wiring."
            } catch (e: CancellationException) {
                message = "Test cancelled."
                throw e
            } catch (e: Exception) {
                message = "Could not start the test. Check the kit connection."
            } finally {
                withContext(NonCancellable) { runCatching { withTimeout(3000) { kit?.stopEcg() } } }
                task = null
            }
        }
    }

    fun runCheck(demo: Int?) {
        if (task!=null) return
        trace = null
        message = ""
        source = ""
        task = scope.launch {
            val kit = Capture.kit
            try {
                val data = if (demo!=null) {
                    val row = withContext(Dispatchers.IO) { JSONArray(load("ecg_demo.json")).getJSONObject(demo) }
                    source = "Demo · PhysioNet/CinC 2017 · "+row.getString("record")+" · ODC-BY 1.0"
                    val x = row.getJSONArray("samples")
                    DoubleArray(x.length()) { x.getDouble(it) }
                } else {
                    source = "Your kit · 250 Hz"
                    Capture.reset(true)
                    withTimeout(35000) {
                        requireNotNull(kit).startEcg()
                        Capture.progress.first { it<0 || it==7500 }
                        requireNotNull(Capture.take())
                    }
                }
                trace = data
                message = withContext(Dispatchers.Default) {
                    EcgModel(JSONObject(load("ecg_model.json"))).classify(data).message
                }
            } catch (e: Exception) {
                if (e is CancellationException && e !is TimeoutCancellationException) {
                    message = "Recording cancelled."
                } else {
                    message = "Could not read the recording. Check the connection and pads, then try again."
                }
            } finally {
                if (demo==null) {
                    Capture.reset()
                    withContext(NonCancellable) { runCatching { withTimeout(3000) { kit?.stopEcg() } } }
                }
                task = null
            }
        }
    }
    LaunchedEffect(link) {
        if (link!=LinkState.CONNECTED && progress>=0) task?.cancel()
    }
    if (confirm) {
        AlertDialog(
            onDismissRequest = { confirm = false },
            title = { Text("Check electrical isolation") },
            text = { Text("Never wear pads while the kit is connected to USB, a charger or mains equipment. Only proceed with a battery-powered system verified safe for body contact. Otherwise use Demo 1 or Demo 2.") },
            confirmButton = {
                TextButton(onClick = {
                    confirm = false
                    if (link == LinkState.CONNECTED) runCheck(null)
                }, enabled = link == LinkState.CONNECTED) { Text("Verified isolated kit") }
            },
            dismissButton = { TextButton(onClick = { confirm = false }) { Text("Cancel") } },
        )
    }
    Column(Modifier.verticalScroll(rememberScrollState()).padding(20.dp), verticalArrangement=Arrangement.spacedBy(14.dp)) {
        SectionHeader("Experimental", "30-second ECG", "Single-lead rhythm check on this device. No recording is uploaded.")
        Text("This check can miss problems. It flagged 42–47% of normal-labelled windows in two external datasets. It never sends an emergency alert.")
        if (link!=LinkState.CONNECTED) Text("Connect your kit to record, or try a sample below.")
        if (task==null) {
            Button(onClick={ confirm = true },enabled=link==LinkState.CONNECTED,modifier=Modifier.fillMaxWidth()) { Text("Record 30 seconds") }
            OutlinedButton(onClick = { checkLoosePads() }, enabled = link == LinkState.CONNECTED,
                modifier = Modifier.fillMaxWidth()) { Text("Test disconnected pads (off body)") }
            Row(horizontalArrangement=Arrangement.spacedBy(10.dp)) {
                for (i in 0..1) OutlinedButton(onClick={ runCheck(i) }) { Text("Demo "+(i+1)) }
            }
        } else if (progress>=0) {
            LinearProgressIndicator(progress={ progress.coerceAtLeast(0)/7500f },modifier=Modifier.fillMaxWidth())
            OutlinedButton(onClick={ task?.cancel() }) { Text("Cancel recording") }
        } else if (message.isNotEmpty()) {
            OutlinedButton(onClick = { task?.cancel() }) { Text("Cancel test") }
        } else Text("Reading the signal…")
        if (source.isNotEmpty()) Text(source,style=MaterialTheme.typography.labelMedium)
        if (task != null && progress >= 0) {
            val snapshot = remember(progress) { Capture.preview() }
            Text("Incoming signal · ${progress / 250f} / 30 s")
            Waveform(snapshot)
        }
        trace?.let { data ->
            key(data) { Playback(data) }
        }
        if (message.isNotEmpty()) Text(message,style=MaterialTheme.typography.titleMedium)
        TextButton(onClick=back) { Text("Back") }
    }
}

@Composable
private fun Playback(data: DoubleArray) {
    var end by remember { mutableIntStateOf(0) }
    var playing by remember { mutableStateOf(true) }
    LaunchedEffect(playing) {
        if (!playing) return@LaunchedEffect
        val offset = end
        val start = withFrameNanos { it }
        while (end < data.size) {
            val elapsed = withFrameNanos { it } - start
            end = (offset + elapsed / 4_000_000L).coerceAtMost(data.size.toLong()).toInt()
        }
        playing = false
    }
    Text("Playback · ${end / 25 / 10f} / 30 s", style = MaterialTheme.typography.labelMedium)
    Waveform(data, end)
    Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
        TextButton(onClick = {
            if (end == data.size) end = 0
            playing = !playing
        }) { Text(if (playing) "Pause" else if (end == data.size) "Replay" else "Play") }
        Slider(
            value = end.toFloat(),
            onValueChange = { playing = false; end = it.toInt() },
            valueRange = 0f..data.size.toFloat(),
            modifier = Modifier.weight(1f),
        )
    }
}

@Composable
private fun Waveform(data: DoubleArray, end: Int = data.size) {
    val ink = MaterialTheme.colorScheme.primary
    val grid = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.12f)
    val lo = remember(data) { data.minOrNull() ?: 0.0 }
    val span = remember(data) { ((data.maxOrNull() ?: 0.0) - lo).coerceAtLeast(1.0) }
    Canvas(Modifier.fillMaxWidth().height(140.dp)) {
        for (i in 0..20) {
            val x = i * size.width / 20
            drawLine(grid, Offset(x, 0f), Offset(x, size.height), if (i % 5 == 0) 3f else 1f)
        }
        for (i in 0..8) {
            val y = i * size.height / 8
            drawLine(grid, Offset(0f, y), Offset(size.width, y))
        }
        val first = (end - 1000).coerceAtLeast(0)
        fun point(i: Int) = Offset(
            (i - first) * size.width / 1000,
            size.height * (0.92f - 0.84f * ((data[i] - lo) / span).toFloat()),
        )
        for (i in first + 1 until end) drawLine(ink, point(i - 1), point(i), 1.dp.toPx())
    }
    Text("4-second window · Relative amplitude", style = MaterialTheme.typography.labelSmall)
}
