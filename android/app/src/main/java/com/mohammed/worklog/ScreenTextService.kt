package com.mohammed.worklog

import android.accessibilityservice.AccessibilityService
import android.content.pm.PackageManager
import android.os.Handler
import android.os.Looper
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo

/**
 * Reads the TEXT shown in the app on screen through Android Accessibility.
 * No screenshots, no screen recording, no images. Password fields and excluded apps are skipped.
 */
class ScreenTextService : AccessibilityService() {
    private val h = Handler(Looper.getMainLooper())
    private var pending = false
    private var lastRead = 0L
    private var lastBeat = 0L
    private var lastPkg = ""
    private var lastLines: Set<String> = emptySet()
    private val labels = HashMap<String, String>()

    private val readTask = Runnable { pending = false; readNow() }

    override fun onAccessibilityEvent(e: AccessibilityEvent?) {
        val pkg = e?.packageName?.toString() ?: return
        if (Prefs.paused(this) || Prefs.isExcluded(this, pkg)) return
        val now = System.currentTimeMillis()
        if (now - lastBeat > 60_000) {          // once a minute: which app is in use
            lastBeat = now
            LogWriter.write(this, LogWriter.event("heartbeat", pkg, label(pkg)).put("idle_s", 0))
        }
        if (!pending) {                          // read at most about once per second
            pending = true
            val wait = if (pkg != lastPkg) 700L else maxOf(1000L - (now - lastRead), 300L)
            h.postDelayed(readTask, wait)
        }
    }

    private fun readNow() {
        lastRead = System.currentTimeMillis()
        val root = rootInActiveWindow ?: return
        val pkg = root.packageName?.toString() ?: return
        if (Prefs.paused(this) || Prefs.isExcluded(this, pkg)) return
        val lines = LinkedHashSet<String>()
        collect(root, lines, 0, intArrayOf(6000))
        if (lines.isEmpty()) return
        val common = lines.count { it in lastLines }
        val change = 1.0 - common.toDouble() / maxOf(lines.size, lastLines.size)
        if (pkg != lastPkg || change >= 0.15) {
            LogWriter.write(this, LogWriter.event("screen", pkg, label(pkg), lines.joinToString("\n")))
            lastPkg = pkg
            lastLines = lines
        }
    }

    private fun collect(n: AccessibilityNodeInfo?, out: MutableSet<String>, depth: Int, budget: IntArray) {
        if (n == null || depth > 40 || budget[0] <= 0) return
        if (n.isPassword) return
        for (cs in arrayOf(n.text, n.contentDescription)) {
            val s = cs?.toString()?.replace(Regex("\\s+"), " ")?.trim()
            if (!s.isNullOrEmpty() && s.length < 3000 && out.add(s)) budget[0] -= s.length
        }
        for (i in 0 until n.childCount) collect(n.getChild(i), out, depth + 1, budget)
    }

    private fun label(pkg: String) = labels.getOrPut(pkg) {
        try {
            packageManager.getApplicationLabel(packageManager.getApplicationInfo(pkg, 0)).toString()
        } catch (e: PackageManager.NameNotFoundException) { pkg }
    }

    override fun onInterrupt() {}
}
