package dev.heartguard.app.ui.screens

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.heartguard.app.engine.Sign
import dev.heartguard.app.online.CaregiverNotifier
import dev.heartguard.app.online.Online
import dev.heartguard.app.online.PatientLink
import dev.heartguard.app.online.Phone
import dev.heartguard.app.online.RemoteAlert
import dev.heartguard.app.online.friendlyError
import dev.heartguard.app.ui.theme.Tokens
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.warningColor
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.text.DateFormat
import java.util.Date

/** Caregiver notice and sign-in (docs/28 §7, steps 2–3). */
@Composable
fun CaregiverStartScreen(onSignedIn: () -> Unit, onBack: () -> Unit) {
    var late by rememberSaveable { mutableStateOf(false) }
    var stored by rememberSaveable { mutableStateOf(false) }
    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(Tokens.s5).widthIn(max = 640.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4),
    ) {
        TextButton(onClick = onBack) { Text("← I wear the kit instead") }
        SectionHeader(
            "Caregiver", "Get alerts for someone you look after",
            "If their kit finds a danger sign and they don’t answer, your phone rings with an alert and their location.",
        )
        Column(verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Bullet("They add your mobile number in their HeartGuard app first.")
            Bullet("Sign in here with that same number, then accept their request.")
            Bullet("Nothing is shared until you both agree. You can stop at any time.")
        }
        Notice(
            Tone.WARNING, "Not a medical device",
            "An alert means a vital sign was out of range and they did not answer. It can arrive late or not at all, for example without internet. It never replaces calling 112.",
        )
        Consent(late, { late = it }, "I understand alerts can be late or missed.")
        Consent(stored, { stored = it }, "I agree that my name and number are stored online so they can link me.")
        SignInPanel("caregiver", ready = late && stored, onSignedIn = onSignedIn)
    }
}

/** Caregiver home: open alerts first, then requests and linked people (docs/28 §7, steps 3–5). */
@Composable
fun CaregiverScreen(onSignedOut: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val session by Online.session.collectAsStateWithLifecycle()
    val links by Online.links.collectAsStateWithLifecycle()
    val alerts by Online.caregiverAlerts.collectAsStateWithLifecycle()
    var error by remember { mutableStateOf<String?>(null) }

    suspend fun reload() {
        error = try { Online.refreshCaregiver(); null } catch (e: Exception) { friendlyError(e) }
    }
    fun act(block: suspend () -> Unit) = scope.launch {
        try { block(); reload() } catch (e: Exception) { error = friendlyError(e) }
    }

    val notifications = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {}
    LaunchedEffect(Unit) {
        CaregiverNotifier.ensureChannel(context)
        Online.registerPush()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) notifications.launch(Manifest.permission.POST_NOTIFICATIONS)
    }
    LaunchedEffect(Unit) { while (true) { reload(); delay(30_000) } }
    LaunchedEffect(Unit) { Online.refreshRequests.collect { reload() } }
    LaunchedEffect(session) { if (session == null) onSignedOut() }

    val names = links.associate { it.patientId to it.patientName }
    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(Tokens.s4).widthIn(max = 720.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4),
    ) {
        SectionHeader("Caregiver", "People you look after")
        if (!Online.pushConfigured) {
            Notice(Tone.WARNING, "Push alerts are off in this build", "This build has no Firebase keys, so alerts show only while this screen is open (docs/30).")
        }
        error?.let { Notice(Tone.ERROR, "Could not refresh", it) }

        val open = alerts.filter { !it.resolved }
        if (open.isEmpty()) Text("No open alerts.", style = MaterialTheme.typography.bodyMedium)
        for (a in open) AlertCard(a, names[a.patientId] ?: "Someone", { act { Online.respond(a.id) } }, { act { Online.resolve(a.id) } })

        val requests = links.filter { !it.accepted }
        if (requests.isNotEmpty()) {
            Text("REQUESTS", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            for (r in requests) RequestCard(r, { act { Online.setLink(r.contactId, true) } }, { act { Online.setLink(r.contactId, false) } })
        }

        Text("LINKED", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        val linked = links.filter { it.accepted }
        if (linked.isEmpty()) {
            Text(
                "Nobody yet. Ask them to add ${session?.phone?.let(Phone::display) ?: "your number"} in their HeartGuard app.",
                style = MaterialTheme.typography.bodyMedium,
            )
        }
        for (l in linked) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                Text("✓ ${l.patientName}", style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
                TextButton(onClick = { act { Online.setLink(l.contactId, false) } }) { Text("Stop alerts") }
            }
        }

        val past = alerts.filter { it.resolved }
        if (past.isNotEmpty()) {
            Text("EARLIER ALERTS", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            val clock = DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT)
            for (a in past.take(10)) {
                Text(
                    "${clock.format(Date(a.sentAtMs))} · ${names[a.patientId] ?: "Someone"}: ${signLabel(a.signKey)}" +
                        (if (a.test) " (test)" else "") + (a.responderName?.let { " · $it responded" } ?: ""),
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }

        EmergencyBanner()
        Text(
            "Signed in as ${Online.displayName.ifBlank { "you" }} · ${session?.phone?.let(Phone::display).orEmpty()}",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        OutlinedButton(onClick = { scope.launch { Online.signOut() } }, modifier = Modifier.fillMaxWidth()) { Text("Sign out") }
        OutlinedButton(
            onClick = { scope.launch { try { Online.deleteMyData() } catch (e: Exception) { error = friendlyError(e) } } },
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Delete my online data") }
    }
}

@Composable
private fun AlertCard(a: RemoteAlert, patientName: String, onRespond: () -> Unit, onResolve: () -> Unit) {
    val context = LocalContext.current
    val red = MaterialTheme.colorScheme.error
    val time = DateFormat.getTimeInstance(DateFormat.SHORT).format(Date(a.sentAtMs))
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
                Chip("⚠ Open alert", red)
                if (a.test) Chip("TEST", warningColor)
            }
            Text("$patientName: ${signLabel(a.signKey)}", style = MaterialTheme.typography.titleLarge, color = red)
            Text(
                "$time · " + if (a.moreSevere) "a more serious sign after an earlier alert" else "no answer to the “Are you OK?” check",
                style = MaterialTheme.typography.bodyMedium,
            )
            val map = a.mapsUrl
            if (map != null) {
                OutlinedButton(onClick = { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(map))) }, modifier = Modifier.fillMaxWidth()) {
                    Text("Open their location" + (a.accuracyM?.let { " (±${it.toInt()} m)" } ?: ""))
                }
            } else {
                Text("No location shared.", style = MaterialTheme.typography.bodySmall)
            }
            if (a.responderName != null) {
                Text("✓ ${a.responderName} is on it", color = successColor, style = MaterialTheme.typography.titleMedium)
            } else {
                Button(onClick = onRespond, modifier = Modifier.fillMaxWidth().height(56.dp)) { Text("I’m on it") }
            }
            Button(
                onClick = { context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:112"))) },
                colors = ButtonDefaults.buttonColors(containerColor = red),
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Call 112") }
            TextButton(onClick = onResolve) { Text("They are safe: mark resolved") }
        }
    }
}

@Composable
private fun RequestCard(r: PatientLink, onAccept: () -> Unit, onDecline: () -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text("${r.patientName} added you as an emergency contact.", style = MaterialTheme.typography.bodyLarge)
            Text(
                "If you accept, you get their alerts: the danger sign, the time and their location if they share it. Never their heart readings.",
                style = MaterialTheme.typography.bodySmall,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
                Button(onClick = onAccept, modifier = Modifier.weight(1f)) { Text("Accept") }
                OutlinedButton(onClick = onDecline, modifier = Modifier.weight(1f)) { Text("Decline") }
            }
        }
    }
}

/** The patient's words for a sign key from the alerts table. */
fun signLabel(key: String): String = Sign.entries.firstOrNull { it.key == key }?.label ?: when (key) {
    "bp_crisis" -> "Very high blood pressure"
    "bp_low" -> "Low blood pressure"
    else -> "Danger sign"
}
