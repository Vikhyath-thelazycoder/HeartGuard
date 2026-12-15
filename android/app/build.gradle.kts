plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "dev.heartguard.app"
    compileSdk {
        version = release(37) { minorApiLevel = 2 } // Compose 1.13 needs 37.1 or later
    }

    defaultConfig {
        applicationId = "dev.heartguard.app"
        minSdk = 26 // Android 8.0 (docs/28 §5)
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0-p18"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    // Debug builds carry the simulator scenarios for the demo mode (T-18.8); release builds do not.
    sourceSets.getByName("debug").assets.srcDir(rootProject.projectDir.parentFile.resolve("tests/fixtures/iot"))

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
    }

    testOptions {
        unitTests.all {
            // Contract and config tests read the shared fixtures in the repository root.
            it.systemProperty("repoRoot", rootProject.projectDir.parentFile.absolutePath)
        }
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.service)
    implementation(libs.androidx.navigation.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.kotlinx.coroutines.android)
    debugImplementation(libs.compose.ui.tooling)

    testImplementation(libs.junit)
    testImplementation(libs.org.json)
}
