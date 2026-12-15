package dev.heartguard.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import dev.heartguard.app.online.Online
import dev.heartguard.app.online.Phone
import dev.heartguard.app.online.friendlyError
import dev.heartguard.app.ui.theme.Tokens
import kotlinx.coroutines.launch

/**
 * Phone sign-in with a one-time code (Supabase Auth). [role] is "patient" or "caregiver";
 * [ready] is false until the screen's consent boxes are ticked.
 */
@Composable
fun SignInPanel(role: String, ready: Boolean, onSignedIn: () -> Unit) {
    if (!Online.configured) {
        Notice(Tone.ERROR, "Online alerts are not set up", "This build has no Supabase keys, so it cannot sign in. See docs/30 to add them.")
        return
    }
    val scope = rememberCoroutineScope()
    var name by rememberSaveable { mutableStateOf(Online.displayName) }
    var phoneText by rememberSaveable { mutableStateOf("") }
    var sentTo by rememberSaveable { mutableStateOf<String?>(null) }
    var code by rememberSaveable { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    fun run(block: suspend () -> Unit) {
        busy = true
        error = null
        scope.launch {
            try { block() } catch (e: Exception) { error = friendlyError(e) } finally { busy = false }
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s3)) {
        val number = sentTo
        if (number == null) {
            OutlinedTextField(
                name, { name = it.take(60) }, label = { Text("Your name") }, singleLine = true,
                supportingText = { Text(if (role == "patient") "Your contacts see this name in an alert." else "The person you look after sees this name.") },
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                phoneText, { phoneText = it.take(20) }, label = { Text("Your mobile number") }, singleLine = true,
                supportingText = { Text("10 digits, or + and the country code.") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                modifier = Modifier.fillMaxWidth(),
            )
            Button(
                onClick = {
                    val p = Phone.normalize(phoneText)
                    if (p == null) error = "That does not look like a mobile number." else run { Online.sendCode(p); sentTo = p }
                },
                enabled = ready && !busy && name.isNotBlank() && phoneText.isNotBlank(),
                modifier = Modifier.fillMaxWidth(),
            ) { Text(if (busy) "Sending…" else "Send code by SMS") }
        } else {
            Text("We sent a code to ${Phone.display(number)}.", style = MaterialTheme.typography.bodyMedium)
            OutlinedTextField(
                code, { code = it.filter(Char::isDigit).take(10) }, label = { Text("Code") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                modifier = Modifier.fillMaxWidth(),
            )
            Button(
                onClick = { run { Online.signIn(number, code, name, role); onSignedIn() } },
                enabled = !busy && code.length >= 4,
                modifier = Modifier.fillMaxWidth(),
            ) { Text(if (busy) "Checking…" else "Sign in") }
            TextButton(onClick = { sentTo = null; code = ""; error = null }) { Text("Use another number") }
        }
        error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
    }
}
