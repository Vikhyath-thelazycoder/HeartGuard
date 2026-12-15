package dev.heartguard.app.data

import android.content.Context

/** The patient profile asked for in docs/28 §5. Kept on the phone only. */
data class Profile(
    val age: Int,
    val sex: String,
    val smoker: Boolean,
    val diabetes: Boolean,
    val heightCm: Int,
    val weightKg: Int,
)

/** Small key-value store for role, consent, profile and the paired kit. */
class AppPrefs(context: Context) {
    private val p = context.getSharedPreferences("heartguard", Context.MODE_PRIVATE)

    var consentGiven: Boolean
        get() = p.getBoolean("consent", false)
        set(v) = p.edit().putBoolean("consent", v).apply()

    /** "patient" (wears the kit) or "caregiver"; null until chosen. Installs from before T-18.7 are patients. */
    var role: String?
        get() = p.getString("role", null) ?: if (consentGiven) "patient" else null
        set(v) = p.edit().putString("role", v).apply()

    /** Caregiver accepted the notice before signing in (T-18.7). */
    var caregiverConsent: Boolean
        get() = p.getBoolean("caregiver_consent", false)
        set(v) = p.edit().putBoolean("caregiver_consent", v).apply()

    var deviceAddress: String?
        get() = p.getString("device", null)
        set(v) = p.edit().putString("device", v).apply()

    var profile: Profile?
        get() = if (!p.contains("age")) null else Profile(
            p.getInt("age", 0), p.getString("sex", "") ?: "", p.getBoolean("smoker", false),
            p.getBoolean("diabetes", false), p.getInt("height", 0), p.getInt("weight", 0),
        )
        set(v) {
            if (v == null) return
            p.edit().putInt("age", v.age).putString("sex", v.sex).putBoolean("smoker", v.smoker)
                .putBoolean("diabetes", v.diabetes).putInt("height", v.heightCm).putInt("weight", v.weightKg).apply()
        }

    /** "Delete my data" (docs/28 §5 settings). */
    fun clearAll() = p.edit().clear().apply()
}
