package dev.heartguard.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import dev.heartguard.app.ui.theme.Tokens

/** Onboarding and consent (docs/28 §5, §10). Nothing is read from the kit before this is accepted. */
@Composable
fun OnboardingScreen(onAccept: () -> Unit) {
    var notMedical by rememberSaveable { mutableStateOf(false) }
    var storeOnPhone by rememberSaveable { mutableStateOf(false) }

    Column(
        Modifier
            .verticalScroll(rememberScrollState())
            .padding(Tokens.s5)
            .widthIn(max = 640.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s5),
    ) {
        SectionHeader(
            "HeartGuard kit",
            "Live heart monitoring",
            "The kit on your finger and wrist sends your heart rate, oxygen level and movement to this phone every second.",
        )
        Column(verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Bullet("If a reading stays in a danger range, the phone asks “Are you OK?”. If you don’t answer, it alerts your contacts.")
            Bullet("A sensor that slips off is never treated as an emergency. You just get a reminder.")
            Bullet("Readings stay on this phone. You can delete them at any time.")
        }
        Notice(
            Tone.WARNING,
            "Not a medical device",
            "It shows when a vital sign is out of range. It cannot predict or diagnose a heart attack. Oxygen readings are not calibrated against a clinical oximeter yet.",
        )
        EmergencyBanner()
        Consent(notMedical, { notMedical = it }, "I understand this kit is not a medical device.")
        Consent(storeOnPhone, { storeOnPhone = it }, "I agree that my readings are stored on this phone.")
        Button(onClick = onAccept, enabled = notMedical && storeOnPhone, modifier = Modifier.fillMaxWidth()) {
            Text("Continue")
        }
        if (!(notMedical && storeOnPhone)) {
            Text(
                "Tick both boxes to continue.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
internal fun Bullet(text: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
        Text("•", color = MaterialTheme.colorScheme.primary)
        Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
internal fun Consent(checked: Boolean, onChange: (Boolean) -> Unit, label: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Checkbox(checked = checked, onCheckedChange = onChange)
        Text(label, style = MaterialTheme.typography.bodyMedium)
    }
}

/** First screen of a new install: the kit wearer or a caregiver (docs/28 §7, step 2). */
@Composable
fun RoleScreen(onPatient: () -> Unit, onCaregiver: () -> Unit) {
    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(Tokens.s5).widthIn(max = 640.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s5),
    ) {
        SectionHeader("HeartGuard", "Who is this phone for?")
        Button(onClick = onPatient, modifier = Modifier.fillMaxWidth()) { Text("I wear the HeartGuard kit") }
        OutlinedButton(onClick = onCaregiver, modifier = Modifier.fillMaxWidth()) { Text("I look after someone who wears it") }
        Text(
            "Caregivers get an alert on this phone when the person they look after does not answer a danger check.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
