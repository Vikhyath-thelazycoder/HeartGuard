// AGP 9 compiles Kotlin itself; the Kotlin plugin is declared here only to pin its version
// to the one the Compose compiler plugin needs.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
