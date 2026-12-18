package dev.heartguard.app.ble

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.ParcelUuid
import dev.heartguard.app.contract.Contract
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

data class FoundKit(val name: String, val address: String, val rssi: Int)

fun Context.hasScanPermission(): Boolean =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        checkSelfPermission(Manifest.permission.BLUETOOTH_SCAN) == PackageManager.PERMISSION_GRANTED
    } else {
        checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
    }

/** Kits advertising the HeartGuard service, updated while the flow is collected. */
@SuppressLint("MissingPermission") // callers check hasScanPermission()
fun scanForKits(context: Context): Flow<List<FoundKit>> = callbackFlow {
    val scanner = context.getSystemService(BluetoothManager::class.java)?.adapter?.bluetoothLeScanner
    if (scanner == null) {
        close(IllegalStateException("Bluetooth unavailable"))
        return@callbackFlow
    }
    val found = linkedMapOf<String, FoundKit>()
    val cb = object : ScanCallback() {
        override fun onScanFailed(errorCode: Int) {
            close(IllegalStateException("Bluetooth scan failed ($errorCode)"))
        }

        override fun onScanResult(callbackType: Int, result: ScanResult) {
            val name = result.scanRecord?.deviceName ?: "HeartGuard"
            found[result.device.address] = FoundKit(name, result.device.address, result.rssi)
            trySend(found.values.sortedByDescending { it.rssi })
        }
    }
    val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(Contract.SERVICE)).build()
    val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
    scanner.startScan(listOf(filter), settings, cb)
    awaitClose { runCatching { scanner.stopScan(cb) } }
}
