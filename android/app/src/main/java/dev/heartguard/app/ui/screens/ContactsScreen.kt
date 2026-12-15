package dev.heartguard.app.ui.screens

import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.material3.Switch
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.heartguard.app.data.AppPrefs
import dev.heartguard.app.data.DemoPlayer
import dev.heartguard.app.online.Contact
import dev.heartguard.app.online.LocationFix
import dev.heartguard.app.online.Online
import dev.heartguard.app.online.Phone
import dev.heartguard.app.online.friendlyError
import dev.heartguard.app.service.MonitorService
import dev.heartguard.app.ui.theme.Tokens
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.warningColor
import kotlinx.coroutines.launch

private const val MAX_CONTACTS = 5

/** Patient: sign in, then list up to 5 emergency contacts (docs/28 §7). */
@Composable
fun ContactsScreen(onBack: () -> Unit) {
    val session by Online.session.collectAsStateWithLifecycle()
    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(Tokens.s5).widthIn(max = 640.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4),
    ) {
        TextButton(onClick = onBack) { Text("← Back to live") }
        SectionHeader(
            "Emergency contacts", "Who to alert",
            "If you don’t answer the “Are you OK?” countdown, HeartGuard alerts these people on their phones.",
        )
        if (session == null) SignedOut() else SignedIn()
    }
}

@Composable
private fun SignedOut() {
    var consent by rememberSaveable { mutableStateOf(false) }
    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
        Bullet("Sign in with your mobile number, then add up to $MAX_CONTACTS contacts by their numbers.")
        Bullet("Each contact installs HeartGuard, chooses “I look after someone” and signs in with that number.")
        Bullet("An alert carries the danger sign, the time and, if you allow it, your location. Never your heart readings.")
    }
    Consent(
        consent, { consent = it },
        "I agree that my alerts are stored online and shared with the contacts I add.",
    )
    SignInPanel("patient", ready = consent) {}
}

@Composable
private fun SignedIn() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val session by Online.session.collectAsStateWithLifecycle()
    val contacts by Online.contacts.collectAsStateWithLifecycle()
    var error by remember { mutableStateOf<String?>(null) }
    var loaded by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        try { Online.refreshContacts() } catch (e: Exception) { error = friendlyError(e) }
        loaded = true
    }

    Text("CONTACTS", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    if (loaded && contacts.isEmpty()) Text("No contacts yet.", style = MaterialTheme.typography.bodyMedium)
    for (c in contacts) {
        ContactRow(c) {
            scope.launch {
                try { Online.removeContact(c.id) } catch (e: Exception) { error = friendlyError(e) }
            }
        }
    }
    if (contacts.isNotEmpty() && contacts.none { it.accepted }) {
        Notice(
            Tone.WARNING, "Nobody is linked yet",
            "Until a contact installs HeartGuard, chooses “I look after someone”, signs in with the number you entered and accepts, no one gets your alerts.",
        )
    }
    error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
    if (contacts.size < MAX_CONTACTS) AddContact { e -> error = e }

    LocationSetting()
    if (remember { DemoPlayer.available(context) }) DemoAlertSetting()

    val s = session ?: return
    Text(
        "Signed in as ${Online.displayName.ifBlank { "you" }} · ${Phone.display(s.phone)}",
        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
    OutlinedButton(onClick = { scope.launch { Online.signOut() } }, modifier = Modifier.fillMaxWidth()) {
        Text("Sign out (contacts stop getting your alerts)")
    }
}

@Composable
private fun ContactRow(c: Contact, onRemove: () -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(Tokens.s3), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(c.name, style = MaterialTheme.typography.titleMedium)
                Text(Phone.display(c.phone), style = MaterialTheme.typography.bodySmall)
                Chip(if (c.accepted) "✓ Linked" else "Waiting for them to accept", if (c.accepted) successColor else warningColor)
            }
            TextButton(onClick = onRemove) { Text("Remove") }
        }
    }
}

@Composable
private fun AddContact(onError: (String?) -> Unit) {
    val scope = rememberCoroutineScope()
    var name by rememberSaveable { mutableStateOf("") }
    var phone by rememberSaveable { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Tokens.s4), verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            Text("ADD A CONTACT", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            OutlinedTextField(
                name, { name = it.take(60) }, label = { Text("Name and relation, e.g. Asha (daughter)") }, singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                phone, { phone = it.take(20) }, label = { Text("Their mobile number") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone), modifier = Modifier.fillMaxWidth(),
            )
            Button(
                onClick = {
                    val p = Phone.normalize(phone)
                    if (p == null) {
                        onError("That does not look like a mobile number.")
                    } else {
                        busy = true
                        onError(null)
                        scope.launch {
                            try {
                                Online.addContact(name, p)
                                name = ""; phone = ""
                            } catch (e: Exception) {
                                onError(friendlyError(e))
                            } finally {
                                busy = false
                            }
                        }
                    }
                },
                enabled = !busy && name.isNotBlank() && phone.isNotBlank(),
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Add contact") }
        }
    }
}

/** Location goes with an alert only when the patient turns this on and Android allows it. */
@Composable
private fun LocationSetting() {
    val context = LocalContext.current
    var on by remember { mutableStateOf(Online.shareLocation && LocationFix.permitted(context)) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        on = LocationFix.permitted(context)
        Online.shareLocation = on
        // Let the running service add the location type, so a fix works with the screen off.
        if (on && AppPrefs(context).deviceAddress != null) MonitorService.start(context)
    }
    SettingRow(
        "Send my location with an alert",
        if (on) "On. Your contacts get a map link." else "Off. Your contacts get no location.",
        on,
    ) { want ->
        if (!want) {
            on = false
            Online.shareLocation = false
        } else if (LocationFix.permitted(context)) {
            on = true
            Online.shareLocation = true
            if (AppPrefs(context).deviceAddress != null) MonitorService.start(context)
        } else {
            ask.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
        }
    }
}

@Composable
private fun DemoAlertSetting() {
    var on by remember { mutableStateOf(Online.demoAlerts) }
    SettingRow(
        "Demo alarms alert my contacts (test build)",
        if (on) "On. A demo that runs out the countdown sends a real push, marked TEST." else "Off. Demo alarms stay on this phone.",
        on,
    ) { on = it; Online.demoAlerts = it }
}

@Composable
private fun SettingRow(title: String, detail: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Tokens.s3)) {
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.bodyLarge)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Switch(checked = checked, onCheckedChange = onChange)
    }
}
