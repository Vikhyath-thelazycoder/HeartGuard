package dev.heartguard.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Website tokens from docs/08 §2, mapped onto Material 3 (D-58). */
object Tokens {
    val Bg = Color(0xFFFFF7F8)
    val Surface = Color(0xFFFFFFFF)
    val Tint = Color(0xFFFDE8EC)
    val Text = Color(0xFF2A0E14)
    val Text2 = Color(0xFF6B3F48)
    val Primary = Color(0xFFB4152E)
    val PrimaryStrong = Color(0xFF8E0F24)
    val Accent = Color(0xFFE0394F)
    val Border = Color(0xFFF3D6DB)
    val BorderStrong = Color(0xFFB07C86)
    val Focus = Color(0xFF1D4E89)
    val Warning = Color(0xFF8A5300)
    val Info = Color(0xFF5A3A41)
    val Success = Color(0xFF1E6B47)

    val DarkBg = Color(0xFF14070A)
    val DarkSurface = Color(0xFF1F0D12)
    val DarkText = Color(0xFFFBEFF1)
    val DarkText2 = Color(0xFFD4AEB5)
    val DarkPrimary = Color(0xFFFF6B7F)
    val DarkWarning = Color(0xFFE8B04B)
    val DarkBorderStrong = Color(0xFF8C5A63)
    val DarkFocus = Color(0xFF7FB2E5)

    // 4 px spacing scale (docs/08 §4)
    val s2 = 8.dp
    val s3 = 12.dp
    val s4 = 16.dp
    val s5 = 24.dp
    val s6 = 32.dp
}

private val Light = lightColorScheme(
    primary = Tokens.Primary, onPrimary = Color.White,
    primaryContainer = Tokens.Tint, onPrimaryContainer = Tokens.PrimaryStrong,
    secondary = Tokens.Focus, onSecondary = Color.White,
    background = Tokens.Bg, onBackground = Tokens.Text,
    surface = Tokens.Surface, onSurface = Tokens.Text,
    surfaceVariant = Tokens.Tint, onSurfaceVariant = Tokens.Text2,
    outline = Tokens.BorderStrong, outlineVariant = Tokens.Border,
    error = Tokens.PrimaryStrong, onError = Color.White,
)

private val Dark = darkColorScheme(
    primary = Tokens.DarkPrimary, onPrimary = Tokens.DarkBg,
    primaryContainer = Color(0xFF3A1820), onPrimaryContainer = Tokens.DarkText,
    secondary = Tokens.DarkFocus, onSecondary = Tokens.DarkBg,
    background = Tokens.DarkBg, onBackground = Tokens.DarkText,
    surface = Tokens.DarkSurface, onSurface = Tokens.DarkText,
    surfaceVariant = Color(0xFF2B141A), onSurfaceVariant = Tokens.DarkText2,
    outline = Tokens.DarkBorderStrong, outlineVariant = Color(0xFF3A1F26),
    error = Tokens.DarkPrimary, onError = Tokens.DarkBg,
)

// Display face is Fraunces on the website; the app uses the system serif until the font file is bundled.
private val Display = FontFamily.Serif

private val Type = Typography(
    displayLarge = TextStyle(fontFamily = Display, fontWeight = FontWeight.SemiBold, fontSize = 56.sp, lineHeight = 64.sp),
    headlineMedium = TextStyle(fontFamily = Display, fontWeight = FontWeight.SemiBold, fontSize = 30.sp, lineHeight = 36.sp),
    titleLarge = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 22.sp, lineHeight = 30.sp),
    bodyLarge = TextStyle(fontSize = 17.sp, lineHeight = 28.sp),
    bodyMedium = TextStyle(fontSize = 15.sp, lineHeight = 24.sp),
    bodySmall = TextStyle(fontSize = 14.sp, lineHeight = 22.sp),
    labelMedium = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 13.sp, lineHeight = 18.sp, letterSpacing = 0.8.sp),
)

/** Warning and success colours that keep their contrast in both themes (docs/08 §2.1, §2.2). */
val warningColor: Color @Composable get() = if (isSystemInDarkTheme()) Tokens.DarkWarning else Tokens.Warning
val successColor: Color @Composable get() = if (isSystemInDarkTheme()) Color(0xFF6FCF97) else Tokens.Success

@Composable
fun HeartGuardTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = if (isSystemInDarkTheme()) Dark else Light, typography = Type, content = content)
}
