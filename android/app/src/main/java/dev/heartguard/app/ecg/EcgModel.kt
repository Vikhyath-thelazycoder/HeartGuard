package dev.heartguard.app.ecg

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.*

private fun JSONArray.values() = DoubleArray(length()) { getDouble(it) }
private fun DoubleArray.quantile(q: Double): Double {
    val a = sortedArray()
    val p = q * lastIndex
    val i = p.toInt()
    return a[i] + (p-i)*(a[min(i+1,lastIndex)]-a[i])
}
private fun DoubleArray.median() = quantile(.5)
private fun DoubleArray.centered(): DoubleArray {
    val m = average()
    return DoubleArray(size) { this[it]-m }
}
private fun DoubleArray.variance() = centered().sumOf { it*it } / size
private fun DoubleArray.diff() = DoubleArray(lastIndex) { this[it+1]-this[it] }
private fun DoubleArray.range() = max()-min()

data class Reading(val code: String, val message: String, val features: DoubleArray = doubleArrayOf())

/** Mirrors heartguard.ecg.signal at the kit's native rate. No network or storage. */
class EcgModel(private val model: JSONObject) {
    private val s = model.getJSONObject("signal")
    private val fs = s.getInt("fs")
    private fun samples(key: String) = (s.getDouble(key)*fs).toInt()
    private val filter = model.getJSONObject("filter")
    private val b = filter.getJSONArray("b").values()
    private val a = filter.getJSONArray("a").values()
    init {
        require(model.getInt("format")==1 && fs==250 && s.getInt("seconds")==30)
    }

    private fun pass(x: DoubleArray): DoubleArray {
        val z = filter.getJSONArray("zi").values()
        for (i in z.indices) z[i] *= x[0]
        return DoubleArray(x.size) { i ->
            val y = b[0]*x[i]+z[0]
            for (j in z.indices) {
                z[j] = (if (j<z.lastIndex) z[j+1] else 0.0) + b[j+1]*x[i] - a[j+1]*y
            }
            y
        }
    }

    private fun scale(x: DoubleArray): DoubleArray? {
        val pad = 3*b.size
        val ext = DoubleArray(x.size+2*pad) {
            val i = it-pad
            when {
                i<0 -> 2*x.first()-x[-i]
                i>=x.size -> 2*x.last()-x[2*x.lastIndex-i]
                else -> x[i]
            }
        }
        val y = pass(pass(ext).reversedArray()).reversedArray().copyOfRange(pad,pad+x.size)
        val m = y.median()
        val mad = s.getDouble("mad_scale")*DoubleArray(y.size) { abs(y[it]-m) }.median()
        if (mad<=1e-9) return null
        return DoubleArray(y.size) { (y[it]-m)/mad }
    }

    private fun peaks(y: DoubleArray): List<Int> {
        val w = (s.getDouble("integrate_seconds")*fs+.5).toInt()
        val c = DoubleArray(y.size+1)
        for (i in 1..y.lastIndex) {
            val d = y[i]-y[i-1]
            c[i+1] = c[i]+d*d
        }
        val energy = DoubleArray(y.size) { (c[min(y.size,it+w/2+1)]-c[max(0,it-w/2)])/w }
        val block = samples("block_seconds")
        val threshold = s.getDouble("threshold")*DoubleArray(y.size/block) {
            energy.copyOfRange(it*block,(it+1)*block).max()
        }.median()
        val gap = samples("refractory_seconds")
        val candidates = mutableListOf<Int>()
        for (i in 1 until y.lastIndex) {
            val v = energy[i]
            if (v<threshold || v<=energy[i-1] || v<energy[i+1]) continue
            if (candidates.isEmpty() || i-candidates.last()>=gap) candidates.add(i)
            else if (v>energy[candidates.last()]) candidates[candidates.lastIndex] = i
        }
        val radius = samples("refine_seconds")
        val result = mutableListOf<Int>()
        for (i in candidates) {
            val p = (max(0,i-radius)..min(y.lastIndex,i+radius)).maxBy { abs(y[it]) }
            if (result.isEmpty() || p-result.last()>=gap) result.add(p)
        }
        return result
    }

    private fun features(y: DoubleArray): DoubleArray {
        val p = peaks(y)
        val f = DoubleArray(20) { Double.NaN }
        val count = s.getInt("min_beats")
        f[0] = p.size/(y.size.toDouble()/fs)*60
        if (p.size>=count) {
            val rr = DoubleArray(p.size-1) { (p[it+1]-p[it]).toDouble()/fs }
            val d = rr.diff()
            val med = rr.median()
            val sd1 = sqrt(d.variance()/2)
            val sd2 = sqrt(max(0.0,2*rr.variance()-d.variance()/2))
            f[1] = rr.average()
            f[2] = sqrt(rr.variance())
            f[3] = f[2]/f[1]
            f[4] = med
            f[5] = rr.quantile(.75)-rr.quantile(.25)
            f[6] = sqrt(d.sumOf { it*it }/d.size)
            f[7] = d.count { abs(it)>.05 }.toDouble()/d.size
            f[8] = d.indices.count { abs(d[it])>.15*rr[it] }.toDouble()/d.size
            f[9] = rr.count { abs(it-med)>.2*med }.toDouble()/rr.size
            f[10] = rr.max()/rr.min()
            f[11] = sd1
            f[12] = sd2
            if (sd2>1e-9) f[13]=sd1/sd2
        }
        val sd = max(sqrt(y.variance()),1e-12)
        f[18] = y.centered().sumOf { (it/sd).pow(4) }/y.size
        val guard = samples("noise_guard_seconds")
        val level = s.getDouble("noise_level")
        f[19] = y.indices.count { i -> abs(y[i])>level && p.none { abs(i-it)<=guard } }.toDouble()/y.size
        val pre = samples("pre_seconds")
        val post = samples("post_seconds")
        val beats = p.filter { it>=pre && it+post<y.size }.map { y.copyOfRange(it-pre,it+post+1) }
        if (beats.size<count) return f
        val template = DoubleArray(pre+post+1) { j -> DoubleArray(beats.size) { beats[it][j] }.median() }
        val sign = if (template[pre]<0) -1.0 else 1.0
        for (i in template.indices) template[i]*=sign
        val t = template.centered()
        val corrs = DoubleArray(beats.size) { i ->
            val u = beats[i].centered()
            val den = sqrt(u.sumOf { it*it }*t.sumOf { it*it })
            if (den>1e-12) sign*u.indices.sumOf { u[it]*t[it] }/den else 0.0
        }
        f[14] = corrs.average()
        f[15] = corrs.count { it<s.getDouble("low_corr") }.toDouble()/corrs.size
        val amp = template[pre]-template.min()
        if (amp>1e-9) f[16] = template.copyOf(pre-samples("p_end_seconds")+1).range()/amp
        val amps = DoubleArray(beats.size) { beats[it][pre]*sign }
        if (amps.average()>1e-9) f[17] = sqrt(amps.variance())/amps.average()
        return f
    }

    fun classify(x: DoubleArray): Reading {
        fun refuse(key: String) = Reading(key,model.getJSONObject("refused").getString(key))
        require(x.size<=7500 && x.all { it in 0.0..4095.0 })
        if (x.size<samples("min_seconds")) return refuse("short")
        val f = features(scale(x) ?: return refuse("flat"))
        val scores = model.getJSONArray("base_margin").values()
        val trees = model.getJSONArray("trees")
        for (i in 0 until trees.length()) {
            val tree = trees.getJSONObject(i)
            val left = tree.getJSONArray("left")
            val value = tree.getJSONArray("value")
            var n = 0
            while (left.getInt(n)!=-1) {
                val v = f[tree.getJSONArray("feature").getInt(n)].toFloat()
                val goLeft = if (v.isNaN()) tree.getJSONArray("default_left").getBoolean(n)
                    else v<value.getDouble(n).toFloat()
                n = if (goLeft) left.getInt(n) else tree.getJSONArray("right").getInt(n)
            }
            scores[tree.getInt("class")]+=value.getDouble(n)
        }
        val code = model.getJSONArray("classes").getString(scores.indices.maxBy { scores[it] })
        return Reading(code,model.getJSONObject("messages").getString(code),f)
    }
}
