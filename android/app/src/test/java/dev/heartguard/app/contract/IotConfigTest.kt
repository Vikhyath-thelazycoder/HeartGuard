package dev.heartguard.app.contract

import dev.heartguard.app.data.IotConfig
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** Keeps the app's copy of configs/iot.yaml values in step with the file. */
class IotConfigTest {
    private val yaml = File(File(System.getProperty("repoRoot") ?: "../.."), "configs/iot.yaml").readText()

    private fun value(key: String): Int {
        val m = Regex("""(?m)^\s*$key:\s*(\d+)""").find(yaml) ?: error("$key missing from configs/iot.yaml")
        return m.groupValues[1].toInt()
    }

    @Test
    fun appConstantsMatchTheYaml() {
        assertEquals(value("signal_quality_min"), IotConfig.SIGNAL_QUALITY_MIN)
        assertEquals(value("battery_low_pct"), IotConfig.BATTERY_LOW_PCT)
        assertEquals(value("battery_critical_pct"), IotConfig.BATTERY_CRITICAL_PCT)
        assertEquals(value("disconnect_seconds"), IotConfig.DISCONNECT_SECONDS)
        assertEquals(value("buffer_minutes"), IotConfig.BUFFER_MINUTES)
        assertEquals(value("ecg_recording_seconds"), IotConfig.ECG_RECORDING_SECONDS)
    }
}
