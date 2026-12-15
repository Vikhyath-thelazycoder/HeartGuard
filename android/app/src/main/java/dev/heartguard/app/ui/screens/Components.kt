package dev.heartguard.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import dev.heartguard.app.ui.theme.Tokens
import dev.heartguard.app.ui.theme.successColor
import dev.heartguard.app.ui.theme.warningColor

/** Eyebrow label + display title + one-sentence intro (docs/08 §6 "Section header"). */
@Composable
fun SectionHeader(eyebrow: String, title: String, intro: String? = null) {
    Column(verticalArrangement = Arrangement.spacedBy(Tokens.s2)) {
        Text(eyebrow.uppercase(), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
        Text(title, style = MaterialTheme.typography.headlineMedium)
        if (intro != null) Text(intro, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Tint background, 3 dp strong left border, "Emergency" label and 112 in bold (docs/08 §6). */
@Composable
fun EmergencyBanner(modifier: Modifier = Modifier) {
    Row(
        modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.primaryContainer, RoundedCornerShape(8.dp)),
    ) {
        Box(Modifier.width(3.dp).height(64.dp).background(MaterialTheme.colorScheme.error))
        Column(Modifier.padding(Tokens.s3)) {
            Text("⚠ Emergency", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.error)
            Text(
                "This kit is not a medical device. If you feel chest pain, faint or cannot breathe, call 112 now.",
                style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}

enum class Tone { NEUTRAL, WARNING, ERROR, SUCCESS }

/** Panel with an icon word that never relies on colour alone (docs/08 §6 warning/error panels). */
@Composable
fun Notice(tone: Tone, title: String, body: String, modifier: Modifier = Modifier) {
    val color = when (tone) {
        Tone.WARNING -> warningColor
        Tone.ERROR -> MaterialTheme.colorScheme.error
        Tone.SUCCESS -> successColor
        Tone.NEUTRAL -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    val icon = when (tone) {
        Tone.WARNING -> "⚠"
        Tone.ERROR -> "✕"
        Tone.SUCCESS -> "✓"
        Tone.NEUTRAL -> "ℹ"
    }
    Column(
        modifier
            .fillMaxWidth()
            .border(2.dp, color, RoundedCornerShape(8.dp))
            .padding(Tokens.s3),
    ) {
        Text("$icon $title", fontWeight = FontWeight.SemiBold, color = color)
        Text(body, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
fun Chip(text: String, color: Color, modifier: Modifier = Modifier) {
    Box(
        modifier
            .border(1.dp, color, RoundedCornerShape(50))
            .padding(horizontal = Tokens.s3, vertical = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text, style = MaterialTheme.typography.labelMedium, color = color)
    }
}
