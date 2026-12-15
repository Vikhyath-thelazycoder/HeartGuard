package dev.heartguard.app.service

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.Ringtone
import android.media.RingtoneManager
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import androidx.core.app.NotificationCompat
import dev.heartguard.app.MainActivity
import dev.heartguard.app.R
import dev.heartguard.app.engine.EmergencyState

/**
 * Sound, vibration and the full-screen "I'm OK?" notification for the countdown (docs/28 §6.3).
 * The notification's full-screen intent opens [MainActivity] over the lock screen.
 */
class AlarmController(private val context: Context) {
    private val nm = context.getSystemService(NotificationManager::class.java)
    private var ringtone: Ringtone? = null
    private val vibrator: Vibrator? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            context.getSystemService(VibratorManager::class.java)?.defaultVibrator
        } else {
            @Suppress("DEPRECATION") context.getSystemService(Vibrator::class.java)
        }

    init {
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL, context.getString(R.string.channel_emergency), NotificationManager.IMPORTANCE_HIGH).apply {
                setSound(null, null) // the ringtone below plays on the alarm stream instead
                enableVibration(false)
                lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
                setBypassDnd(true)
            },
        )
    }

    fun show(state: EmergencyState) {
        when (state) {
            EmergencyState.Monitoring -> { stopSound(); nm.cancel(NOTIFICATION_ID) }
            is EmergencyState.Countdown -> {
                startSound()
                notify(
                    context.getString(R.string.emergency_countdown_title, state.sign.label),
                    context.getString(R.string.emergency_countdown_body),
                    withImOk = true,
                )
            }
            is EmergencyState.AlertSent -> {
                stopSound()
                notify(
                    context.getString(R.string.emergency_sent_title, state.sign.label),
                    context.getString(R.string.emergency_sent_body),
                    withImOk = false,
                )
            }
        }
    }

    fun release() = stopSound()

    private fun notify(title: String, body: String, withImOk: Boolean) {
        val open = PendingIntent.getActivity(
            context, 1, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val b = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_heart)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setOngoing(withImOk)
            .setContentIntent(open)
            .setFullScreenIntent(open, true)
        if (withImOk) {
            val ok = PendingIntent.getService(
                context, 2, Intent(context, MonitorService::class.java).setAction(MonitorService.ACTION_IM_OK),
                PendingIntent.FLAG_IMMUTABLE,
            )
            b.addAction(0, context.getString(R.string.im_ok), ok)
        }
        nm.notify(NOTIFICATION_ID, b.build())
    }

    private fun startSound() {
        if (ringtone?.isPlaying == true) return
        val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
            ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
        ringtone = RingtoneManager.getRingtone(context, uri)?.apply {
            audioAttributes = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build()
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) isLooping = true
            play()
        }
        vibrator?.vibrate(VibrationEffect.createWaveform(longArrayOf(0, 800, 400), 0))
    }

    private fun stopSound() {
        ringtone?.stop()
        ringtone = null
        vibrator?.cancel()
    }

    private companion object {
        const val CHANNEL = "emergency"
        const val NOTIFICATION_ID = 2
    }
}
