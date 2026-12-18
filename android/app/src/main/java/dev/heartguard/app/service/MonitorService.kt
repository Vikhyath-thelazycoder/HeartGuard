package dev.heartguard.app.service
import dev.heartguard.app.ecg.Capture

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.lifecycle.LifecycleService
import androidx.lifecycle.lifecycleScope
import dev.heartguard.app.MainActivity
import dev.heartguard.app.R
import dev.heartguard.app.ble.KitConnection
import dev.heartguard.app.data.AppPrefs
import dev.heartguard.app.data.DailySummaries
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.LinkState
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.engine.Emergency
import dev.heartguard.app.engine.EmergencyState
import dev.heartguard.app.online.AlertOutbox
import dev.heartguard.app.online.LocationFix
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Keeps the Bluetooth link alive in the background with a persistent notification (docs/28 §5).
 * The emergency engine (T-18.6) runs here: a 1-s tick for the disconnect warning and the countdown,
 * and [AlarmController] for the alarm and the "I'm OK?" screen. It also runs the alert outbox
 * (T-18.7), and holds the location service type when the patient allows location, so a fix can be
 * taken for an alert while the phone is locked.
 */
class MonitorService : LifecycleService() {
    private var connection: KitConnection? = null
    private var alarm: AlarmController? = null

    override fun onCreate() {
        super.onCreate()
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL, getString(R.string.channel_monitoring), NotificationManager.IMPORTANCE_LOW),
        )
        promote(getString(R.string.notif_starting))

        val alarm = AlarmController(this).also { alarm = it }
        lifecycleScope.launch {
            Emergency.state.collect {
                alarm.show(it)
                if (it is EmergencyState.Countdown) AlertOutbox.prefetchLocation()
            }
        }
        lifecycleScope.launch { AlertOutbox.run() }
        lifecycleScope.launch {
            while (isActive) {
                Emergency.tick(System.currentTimeMillis())
                delay(1_000)
            }
        }

        lifecycleScope.launch {
            combine(MonitorRepository.link, MonitorRepository.history) { link, history -> link to history.lastOrNull() }
                .collect { (link, last) ->
                    val text = when {
                        link != LinkState.CONNECTED -> getString(R.string.notif_link, link.name.lowercase().replace('_', ' '))
                        last == null -> getString(R.string.notif_waiting)
                        !last.contact -> getString(R.string.notif_sensor_off)
                        last.signalQuality < IotConfig.SIGNAL_QUALITY_MIN -> getString(R.string.notif_unreliable)
                        else -> getString(R.string.notif_vitals, last.hrBpm, last.spo2Pct)
                    }
                    nm.notify(NOTIFICATION_ID, notification(text))
                }
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        super.onStartCommand(intent, flags, startId)
        if (intent?.action == ACTION_IM_OK) {
            Emergency.imOk(System.currentTimeMillis())
            return START_STICKY
        }
        if (intent?.action == ACTION_STOP) {
            stopSelf()
            return START_NOT_STICKY
        }
        promote(null) // location may have been allowed since the service started
        if (intent?.action == ACTION_RETRY && MonitorRepository.link.value != LinkState.CONNECTED) {
            connection?.stop()
            connection = null
            Capture.kit = null
            Capture.reset()
        }
        if (connection == null) {
            val address = AppPrefs(this).deviceAddress ?: run { stopSelf(); return START_NOT_STICKY }
            connection = KitConnection(this, address, lifecycleScope, Capture::receive, Capture::leadsOff).also { Capture.kit = it; it.start() }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        alarm?.release()
        alarm = null
        Capture.kit = null
        Capture.reset()
        connection?.stop()
        connection = null
        DailySummaries.flush()
        super.onDestroy()
    }

    /** Foreground with the connected-device type, plus location when it is allowed. */
    private fun promote(text: String?) {
        val n = notification(text ?: lastText)
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
            ServiceCompat.startForeground(this, NOTIFICATION_ID, n, 0)
            return
        }
        val device = ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
        val withLocation = device or ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
        try {
            ServiceCompat.startForeground(this, NOTIFICATION_ID, n, if (LocationFix.permitted(this)) withLocation else device)
        } catch (_: SecurityException) {
            // Android refuses the location type when the service restarts in the background.
            ServiceCompat.startForeground(this, NOTIFICATION_ID, n, device)
        }
    }

    private var lastText = ""

    private fun notification(text: String): Notification {
        lastText = text
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE,
        )
        return NotificationCompat.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_heart)
            .setContentTitle(getString(R.string.notif_title))
            .setContentText(text)
            .setContentIntent(open)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .build()
    }

    companion object {
        private const val CHANNEL = "monitoring"
        private const val NOTIFICATION_ID = 1
        private const val ACTION_RETRY = "dev.heartguard.app.RETRY"
        private const val ACTION_STOP = "dev.heartguard.app.STOP"
        const val ACTION_IM_OK = "dev.heartguard.app.IM_OK"

        fun start(context: Context) {
            context.startForegroundService(Intent(context, MonitorService::class.java))
        }

        fun retry(context: Context) {
            context.startForegroundService(Intent(context, MonitorService::class.java).setAction(ACTION_RETRY))
        }

        fun stop(context: Context) {
            context.startService(Intent(context, MonitorService::class.java).setAction(ACTION_STOP))
        }
    }
}
