package dev.heartguard.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.heartguard.app.engine.EmergencyState
import dev.heartguard.app.online.OutboxAlert
import dev.heartguard.app.online.OutboxStatus
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.Tokens
import kotlinx.coroutines.delay

/**
 * Full-screen countdown and "alert sent" screen (docs/28 §6.3). Large targets: the person may be
 * unwell. The 112 button opens the dialer with the number filled in; it never calls by itself.
 */
@Composable
fun EmergencyScreen(state: EmergencyState, alert: OutboxAlert?, onImOk: () -> Unit, onResolved: () -> Unit) {
    val context = LocalContext.current
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(state) {
        while (true) { now = System.currentTimeMillis(); delay(250) }
    }
    val red = MaterialTheme.colorScheme.error
    Column(
        Modifier.fillMaxSize().background(MaterialTheme.colorScheme.surface).padding(Tokens.s6),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        when (state) {
            is EmergencyState.Countdown -> {
                val left = ((state.endsMs - now + 999) / 1000).coerceAtLeast(0)
                Text(state.sign.label, style = MaterialTheme.typography.headlineMedium, color = red, textAlign = TextAlign.Center)
                Text("Are you OK?", style = MaterialTheme.typography.headlineSmall, textAlign = TextAlign.Center)
                Text("$left", fontSize = 96.sp, fontWeight = FontWeight.Bold, color = red)
                Text(
                    "If you don't answer, an alert is sent when this reaches 0.",
                    style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center,
                )
                Button(onClick = onImOk, modifier = Modifier.fillMaxWidth().height(72.dp)) {
                    Text("I'm OK", fontSize = 24.sp)
                }
            }
            is EmergencyState.AlertSent -> {
                Text("Alert: ${state.sign.label}", style = MaterialTheme.typography.headlineMedium, color = red, textAlign = TextAlign.Center)
                Text(
                    (if (alert?.test == true) "TEST alert. " else "") + "Nobody answered the countdown. " + contactsLine(alert),
                    style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center,
                )
                alert?.responder?.let {
                    Text("✓ $it is on it", style = MaterialTheme.typography.headlineSmall, color = successColor, textAlign = TextAlign.Center)
                }
                Text("If this is an emergency, call 112.", style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center)
                Button(
                    onClick = { context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:112"))) },
                    colors = ButtonDefaults.buttonColors(containerColor = red),
                    modifier = Modifier.fillMaxWidth().height(72.dp),
                ) { Text("Call 112", fontSize = 24.sp) }
                OutlinedButton(onClick = onResolved, modifier = Modifier.fillMaxWidth()) { Text("I'm safe now: mark resolved") }
            }
            EmergencyState.Monitoring -> Unit
        }
    }
}

/** What happened to the alert, in the patient's words (T-18.7). */
private fun contactsLine(a: OutboxAlert?): String {
    if (a == null) return "No contact was told."
    val location = when {
        a.status != OutboxStatus.SENT -> ""
        a.lat != null -> " Your location was attached."
        else -> " No location was attached."
    }
    return when (a.status) {
        OutboxStatus.LOCAL_ONLY, OutboxStatus.FAILED -> a.note ?: "No contact was told."
        OutboxStatus.LOCATING -> "Sending an alert to your emergency contacts…"
        OutboxStatus.QUEUED -> if (a.tries > 0) "No internet yet. Still trying to alert your contacts…" else "Sending an alert to your emergency contacts…"
        OutboxStatus.SENT -> when (a.relayStatus) {
            "sent" -> "Your emergency contacts were alerted."
            "suppressed" -> "Your contacts were already alerted a moment ago."
            "no_contacts" -> "The alert was stored, but no contact has accepted yet, so nobody was notified."
            "failed" -> "The alert was stored, but it could not reach your contacts' phones."
            else -> "The alert was stored. Notifying your contacts…"
        } + location
    }
}
