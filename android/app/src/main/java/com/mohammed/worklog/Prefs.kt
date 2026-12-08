package com.mohammed.worklog

import android.content.Context
import android.net.Uri

/** All app settings, stored on the phone. */
object Prefs {
    /** Package names never read. Entries without a dot (e.g. "bank") match any package containing that word. */
    const val DEFAULT_EXCLUDES =
        "com.whatsapp, com.whatsapp.w4b, org.telegram.messenger, com.instagram.android, " +
        "com.facebook.katana, com.facebook.orca, com.snapchat.android, com.zhiliaoapp.musically, " +
        "com.google.android.youtube, com.netflix.mediaclient, com.google.android.apps.photos, " +
        "com.android.systemui, bank, wallet"

    private fun p(c: Context) = c.getSharedPreferences("worklog", Context.MODE_PRIVATE)

    fun folder(c: Context): Uri? = p(c).getString("folder", null)?.let(Uri::parse)
    fun setFolder(c: Context, u: Uri) = p(c).edit().putString("folder", u.toString()).apply()

    fun device(c: Context) = p(c).getString("device", "Mobile")!!.ifBlank { "Mobile" }
    fun lang(c: Context) = p(c).getString("lang", "en-US")!!.ifBlank { "en-US" }
    fun excludes(c: Context) = p(c).getString("excludes", DEFAULT_EXCLUDES)!!

    fun excludeList(c: Context): List<String> =
        excludes(c).split(',', '\n', ' ').map { it.trim().lowercase() }.filter { it.isNotEmpty() }

    fun isExcluded(c: Context, pkg: String): Boolean {
        val p = pkg.lowercase()
        if (p == c.packageName) return true
        return excludeList(c).any { e -> if ('.' in e) p == e else p.contains(e) }
    }

    fun mic(c: Context) = p(c).getBoolean("mic", true)          // mic ON by default
    fun setMic(c: Context, v: Boolean) = p(c).edit().putBoolean("mic", v).apply()

    fun paused(c: Context) = p(c).getBoolean("paused", false)
    fun setPaused(c: Context, v: Boolean) = p(c).edit().putBoolean("paused", v).apply()

    fun save(c: Context, device: String, lang: String, excludes: String) =
        p(c).edit().putString("device", device.trim()).putString("lang", lang.trim())
            .putString("excludes", excludes.trim()).apply()
}
