import java.util.Properties

// Online keys (T-18.7) come from android/local.properties, which git ignores (docs/30).
// Only client-side values go here: the Supabase anon key and the Firebase app ids. The service
// key and the FCM server key live on Render only.
val online = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.isFile) f.inputStream().use { load(it) }
}
fun onlineValue(key: String): String = "\"" + (online.getProperty(key) ?: "").trim() + "\""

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

        buildConfigField("String", "SUPABASE_URL", onlineValue("heartguard.supabaseUrl"))
        buildConfigField("String", "SUPABASE_ANON_KEY", onlineValue("heartguard.supabaseAnonKey"))
        buildConfigField("String", "FIREBASE_PROJECT_ID", onlineValue("heartguard.firebaseProjectId"))
        buildConfigField("String", "FIREBASE_APP_ID", onlineValue("heartguard.firebaseAppId"))
        buildConfigField("String", "FIREBASE_API_KEY", onlineValue("heartguard.firebaseApiKey"))
        buildConfigField("String", "FIREBASE_SENDER_ID", onlineValue("heartguard.firebaseSenderId"))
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
        buildConfig = true
    }

    testOptions {
        unitTests.all {
            // Contract and config tests read the shared fixtures in the repository root.
            it.systemProperty("repoRoot", rootProject.projectDir.parentFile.absolutePath)
            // Opt-in: -PlocalSupabase=http://127.0.0.1:57421 -PlocalAnonKey=... runs LocalSupabaseTest (docs/30).
            it.systemProperty("localSupabase", project.findProperty("localSupabase")?.toString() ?: "")
            it.systemProperty("localAnonKey", project.findProperty("localAnonKey")?.toString() ?: "")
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
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    implementation(libs.play.services.location)
    debugImplementation(libs.compose.ui.tooling)

    testImplementation(libs.junit)
    testImplementation(libs.org.json)
}
