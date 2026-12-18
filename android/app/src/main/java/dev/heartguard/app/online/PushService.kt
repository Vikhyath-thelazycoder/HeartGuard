package dev.heartguard.app.online

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.net.Uri
import androidx.core.app.NotificationCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import dev.heartguard.app.MainActivity
import dev.heartguard.app.R
import dev.heartguard.app.data.ValidationLog
import java.text.DateFormat
import java.util.Date

/**
 * Caregiver side of an alert (docs/28 §7): the relay sends a data-only FCM message with the patient
 * name, danger sign, time, countdown result and location link. It shows a loud notification and
 * tells an open caregiver screen to reload.
 */
class PushService : FirebaseMessagingService() {
    override fun onRegistered(token: String) = Online.onNewPushToken(token)

    override fun onMessageReceived(message: RemoteMessage) {
        val received = System.currentTimeMillis()
        val d = message.data
        val id = d["alert_id"]
        val sent = d["sent_at"]?.let { runCatching { Online.parseTime(it) }.getOrNull() }
        if (d["kind"] == "alert" && id != null && sent != null) ValidationLog.pushReceived(id, sent, received, d["test"] == "1")
        if (d["kind"] == "alert") CaregiverNotifier.show(this, d)
        Online.requestRefresh()
    }
}

object CaregiverNotifier {
    private const val CHANNEL = "caregiver_alerts"

    fun ensureChannel(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java)
        if (nm.getNotificationChannel(CHANNEL) != null) return
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL, context.getString(R.string.channel_caregiver), NotificationManager.IMPORTANCE_HIGH).apply {
                val sound = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                    ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
                setSound(sound, AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
                enableVibration(true)
                vibrationPattern = longArrayOf(0, 800, 400, 800, 400, 800)
                lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
                setBypassDnd(true)
            },
        )
    }

    fun show(context: Context, d: Map<String, String>) {
        ensureChannel(context)
        val test = d["test"] == "1"
        val name = d["patient_name"] ?: "Your contact"
        val sign = d["sign_label"] ?: "Danger sign"
        val at = d["sent_at"]?.let { runCatching { Online.parseTime(it) }.getOrNull() } ?: System.currentTimeMillis()
        val time = DateFormat.getTimeInstance(DateFormat.SHORT).format(Date(at))
        val title = (if (test) "TEST · " else "") + "$name: $sign"
        val body = buildString {
            append(if (d["countdown_result"] == "more_severe") "A more serious sign at $time. " else "No answer to the “Are you OK?” check at $time. ")
            append(if (d["maps_url"] != null) "Location attached. " else "No location shared. ")
            append(if (test) "This is a test alert from the demo." else "Call them now. If they need help, call 112.")
        }
        val open = PendingIntent.getActivity(
            context, 10, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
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
            .setAutoCancel(true)
            .setContentIntent(open)
        d["maps_url"]?.let { url ->
            val map = PendingIntent.getActivity(
                context, (d["alert_id"] ?: url).hashCode(), Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                PendingIntent.FLAG_IMMUTABLE,
            )
            b.addAction(0, context.getString(R.string.open_map), map)
        }
        context.getSystemService(NotificationManager::class.java).notify((d["alert_id"] ?: title).hashCode(), b.build())
    }
}
