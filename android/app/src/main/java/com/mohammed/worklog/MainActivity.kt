package com.mohammed.worklog

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private lateinit var status: TextView
    private val pickFolder = 1

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val pad = (16 * resources.displayMetrics.density).toInt()
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(pad, pad, pad, pad) }

        fun btn(t: String, f: () -> Unit) =
            Button(this).apply { text = t; isAllCaps = false; setOnClickListener { f() } }.also { col.addView(it) }
        fun label(t: String) =
            TextView(this).apply { text = t; textSize = 14f; setPadding(0, pad, 0, 0) }.also { col.addView(it) }
        fun field(v: String) = EditText(this).apply { setText(v); textSize = 14f }.also { col.addView(it) }

        col.addView(TextView(this).apply { text = "WorkLog AI"; textSize = 26f })
        col.addView(TextView(this).apply { text = "Text-only work log. No screenshots, no images, audio never saved." })
        status = label("")

        label("Setup (one time)")
        btn("1. Choose WorkLog folder") {
            startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), pickFolder)
        }
        btn("2. Allow microphone & notifications") {
            val perms = mutableListOf(Manifest.permission.RECORD_AUDIO)
            if (Build.VERSION.SDK_INT >= 33) perms += Manifest.permission.POST_NOTIFICATIONS
            requestPermissions(perms.toTypedArray(), 2)
        }
        btn("3. Turn ON screen-text reading (Accessibility → WorkLog AI)") {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        btn("4. START WorkLog") { send(MicService.ACT_START) }

        label("Controls (also in the notification)")
        btn("Mic ON / OFF") { send(MicService.ACT_MIC) }
        btn("Pause / Resume everything") { send(MicService.ACT_PAUSE) }
        btn("Stop WorkLog") { send(MicService.ACT_STOP) }

        label("Device name (shown in reports)")
        val dev = field(Prefs.device(this))
        label("Speech language: en-US, en-IN, ar-AE, hi-IN, ur-PK")
        val lang = field(Prefs.lang(this))
        label("Never read these apps (package names, comma separated; a word like 'bank' matches any app containing it)")
        val ex = field(Prefs.excludes(this)).apply { minLines = 4 }
        btn("Save settings") {
            Prefs.save(this, dev.text.toString(), lang.text.toString(), ex.text.toString())
            Toast.makeText(this, "Saved", Toast.LENGTH_SHORT).show()
            if (MicService.running) send(MicService.ACT_REFRESH)
        }

        setContentView(ScrollView(this).apply { addView(col) })
    }

    override fun onResume() {
        super.onResume()
        refreshStatus()
    }

    private fun micAllowed() =
        checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    private fun a11yOn(): Boolean {
        val s = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: ""
        return s.contains("$packageName/")
    }

    private fun send(action: String) {
        if (action != MicService.ACT_STOP && !micAllowed()) {
            Toast.makeText(this, "Do step 2 first (microphone permission)", Toast.LENGTH_LONG).show(); return
        }
        if (action != MicService.ACT_STOP && Prefs.folder(this) == null) {
            Toast.makeText(this, "Do step 1 first (choose folder)", Toast.LENGTH_LONG).show(); return
        }
        val i = Intent(this, MicService::class.java).setAction(action)
        if (action == MicService.ACT_STOP) startService(i) else startForegroundService(i)
        status.postDelayed({ refreshStatus() }, 400)
    }

    private fun refreshStatus() {
        fun ok(b: Boolean) = if (b) "✅" else "❌"
        status.text = """
            ${ok(Prefs.folder(this) != null)} Folder chosen
            ${ok(micAllowed())} Microphone allowed
            ${ok(a11yOn())} Screen-text reading ON
            ${ok(MicService.running)} WorkLog running
            Mic: ${if (Prefs.mic(this)) "ON" else "OFF"}   •   ${if (Prefs.paused(this)) "PAUSED" else "Recording"}
        """.trimIndent()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri = data?.data
        if (requestCode == pickFolder && resultCode == RESULT_OK && uri != null) {
            contentResolver.takePersistableUriPermission(
                uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            )
            Prefs.setFolder(this, uri)
            refreshStatus()
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        refreshStatus()
    }
}
