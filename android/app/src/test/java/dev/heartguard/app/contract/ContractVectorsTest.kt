package dev.heartguard.app.contract

import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.File
import java.util.UUID

/** Kotlin half of the T-18.3 contract test: decode the same byte vectors as the Python side. */
class ContractVectorsTest {
    private val root = File(System.getProperty("repoRoot") ?: "../..")
    private val json = JSONObject(File(root, "tests/fixtures/iot/contract_vectors.json").readText())
    private val vectors = json.getJSONObject("vectors")

    private fun hex(s: String) = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
    private fun fields(name: String) = vectors.getJSONObject(name).getJSONObject("fields")
    private fun bytes(name: String) = hex(vectors.getJSONObject(name).getString("hex"))

    @Test
    fun uuidsAndMtuMatch() {
        assertEquals(UUID.fromString(json.getString("service_uuid")), Contract.SERVICE)
        val c = json.getJSONObject("characteristics")
        assertEquals(UUID.fromString(c.getString("vitals")), Contract.VITALS)
        assertEquals(UUID.fromString(c.getString("event")), Contract.EVENT)
        assertEquals(UUID.fromString(c.getString("ecg")), Contract.ECG)
        assertEquals(UUID.fromString(c.getString("control")), Contract.CONTROL)
        assertEquals(UUID.fromString(c.getString("buffer")), Contract.BUFFER)
        assertEquals(json.getInt("required_mtu"), Contract.REQUIRED_MTU)
    }

    @Test
    fun everyVectorDecodesToItsFields() {
        var checked = 0
        for (name in vectors.keys()) {
            val v = vectors.getJSONObject(name)
            val f = v.getJSONObject("fields")
            val data = hex(v.getString("hex"))
            when (v.getString("type")) {
                "VitalsFrame" -> assertEquals(
                    VitalsFrame(
                        f.getLong("seq"), f.getLong("device_time_ms"), f.getInt("hr_bpm"), f.getInt("spo2_pct"),
                        f.getInt("signal_quality"), f.getBoolean("contact"), f.getInt("motion_g_x100"),
                        f.getInt("battery_pct"), f.getInt("flags"),
                    ),
                    VitalsFrame.decode(data),
                )
                "EventFrame" -> assertEquals(
                    EventFrame(f.getLong("seq"), f.getLong("device_time_ms"), EventType.of(f.getInt("type")), f.getInt("value")),
                    EventFrame.decode(data),
                )
                "EcgFrame" -> {
                    val s = f.getJSONArray("samples")
                    assertEquals(
                        EcgFrame(f.getInt("recording_id"), f.getInt("frame"), ShortArray(s.length()) { s.getInt(it).toShort() }),
                        EcgFrame.decode(data),
                    )
                }
                "ControlFrame" -> {
                    val cmd = ControlCommand.entries.first { it.code == f.getInt("cmd") }
                    val frame = ControlFrame(cmd, f.getLong("arg"))
                    assertEquals(frame, ControlFrame.decode(data))
                    assertArrayEquals(data, frame.encode())
                }
                else -> error("unknown vector type in $name")
            }
            checked++
        }
        assertEquals(vectors.length(), checked)
    }

    @Test
    fun bufferReplayDecodesRecordsThenMarker() {
        val a = bytes("vitals_rest")
        val b = bytes("vitals_fall_buffered")
        val frames = decodeBuffer(a + b + Contract.BUFFER_END)
        assertEquals(listOf(VitalsFrame.decode(a), VitalsFrame.decode(b)), frames)
        assertEquals(fields("vitals_rest").getLong("seq"), frames[0].seq)
    }

    @Test
    fun badFramesAreRejected() {
        assertThrows(ContractException::class.java) { VitalsFrame.decode(ByteArray(15)) }
        val tooHighHr = bytes("vitals_rest").also { it[8] = 251.toByte() }
        assertThrows(ContractException::class.java) { VitalsFrame.decode(tooHighHr) }
        val badFlags = bytes("vitals_rest").also { it[15] = 8 }
        assertThrows(ContractException::class.java) { VitalsFrame.decode(badFlags) }
        val reservedSeq = bytes("vitals_rest").also { for (i in 0..3) it[i] = 0xFF.toByte() }
        assertThrows(ContractException::class.java) { VitalsFrame.decode(reservedSeq) }
        assertThrows(ContractException::class.java) { decodeBuffer(bytes("vitals_rest")) }
        val unknownEvent = bytes("event_sensor_off").also { it[8] = 9 }
        assertThrows(ContractException::class.java) { EventFrame.decode(unknownEvent) }
    }
}
