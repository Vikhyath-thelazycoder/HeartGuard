package dev.heartguard.app.ui.screens

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import dev.heartguard.app.ble.FoundKit
import dev.heartguard.app.ble.hasBlePermission
import dev.heartguard.app.ble.hasScanPermission
import dev.heartguard.app.ble.scanForKits
import dev.heartguard.app.ui.theme.Tokens
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.catch

private fun neededPermissions(): Array<String> = buildList {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        add(Manifest.permission.BLUETOOTH_SCAN)
        add(Manifest.permission.BLUETOOTH_CONNECT)
    } else {
        add(Manifest.permission.ACCESS_FINE_LOCATION) // Android 11 and older need location to scan
    }
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) add(Manifest.permission.POST_NOTIFICATIONS)
}.toTypedArray()

private fun Context.ignoresBatteryOptimisation(): Boolean =
    getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName)

/** Finds kits advertising the HeartGuard service and pairs the one the user taps. */
@SuppressLint("BatteryLife") // the exemption is needed for always-on monitoring (docs/28 §5)
@Composable
fun PairScreen(onDemo: () -> Unit, onPaired: (FoundKit) -> Unit) {
    val context = LocalContext.current
    var granted by remember { mutableStateOf(context.hasScanPermission() && context.hasBlePermission()) }
    var kits by remember { mutableStateOf<List<FoundKit>>(emptyList()) }
    var chosen by remember { mutableStateOf<FoundKit?>(null) }

    val permissions = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        granted = context.hasScanPermission() && context.hasBlePermission()
    }
    val battery = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        chosen?.let(onPaired)
    }

    var attempt by remember { mutableStateOf(0) }
    var scanError by remember { mutableStateOf(false) }
    var showHelp by remember { mutableStateOf(false) }
    LaunchedEffect(granted, attempt) {
        kits = emptyList()
        scanError = false
        if (granted) {
            scanForKits(context).catch {
                if (it is SecurityException) granted = false
                else if (it is IllegalStateException) scanError = true
                else throw it
            }.collect { kits = it }
        }
    }
    LaunchedEffect(granted, attempt) {
        showHelp = false
        delay(15_000)
        showHelp = true
    }

    fun pair(kit: FoundKit) {
        chosen = kit
        if (context.ignoresBatteryOptimisation()) {
            onPaired(kit)
        } else {
            battery.launch(
                Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:${context.packageName}")),
            )
        }
    }

    Column(
        Modifier
            .verticalScroll(rememberScrollState())
            .padding(Tokens.s5)
            .widthIn(max = 640.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4),
    ) {
        SectionHeader("Step 3 of 3", "Pair your kit", "Switch the kit on and keep it next to the phone.")
        androidx.compose.material3.OutlinedButton(onClick = onDemo) { Text("Try ECG without a kit") }
        if (!granted) {
            Notice(
                Tone.NEUTRAL,
                "Bluetooth and notifications",
                "The app needs Bluetooth to find the kit, and a notification so it can keep monitoring when the screen is off.",
            )
            Button(onClick = { permissions.launch(neededPermissions()) }, modifier = Modifier.fillMaxWidth()) {
                Text("Allow")
            }
        } else {
            if (scanError) {
                Text("Bluetooth scan stopped. Check Bluetooth and Nearby devices permission, then retry.")
            } else {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Tokens.s3)) {
                    CircularProgressIndicator(Modifier.padding(4.dp), strokeWidth = 2.dp)
                    Text(if (kits.isEmpty()) "Looking for kits…" else "Tap your kit", style = MaterialTheme.typography.bodyMedium)
                }
            }
            if (scanError || (showHelp && kits.isEmpty())) {
                Text("Keep the kit nearby. Check its power and disconnect it from any other phone. Restart the kit if needed.")
                Button(onClick = { attempt++ }, modifier = Modifier.fillMaxWidth()) { Text("Scan again") }
            }
            for (kit in kits) {
                Card(Modifier.fillMaxWidth().clickable { pair(kit) }) {
                    Column(Modifier.padding(Tokens.s4)) {
                        Text(kit.name, style = MaterialTheme.typography.titleLarge)
                        Text(
                            "${kit.address} · signal ${signalWord(kit.rssi)}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
            Text(
                "After you tap, Android asks to let HeartGuard run in the background. Allow it, or monitoring stops when the screen is off.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

private fun signalWord(rssi: Int) = when {
    rssi >= -60 -> "strong"
    rssi >= -80 -> "good"
    else -> "weak"
}
