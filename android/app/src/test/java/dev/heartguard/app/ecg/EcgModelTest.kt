package dev.heartguard.app.ecg

import java.io.File
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

class EcgModelTest {
    @Test fun matchesPython() {
        val root = File(System.getProperty("repoRoot")!!)
        val model = EcgModel(JSONObject(File(root,"android/app/src/main/assets/ecg_model.json").readText()))
        val rows = JSONArray(File(root,"tests/fixtures/ecg/vectors.json").readText())
        for (i in 0 until rows.length()) {
            val row = rows.getJSONObject(i)
            val x = row.getJSONArray("samples")
            val result = model.classify(DoubleArray(x.length()) { x.getDouble(it) })
            assertEquals(row.getString("expected"),result.code)
            val f = row.getJSONArray("features")
            result.features.forEachIndexed { j, v -> assertEquals("feature $j", f.optDouble(j), v, 1e-5) }
        }
        assertEquals("short",model.classify(DoubleArray(50)).code)
        assertEquals("flat",model.classify(DoubleArray(7500) { 2048.0 }).code)
    }
}
