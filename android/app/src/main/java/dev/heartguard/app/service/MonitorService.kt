package dev.heartguard.app.service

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
import dev.heartguard.app.data.IotConfig
import dev.heartguard.app.data.LinkState
import dev.heartguard.app.data.MonitorRepository
import dev.heartguard.app.engine.Emergency
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Keeps the Bluetooth link alive in the background with a persistent notification (docs/28 §5).
 * The emergency engine (T-18.6) runs here: a 1-s tick for the disconnect warning and the countdown,
 * and [AlarmController] for the alarm and the "I'm OK?" screen.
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
        val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE else 0
        ServiceCompat.startForeground(this, NOTIFICATION_ID, notification(getString(R.string.notif_starting)), type)

        val alarm = AlarmController(this).also { alarm = it }
        lifecycleScope.launch { Emergency.state.collect { alarm.show(it) } }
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
        if (connection == null) {
            val address = AppPrefs(this).deviceAddress ?: run { stopSelf(); return START_NOT_STICKY }
            connection = KitConnection(this, address, lifecycleScope).also { it.start() }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        alarm?.release()
        alarm = null
        connection?.stop()
        connection = null
        super.onDestroy()
    }

    private fun notification(text: String): Notification {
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
        private const val ACTION_STOP = "dev.heartguard.app.STOP"
        const val ACTION_IM_OK = "dev.heartguard.app.IM_OK"

        fun start(context: Context) {
            context.startForegroundService(Intent(context, MonitorService::class.java))
        }

        fun stop(context: Context) {
            context.startService(Intent(context, MonitorService::class.java).setAction(ACTION_STOP))
        }
    }
}
