package com.mohammed.worklog

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.DocumentsContract.Document
import android.util.Log
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors

/**
 * Appends text events as JSON lines to  <chosen folder>/logs/<device>/<YYYY-MM-DD>.jsonl
 * - exactly the same format the PC recorder writes, so the nightly report merges all devices.
 * Text only: nothing else is ever written.
 */
object LogWriter {
    private val io = Executors.newSingleThreadExecutor()
    private val tsFmt = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US)
    private var cachedKey = ""
    private var cachedFile: Uri? = null

    fun event(type: String, app: String = "", title: String = "", text: String = "") =
        JSONObject().apply {
            put("type", type)
            if (app.isNotEmpty()) put("app", app)
            if (title.isNotEmpty()) put("title", title)
            if (text.isNotEmpty()) put("text", text)
        }

    fun write(ctx: Context, ev: JSONObject) {
        val c = ctx.applicationContext
        val ts = synchronized(tsFmt) { tsFmt.format(Date()) }
        io.execute {
            try {
                val tree = Prefs.folder(c) ?: return@execute
                val device = Prefs.device(c)
                val day = ts.substring(0, 10)
                val line = JSONObject().put("ts", ts).put("device", device)
                ev.keys().forEach { k -> line.put(k, ev.get(k)) }
                val file = fileFor(c, tree, device, day)
                c.contentResolver.openOutputStream(file, "wa")!!.use {
                    it.write((line.toString() + "\n").toByteArray(Charsets.UTF_8))
                }
            } catch (e: Exception) {
                cachedFile = null
                Log.w("WorkLog", "write failed", e)
            }
        }
    }

    private fun fileFor(c: Context, tree: Uri, device: String, day: String): Uri {
        val key = "$tree|$device|$day"
        cachedFile?.let { if (key == cachedKey) return it }
        val root = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        val logs = findOrCreate(c, tree, root, "logs", true)
        val dev = findOrCreate(c, tree, logs, device, true)
        val f = findOrCreate(c, tree, dev, "$day.jsonl", false)
        cachedKey = key; cachedFile = f
        return f
    }

    private fun findOrCreate(c: Context, tree: Uri, parent: Uri, name: String, dir: Boolean): Uri {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getDocumentId(parent))
        c.contentResolver.query(
            children, arrayOf(Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME), null, null, null
        )?.use { cur ->
            while (cur.moveToNext()) {
                if (cur.getString(1) == name) return DocumentsContract.buildDocumentUriUsingTree(tree, cur.getString(0))
            }
        }
        val mime = if (dir) Document.MIME_TYPE_DIR else "application/octet-stream"
        return DocumentsContract.createDocument(c.contentResolver, parent, mime, name)
            ?: error("cannot create $name")
    }
}
