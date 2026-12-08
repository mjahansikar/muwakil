package com.mohammed.worklog

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.util.Log

/**
 * Keeps WorkLog running with a notification and turns speech into TEXT.
 * Audio is never saved - only the recognised words go into the log.
 * Notification buttons: Mic on/off, Pause/Resume.
 */
class MicService : Service() {
    companion object {
        const val ACT_START = "start"
        const val ACT_MIC = "mic"
        const val ACT_PAUSE = "pause"
        const val ACT_REFRESH = "refresh"
        const val ACT_STOP = "stop"
        private const val CH = "worklog"
        var running = false
    }

    private val h = Handler(Looper.getMainLooper())
    private var rec: SpeechRecognizer? = null
    private var listening = false

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACT_MIC -> Prefs.setMic(this, !Prefs.mic(this)).also {
                LogWriter.write(this, LogWriter.event("status", text = if (Prefs.mic(this)) "mic on" else "mic off"))
            }
            ACT_PAUSE -> Prefs.setPaused(this, !Prefs.paused(this)).also {
                LogWriter.write(this, LogWriter.event("status", text = if (Prefs.paused(this)) "paused" else "resumed"))
            }
            ACT_STOP -> {
                stopListening()
                running = false
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
                return START_NOT_STICKY
            }
        }
        if (!goForeground()) { stopSelf(); return START_NOT_STICKY }
        if (!running) LogWriter.write(this, LogWriter.event("status", text = "mobile started"))
        running = true
        refresh()
        return START_STICKY
    }

    private fun hasMicPermission() =
        checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    private fun refresh() {
        if (Prefs.mic(this) && !Prefs.paused(this) && hasMicPermission()) startListening() else stopListening()
        getSystemService(NotificationManager::class.java).notify(1, buildNotification())
    }

    // ------------------------------------------------------------ notification
    private fun goForeground(): Boolean = try {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CH, "WorkLog AI", NotificationManager.IMPORTANCE_LOW))
        if (Build.VERSION.SDK_INT >= 29)
            startForeground(1, buildNotification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
        else startForeground(1, buildNotification())
        true
    } catch (e: Exception) {
        Log.w("WorkLog", "cannot start foreground", e); false
    }

    private fun action(act: String, req: Int) = PendingIntent.getService(
        this, req, Intent(this, MicService::class.java).setAction(act),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    private fun buildNotification(): Notification {
        val state = when {
            Prefs.paused(this) -> "⏸ Paused - nothing is recorded"
            Prefs.mic(this) -> "🎤 Mic ON  •  📝 reading work-app text"
            else -> "🔇 Mic OFF  •  📝 reading work-app text"
        }
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE
        )
        return Notification.Builder(this, CH)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("WorkLog AI")
            .setContentText(state)
            .setOngoing(true)
            .setContentIntent(open)
            .addAction(Notification.Action.Builder(null, if (Prefs.mic(this)) "Mic OFF" else "Mic ON", action(ACT_MIC, 1)).build())
            .addAction(Notification.Action.Builder(null, if (Prefs.paused(this)) "Resume" else "Pause", action(ACT_PAUSE, 2)).build())
            .build()
    }

    // ------------------------------------------------------- speech -> text
    private fun newRecognizer(): SpeechRecognizer {
        val r = if (Build.VERSION.SDK_INT >= 33 && SpeechRecognizer.isOnDeviceRecognitionAvailable(this))
            SpeechRecognizer.createOnDeviceSpeechRecognizer(this)   // works offline, more private
        else SpeechRecognizer.createSpeechRecognizer(this)
        r.setRecognitionListener(listener)
        return r
    }

    private fun startListening() {
        if (listening) return
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            Log.w("WorkLog", "No speech recognition service on this phone (install/enable Google app)")
            return
        }
        listening = true
        listenOnce()
    }

    private fun stopListening() {
        listening = false
        h.removeCallbacksAndMessages(null)
        rec?.destroy(); rec = null
    }

    private fun listenOnce() {
        if (!listening) return
        if (rec == null) rec = newRecognizer()
        val i = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, Prefs.lang(this@MicService))
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 4000L)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 4000L)
        }
        try { rec?.startListening(i) } catch (e: Exception) { restart(3000, true) }
    }

    private fun restart(delay: Long, fresh: Boolean) {
        if (!listening) return
        if (fresh) { rec?.destroy(); rec = null }
        h.postDelayed({ listenOnce() }, delay)
    }

    private val listener = object : RecognitionListener {
        override fun onResults(b: Bundle?) {
            val text = b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
            if (!text.isNullOrBlank() && !Prefs.paused(this@MicService))
                LogWriter.write(this@MicService,
                    LogWriter.event("audio", text = text).put("lang", Prefs.lang(this@MicService)))
            restart(200, false)
        }

        override fun onError(error: Int) {
            when (error) {
                SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> restart(200, false)
                SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> stopListening()
                SpeechRecognizer.ERROR_RECOGNIZER_BUSY, SpeechRecognizer.ERROR_CLIENT -> restart(1500, true)
                else -> restart(3000, true)   // network / audio busy (e.g. during a phone call)
            }
        }

        override fun onReadyForSpeech(p: Bundle?) {}
        override fun onBeginningOfSpeech() {}
        override fun onRmsChanged(v: Float) {}
        override fun onBufferReceived(b: ByteArray?) {}
        override fun onEndOfSpeech() {}
        override fun onPartialResults(b: Bundle?) {}
        override fun onEvent(t: Int, b: Bundle?) {}
    }

    override fun onDestroy() {
        stopListening()
        running = false
        super.onDestroy()
    }
}
