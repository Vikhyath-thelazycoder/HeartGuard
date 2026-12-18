package dev.heartguard.app

import android.app.Application
import com.google.firebase.FirebaseApp
import com.google.firebase.FirebaseOptions
import dev.heartguard.app.data.DailySummaries
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.data.ValidationLog
import dev.heartguard.app.engine.Emergency
import dev.heartguard.app.online.AlertOutbox
import dev.heartguard.app.online.Online

class HeartGuardApp : Application() {
    override fun onCreate() {
        super.onCreate()
        startFirebase()
        Online.init(this)
        AlertOutbox.init(this)
        DailySummaries.init(this)
        ValidationLog.init(this)
        Emergency.onAlarm = { sign, frame, now -> ValidationLog.alarm(sign, frame, now, demo = MonitorRepository.demo.value != null) }
        // Every alert the countdown sends goes to the outbox; demo alerts are marked TEST.
        Emergency.onAlert = { AlertOutbox.enqueue(it, demo = MonitorRepository.wasDemoAt(it.startedMs)) }
    }

    /**
     * Firebase from the keys in local.properties (docs/30) instead of google-services.json, so a
     * build without them still runs: it just cannot receive caregiver pushes.
     */
    private fun startFirebase() {
        if (FirebaseApp.getApps(this).isNotEmpty()) return
        if (listOf(BuildConfig.FIREBASE_PROJECT_ID, BuildConfig.FIREBASE_APP_ID, BuildConfig.FIREBASE_API_KEY, BuildConfig.FIREBASE_SENDER_ID)
                .any { it.isBlank() }
        ) return
        FirebaseApp.initializeApp(
            this,
            FirebaseOptions.Builder()
                .setProjectId(BuildConfig.FIREBASE_PROJECT_ID)
                .setApplicationId(BuildConfig.FIREBASE_APP_ID)
                .setApiKey(BuildConfig.FIREBASE_API_KEY)
                .setGcmSenderId(BuildConfig.FIREBASE_SENDER_ID)
                .build(),
        )
    }
}
