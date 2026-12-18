package dev.heartguard.app

import android.app.Application
import dev.heartguard.app.data.DailySummaries
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.data.ValidationLog
import dev.heartguard.app.engine.Emergency
import dev.heartguard.app.online.AlertOutbox
import dev.heartguard.app.online.Online

class HeartGuardApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Online.init(this)
        AlertOutbox.init(this)
        DailySummaries.init(this)
        ValidationLog.init(this)
        Emergency.onAlarm = { sign, frame, now -> ValidationLog.alarm(sign, frame, now, demo = MonitorRepository.demo.value != null) }
        // Every alert the countdown sends goes to the outbox; demo alerts are marked TEST.
        Emergency.onAlert = { AlertOutbox.enqueue(it, demo = MonitorRepository.wasDemoAt(it.startedMs)) }
    }
}
