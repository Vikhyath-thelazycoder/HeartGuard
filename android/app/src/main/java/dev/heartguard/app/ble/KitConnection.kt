package dev.heartguard.app.ble

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.util.Log
import dev.heartguard.app.contract.Contract
import dev.heartguard.app.contract.ContractException
import dev.heartguard.app.contract.ControlCommand
import dev.heartguard.app.contract.ControlFrame
import dev.heartguard.app.contract.EcgFrame
import dev.heartguard.app.contract.EventFrame
import dev.heartguard.app.contract.VitalsFrame
import dev.heartguard.app.contract.decodeBuffer
import dev.heartguard.app.data.LinkState
import dev.heartguard.app.data.MonitorRepository
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeout
import java.io.ByteArrayOutputStream
import java.util.UUID

private const val TAG = "KitConnection"
private val CCCD: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

fun Context.hasBlePermission(): Boolean =
    Build.VERSION.SDK_INT < Build.VERSION_CODES.S ||
        checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED

/**
 * One connection to the paired kit. Android allows one GATT operation at a time, so every operation
 * goes through [op], which waits for its callback. After a drop it reconnects with autoConnect, then
 * asks the kit for the readings it buffered while away (docs/28 §4).
 */
@SuppressLint("MissingPermission") // every entry point checks hasBlePermission()
class KitConnection(
    private val context: Context,
    private val address: String,
    private val scope: CoroutineScope,
    private val onEcg: (EcgFrame) -> Unit = {},
    private val onLeadsOff: () -> Unit = {},
) {
    @Volatile private var gatt: BluetoothGatt? = null
    private val opLock = Mutex()
    private var pending: CompletableDeferred<Int>? = null
    private var pendingKind: Op? = null

    private enum class Op { MTU, DISCOVER, DESCRIPTOR, WRITE }
    private val bufferBytes = ByteArrayOutputStream()
    private var setupJob: Job? = null
    @Volatile private var stopped = false
    private var reconnectJob: Job? = null

    fun start() {
        stopped = false
        val manager = context.getSystemService(BluetoothManager::class.java)
        val adapter = manager?.adapter
        when {
            !context.hasBlePermission() -> MonitorRepository.setLink(LinkState.NO_PERMISSION)
            adapter == null || !adapter.isEnabled -> MonitorRepository.setLink(LinkState.BLUETOOTH_OFF)
            else -> connect(adapter.getRemoteDevice(address), autoConnect = false)
        }
    }

    fun stop() {
        stopped = true
        reconnectJob?.cancel()
        setupJob?.cancel()
        val old = gatt
        gatt = null
        pending?.cancel()
        if (context.hasBlePermission()) {
            old?.disconnect()
            old?.close()
        }
        MonitorRepository.setLink(LinkState.IDLE)
    }

    suspend fun startEcg(seconds: Int = 30) = send(ControlFrame(ControlCommand.START_ECG, seconds.toLong()))
    suspend fun stopEcg() = send(ControlFrame(ControlCommand.STOP_ECG))

    private fun connect(device: BluetoothDevice, autoConnect: Boolean) {
        MonitorRepository.setLink(LinkState.CONNECTING)
        gatt?.close()
        gatt = device.connectGatt(context, autoConnect, callback, BluetoothDevice.TRANSPORT_LE)
    }

    /** Runs one GATT operation and waits for its callback status. */
    private suspend fun op(name: String, kind: Op, start: (BluetoothGatt) -> Boolean): Int = opLock.withLock {
        val g = gatt ?: error("$name: not connected")
        val done = CompletableDeferred<Int>()
        pending = done
        pendingKind = kind
        if (!start(g)) error("$name: could not start")
        withTimeout(5_000) { done.await() }.also { if (it != BluetoothGatt.GATT_SUCCESS) error("$name: status $it") }
    }

    private suspend fun send(frame: ControlFrame) {
        val bytes = frame.encode()
        op("write ${frame.cmd}", Op.WRITE) { g ->
            val ch = g.getService(Contract.SERVICE)?.getCharacteristic(Contract.CONTROL) ?: return@op false
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                g.writeCharacteristic(ch, bytes, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT) == BluetoothStatusCodes.SUCCESS
            } else {
                @Suppress("DEPRECATION")
                ch.value = bytes
                ch.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
                @Suppress("DEPRECATION")
                g.writeCharacteristic(ch)
            }
        }
    }

    private suspend fun subscribe(uuid: UUID) {
        op("subscribe $uuid", Op.DESCRIPTOR) { g ->
            val svc = g.getService(Contract.SERVICE) ?: return@op false.also { Log.w(TAG, "service missing") }
            val ch = svc.getCharacteristic(uuid) ?: return@op false.also { Log.w(TAG, "$uuid missing") }
            val d = ch.getDescriptor(CCCD) ?: return@op false.also { Log.w(TAG, "$uuid has no CCCD") }
            g.setCharacteristicNotification(ch, true)
            val on = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                val code = g.writeDescriptor(d, on)
                if (code != BluetoothStatusCodes.SUCCESS) Log.w(TAG, "writeDescriptor $uuid returned $code")
                code == BluetoothStatusCodes.SUCCESS
            } else {
                @Suppress("DEPRECATION")
                d.value = on
                @Suppress("DEPRECATION")
                g.writeDescriptor(d)
            }
        }
    }

    /**
     * Android keeps a copy of the kit's services per address. A copy saved while the board ran an
     * older sketch lacks this service, so drop it before each discovery (hidden API, best effort).
     */
    private fun refreshCache() {
        try {
            val ok = gatt?.javaClass?.getMethod("refresh")?.invoke(gatt) as? Boolean
            Log.d(TAG, "gatt cache refresh: $ok")
        } catch (e: Exception) {
            Log.w(TAG, "gatt cache refresh unavailable: ${e.message}")
        }
    }

    /** MTU, services, notifications, clock, then the buffered readings. */
    private fun setUp() {
        setupJob?.cancel()
        setupJob = scope.launch {
            try {
                op("mtu", Op.MTU) { it.requestMtu(Contract.REQUIRED_MTU) }
                refreshCache()
                op("discover", Op.DISCOVER) { it.discoverServices() }
                for (u in listOf(Contract.VITALS, Contract.EVENT, Contract.ECG, Contract.BUFFER)) subscribe(u)
                send(ControlFrame(ControlCommand.TIME_SYNC, System.currentTimeMillis() / 1000))
                bufferBytes.reset()
                send(ControlFrame(ControlCommand.REQUEST_BUFFER, MonitorRepository.lastSeq()))
                MonitorRepository.setLink(LinkState.CONNECTED)
            } catch (e: Exception) {
                Log.w(TAG, "setup failed: ${e.message}")
                gatt?.disconnect()
            }
        }
    }

    private fun onNotify(uuid: UUID, value: ByteArray) {
        try {
            when (uuid) {
                Contract.VITALS -> {
                    val reading = VitalsFrame.decode(value)
                    if (reading.has(dev.heartguard.app.contract.VitalsFlag.LEADS_OFF)) onLeadsOff()
                    MonitorRepository.add(listOf(reading))
                }
                Contract.EVENT -> MonitorRepository.addEvent(EventFrame.decode(value))
                Contract.ECG -> onEcg(EcgFrame.decode(value))
                Contract.BUFFER -> {
                    bufferBytes.write(value)
                    val all = bufferBytes.toByteArray()
                    if (all.size >= 16 && all.copyOfRange(all.size - 16, all.size).contentEquals(Contract.BUFFER_END)) {
                        bufferBytes.reset()
                        MonitorRepository.add(decodeBuffer(all))
                    }
                }
            }
        } catch (e: ContractException) {
            Log.w(TAG, "dropped bad frame on $uuid: ${e.message}")
            if (uuid == Contract.BUFFER) bufferBytes.reset()
        }
    }

    private fun finish(kind: Op, status: Int) {
        if (pendingKind == kind) {
            pendingKind = null
            pending?.complete(status)
        }
    }

    private val callback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            scope.launch {
                if (stopped || g !== gatt) return@launch
                if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                    reconnectJob?.cancel()
                    setUp()
                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                    setupJob?.cancel()
                    pending?.completeExceptionally(IllegalStateException("disconnected"))
                    MonitorRepository.setLink(LinkState.DISCONNECTED)
                    reconnectJob?.cancel()
                    reconnectJob = scope.launch retry@{
                        delay(2_000)
                        if (stopped || g !== gatt) return@retry
                        when {
                            !context.hasBlePermission() -> MonitorRepository.setLink(LinkState.NO_PERMISSION)
                            context.getSystemService(BluetoothManager::class.java)?.adapter?.isEnabled != true ->
                                MonitorRepository.setLink(LinkState.BLUETOOTH_OFF)
                            else -> connect(g.device, autoConnect = true)
                        }
                    }
                }
            }
        }

        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) {
            if (stopped || g !== gatt) return
            finish(Op.MTU, status) // the kit may also start an MTU exchange itself; only ours completes
        }

        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            if (stopped || g !== gatt) return
            finish(Op.DISCOVER, status)
        }

        override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) {
            if (stopped || g !== gatt) return
            finish(Op.DESCRIPTOR, status)
        }

        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) {
            if (stopped || g !== gatt) return
            finish(Op.WRITE, status)
        }

        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) {
            if (!stopped && g === gatt) onNotify(c.uuid, value)
        }

        @Deprecated("Android 12 and older")
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
            if (!stopped && g === gatt && Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
                @Suppress("DEPRECATION")
                onNotify(c.uuid, c.value ?: return)
            }
        }
    }
}
