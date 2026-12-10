package dev.heartguard.app.data

/**
 * Values from configs/iot.yaml that the app needs (docs/28). The yaml is the single source of truth;
 * IotConfigTest fails if these drift from it.
 */
object IotConfig {
    const val SIGNAL_QUALITY_MIN = 40
    const val BATTERY_LOW_PCT = 15
    const val BATTERY_CRITICAL_PCT = 5
    const val DISCONNECT_SECONDS = 30
    const val BUFFER_MINUTES = 30
    const val ECG_RECORDING_SECONDS = 30
}
