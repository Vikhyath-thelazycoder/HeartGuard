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
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import dev.heartguard.app.data.Profile
import dev.heartguard.app.ui.theme.Tokens

/** Profile used later by IoT risk mode (T-18.9). Height/weight ranges = valid_range in configs/feature_schema.yaml. */
@Composable
fun ProfileScreen(initial: Profile?, onSave: (Profile) -> Unit) {
    var age by rememberSaveable { mutableStateOf(initial?.age?.toString() ?: "") }
    var sex by rememberSaveable { mutableStateOf(initial?.sex ?: "") }
    var smoker by rememberSaveable { mutableStateOf(initial?.smoker ?: false) }
    var diabetes by rememberSaveable { mutableStateOf(initial?.diabetes ?: false) }
    var height by rememberSaveable { mutableStateOf(initial?.heightCm?.toString() ?: "") }
    var weight by rememberSaveable { mutableStateOf(initial?.weightKg?.toString() ?: "") }

    val ageOk = age.toIntOrNull() in 18..100
    val heightOk = height.toIntOrNull() in 100..220
    val weightOk = weight.toIntOrNull() in 20..200
    val ready = ageOk && heightOk && weightOk && sex.isNotEmpty()

    Column(
        Modifier
            .verticalScroll(rememberScrollState())
            .padding(Tokens.s5)
            .widthIn(max = 640.dp),
        verticalArrangement = Arrangement.spacedBy(Tokens.s4),
    ) {
        SectionHeader("Step 2 of 3", "About you", "Used for the long-term risk view. Stays on this phone.")
        NumberField("Age (years)", age, { age = it }, ageOk, "18 to 100")
        Text("SEX", style = MaterialTheme.typography.labelMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(Tokens.s2)) {
            for (option in listOf("Female", "Male")) {
                FilterChip(selected = sex == option, onClick = { sex = option }, label = { Text(option) })
            }
        }
        NumberField("Height (cm)", height, { height = it }, heightOk, "100 to 220")
        NumberField("Weight (kg)", weight, { weight = it }, weightOk, "20 to 200")
        Toggle("I smoke or chew tobacco", smoker) { smoker = it }
        Toggle("I have diabetes", diabetes) { diabetes = it }
        Button(
            onClick = { onSave(Profile(age.toInt(), sex, smoker, diabetes, height.toInt(), weight.toInt())) },
            enabled = ready,
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Save and continue") }
    }
}

@Composable
private fun NumberField(label: String, value: String, onChange: (String) -> Unit, ok: Boolean, range: String) {
    val showError = value.isNotEmpty() && !ok
    OutlinedTextField(
        value = value,
        onValueChange = { v -> onChange(v.filter { it.isDigit() }.take(3)) },
        label = { Text(label) },
        isError = showError,
        supportingText = { Text(if (showError) "✕ $label: enter $range" else range) },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
    )
}

@Composable
private fun Toggle(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Switch(checked = checked, onCheckedChange = onChange)
    }
}
