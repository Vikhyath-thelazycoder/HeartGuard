package dev.heartguard.app.contract

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID

/**
 * Bluetooth contract between the ESP32 kit and the app (docs/28 §4).
 *
 * Kotlin half of `heartguard.iot.contract`: same layouts, same range checks. Both sides decode the
 * byte vectors in `tests/fixtures/iot/contract_vectors.json` (ContractVectorsTest).
 * Unsigned 32-bit fields are held in [Long].
 */
object Contract {
    val SERVICE: UUID = UUID.fromString("6e48a000-1f6b-4d4c-9b1a-4865617274a1")
    val VITALS: UUID = UUID.fromString("6e48a001-1f6b-4d4c-9b1a-4865617274a1")
    val EVENT: UUID = UUID.fromString("6e48a002-1f6b-4d4c-9b1a-4865617274a1")
    val ECG: UUID = UUID.fromString("6e48a003-1f6b-4d4c-9b1a-4865617274a1")
    val CONTROL: UUID = UUID.fromString("6e48a004-1f6b-4d4c-9b1a-4865617274a1")
    val BUFFER: UUID = UUID.fromString("6e48a005-1f6b-4d4c-9b1a-4865617274a1")

    /** ECG frames are 44 bytes, above the 20-byte default payload. */
    const val REQUIRED_MTU = 247
    val BUFFER_END: ByteArray = ByteArray(16) { 0xFF.toByte() }
}

class ContractException(message: String) : IllegalArgumentException(message)

private fun le(data: ByteArray, size: Int, name: String): ByteBuffer {
    if (data.size != size) throw ContractException("$name: expected $size bytes, got ${data.size}")
    return ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
}

private fun ByteBuffer.u8(): Int = get().toInt() and 0xFF
private fun ByteBuffer.u16(): Int = short.toInt() and 0xFFFF
private fun ByteBuffer.u32(): Long = int.toLong() and 0xFFFFFFFFL

private fun check(ok: Boolean, name: String) {
    if (!ok) throw ContractException("$name: field out of range")
}

object VitalsFlag {
    const val FALL_CANDIDATE = 1
    const val BUFFERED = 2
    const val LEADS_OFF = 4
}

/** 1 Hz reading. hr/spo2 0 = no value; motion is the peak resultant acceleration in the last second. */
data class VitalsFrame(
    val seq: Long,
    val deviceTimeMs: Long,
    val hrBpm: Int,
    val spo2Pct: Int,
    val signalQuality: Int,
    val contact: Boolean,
    val motionGx100: Int,
    val batteryPct: Int,
    val flags: Int,
) {
    val motionG: Double get() = motionGx100 / 100.0
    fun has(flag: Int): Boolean = flags and flag != 0

    companion object {
        const val SIZE = 16

        fun decode(data: ByteArray): VitalsFrame {
            val b = le(data, SIZE, "VitalsFrame")
            val f = VitalsFrame(b.u32(), b.u32(), b.u8(), b.u8(), b.u8(), b.u8() == 1, b.u16(), b.u8(), b.u8())
            val contactByte = data[11].toInt() and 0xFF
            check(
                f.seq < 0xFFFFFFFFL && f.hrBpm <= 250 && f.spo2Pct <= 100 && f.signalQuality <= 100 &&
                    contactByte <= 1 && f.motionGx100 <= 1600 && f.batteryPct <= 100 && f.flags and 0b111.inv() == 0,
                "VitalsFrame",
            )
            return f
        }
    }
}

enum class EventType(val code: Int) {
    FALL_CANDIDATE(1), SENSOR_OFF(2), LOW_BATTERY(3), BUFFER_FULL(4);

    companion object {
        fun of(code: Int): EventType =
            entries.firstOrNull { it.code == code } ?: throw ContractException("EventFrame: unknown type $code")
    }
}

data class EventFrame(val seq: Long, val deviceTimeMs: Long, val type: EventType, val value: Int) {
    companion object {
        const val SIZE = 11

        fun decode(data: ByteArray): EventFrame {
            val b = le(data, SIZE, "EventFrame")
            return EventFrame(b.u32(), b.u32(), EventType.of(b.u8()), b.u16())
        }
    }
}

/** 20 consecutive ADC samples of one 30-second ECG recording. */
data class EcgFrame(val recordingId: Int, val frame: Int, val samples: ShortArray) {
    override fun equals(other: Any?): Boolean =
        other is EcgFrame && recordingId == other.recordingId && frame == other.frame && samples.contentEquals(other.samples)

    override fun hashCode(): Int = (recordingId * 31 + frame) * 31 + samples.contentHashCode()

    companion object {
        const val SAMPLES = 20
        const val SIZE = 44

        fun decode(data: ByteArray): EcgFrame {
            val b = le(data, SIZE, "EcgFrame")
            val id = b.u16()
            val frame = b.u16()
            return EcgFrame(id, frame, ShortArray(SAMPLES) { b.short })
        }
    }
}

enum class ControlCommand(val code: Int) { START_ECG(1), STOP_ECG(2), TIME_SYNC(3), REQUEST_BUFFER(4) }

/** App -> kit command. REQUEST_BUFFER's arg is the last seq the app holds (0 = everything). */
data class ControlFrame(val cmd: ControlCommand, val arg: Long = 0) {
    init {
        check(arg in 0..0xFFFFFFFFL, "ControlFrame")
    }

    fun encode(): ByteArray =
        ByteBuffer.allocate(SIZE).order(ByteOrder.LITTLE_ENDIAN).put(cmd.code.toByte()).putInt(arg.toInt()).array()

    companion object {
        const val SIZE = 5

        fun decode(data: ByteArray): ControlFrame {
            val b = le(data, SIZE, "ControlFrame")
            val code = b.u8()
            val cmd = ControlCommand.entries.firstOrNull { it.code == code }
                ?: throw ContractException("ControlFrame: unknown command $code")
            return ControlFrame(cmd, b.u32())
        }
    }
}

/** Decodes a whole buffer replay: 16-byte vitals records followed by [Contract.BUFFER_END]. */
fun decodeBuffer(data: ByteArray): List<VitalsFrame> {
    val size = VitalsFrame.SIZE
    val end = Contract.BUFFER_END
    if (data.size % size != 0 || data.size < size || !data.copyOfRange(data.size - size, data.size).contentEquals(end)) {
        throw ContractException("buffer replay must be whole 16-byte records ending with the marker")
    }
    return (0 until data.size - size step size).map { VitalsFrame.decode(data.copyOfRange(it, it + size)) }
}
