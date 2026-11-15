package com.mineswordteam.lmgconnector

import android.content.ContentValues
import android.content.Context
import android.media.MediaScannerConnection
import android.net.Uri
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import java.io.Closeable
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.net.URLDecoder
import java.net.URLEncoder
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLSocket
import javax.net.ssl.TrustManager
import javax.net.ssl.X509TrustManager

/** The connection that is open now. The control screen and the share screen both send files through it. */
object Session {
    @Volatile var client: LmgClient? = null
}

private const val CHUNK = 1 shl 20

private fun enc(s: String): String = URLEncoder.encode(s, "UTF-8").replace("+", "%20")

/**
 * File channel to the computer: a second TLS connection to the same port (path /xfer), opened with the one-session key.
 * The certificate must be the same one the control connection showed. Big chunks and big socket buffers: the Wi-Fi is the limit, not this code.
 * Many files can follow each other on one connection.
 */
class Xfer(private val host: String, private val token: String, private val pinFp: String) : Closeable {
    interface Sink {
        fun open(name: String, size: Long): OutputStream
        fun done(ok: Boolean)
    }

    private var sock: SSLSocket? = null
    private lateinit var ins: InputStream
    private lateinit var out: OutputStream
    private val buf = ByteArray(CHUNK)

    fun open() {
        val trust = object : X509TrustManager {
            override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {}
            override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
                if (sha256Hex(chain[0].encoded) != pinFp) throw CertificateException("the certificate is not the one of this connection")
            }
            override fun getAcceptedIssuers(): Array<X509Certificate> = arrayOf()
        }
        val ctx = SSLContext.getInstance("TLS")
        ctx.init(null, arrayOf<TrustManager>(trust), SecureRandom())
        val raw = Socket()
        raw.receiveBufferSize = 4 shl 20
        raw.sendBufferSize = 4 shl 20
        raw.tcpNoDelay = true
        raw.connect(InetSocketAddress(host, TCP_PORT), 8000)
        val s = ctx.socketFactory.createSocket(raw, host, TCP_PORT, true) as SSLSocket
        sock = s
        s.soTimeout = 30000
        s.startHandshake()
        ins = s.inputStream
        out = s.outputStream
        out.write("GET /xfer HTTP/1.1\r\nHost: lmg\r\nX-Token: $token\r\n\r\n".toByteArray())
        out.flush()
        if (!readHead().startsWith("HTTP/1.1 200")) throw IOException("the computer refused the file channel")
    }

    private fun readHead(): String {
        val sb = StringBuilder()
        while (!sb.endsWith("\r\n\r\n")) {
            val c = ins.read()
            if (c < 0) throw IOException("closed")
            sb.append(c.toChar())
            if (sb.length > 4096) throw IOException("bad answer")
        }
        return sb.toString()
    }

    private fun readLine(): String {
        val sb = StringBuilder()
        while (true) {
            val c = ins.read()
            if (c < 0) throw IOException("closed")
            if (c == 10) return sb.toString().trimEnd('\r')
            sb.append(c.toChar())
            if (sb.length > 4096) throw IOException("bad answer")
        }
    }

    /** Sends one file; returns the name the computer saved it under. */
    fun put(src: InputStream, size: Long, name: String, progress: (Long) -> Unit): String {
        out.write("PUT $size ${enc(name)}\n".toByteArray())
        var sent = 0L
        while (sent < size) {
            val n = src.read(buf, 0, minOf(buf.size.toLong(), size - sent).toInt())
            if (n < 0) throw IOException("the file ended early")
            out.write(buf, 0, n)
            sent += n
            progress(sent)
        }
        out.flush()
        val r = readLine()
        if (!r.startsWith("OK ")) throw IOException(r)
        return URLDecoder.decode(r.substring(3), "UTF-8")
    }

    /** Fetches a file the computer offered. */
    fun get(id: String, sink: Sink, progress: (Long, Long) -> Unit): String {
        out.write("GET $id\n".toByteArray())
        out.flush()
        val r = readLine()
        if (!r.startsWith("OK ")) throw IOException("the file is not available any more")
        val p = r.split(" ")
        val size = p[1].toLong()
        val name = URLDecoder.decode(p[2], "UTF-8")
        var ok = false
        try {
            sink.open(name, size).use { o ->
                var got = 0L
                while (got < size) {
                    val n = ins.read(buf, 0, minOf(buf.size.toLong(), size - got).toInt())
                    if (n < 0) throw IOException("the connection was cut")
                    o.write(buf, 0, n)
                    got += n
                    progress(got, size)
                }
            }
            ok = true
        } finally {
            sink.done(ok)
        }
        return name
    }

    override fun close() {
        try { out.write("BYE\n".toByteArray()); out.flush() } catch (_: Exception) {}
        try { sock?.close() } catch (_: Exception) {}
    }
}

/** Saves what the computer sends into Downloads/LMG Connector. */
class DownloadSink(private val ctx: Context) : Xfer.Sink {
    private var uri: Uri? = null
    private var file: File? = null

    @android.annotation.TargetApi(29)
    private fun openMediaStore(name: String): OutputStream {
        val v = ContentValues()
        v.put(MediaStore.MediaColumns.DISPLAY_NAME, name)
        val mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substringAfterLast('.', "").lowercase())
        if (mime != null) v.put(MediaStore.MediaColumns.MIME_TYPE, mime)
        v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/LMG Connector")
        v.put(MediaStore.MediaColumns.IS_PENDING, 1)
        val u = ctx.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: throw IOException("cannot create the file")
        uri = u
        return ctx.contentResolver.openOutputStream(u) ?: throw IOException("cannot write the file")
    }

    override fun open(name: String, size: Long): OutputStream {
        val safe = name.replace(Regex("[\\\\/:*?\"<>|\\u0000-\\u001f]"), "_").trim().ifEmpty { "file" }
        if (Build.VERSION.SDK_INT >= 29) return openMediaStore(safe)
        @Suppress("DEPRECATION")
        val dir = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "LMG Connector")
        dir.mkdirs()
        val base = safe.substringBeforeLast('.')
        val ext = if (safe.contains('.')) "." + safe.substringAfterLast('.') else ""
        var f = File(dir, safe)
        var n = 1
        while (f.exists()) { n++; f = File(dir, "$base ($n)$ext") }
        file = f
        return FileOutputStream(f)
    }

    @android.annotation.TargetApi(29)
    private fun finishMediaStore(u: Uri, ok: Boolean) {
        if (ok) {
            val v = ContentValues()
            v.put(MediaStore.MediaColumns.IS_PENDING, 0)
            ctx.contentResolver.update(u, v, null, null)
        } else {
            ctx.contentResolver.delete(u, null, null)
        }
    }

    override fun done(ok: Boolean) {
        val u = uri
        val f = file
        if (u != null) finishMediaStore(u, ok)
        else if (f != null) { if (ok) MediaScannerConnection.scanFile(ctx, arrayOf(f.absolutePath), null, null) else f.delete() }
    }
}

object Transfers {
    private class Item(val uri: Uri, val name: String, val size: Long)

    private fun describe(ctx: Context, uri: Uri): Item {
        var name = ""
        var size = -1L
        try {
            ctx.contentResolver.query(uri, null, null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    val ni = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (ni >= 0 && !c.isNull(ni)) name = c.getString(ni)
                    val si = c.getColumnIndex(OpenableColumns.SIZE)
                    if (si >= 0 && !c.isNull(si)) size = c.getLong(si)
                }
            }
        } catch (_: Exception) {}
        if (name.isEmpty()) name = uri.lastPathSegment?.substringAfterLast('/') ?: "file"
        return Item(uri, name, size)
    }

    /** Keeps the Wi-Fi in its fastest mode while files move (no power saving between packets). */
    private fun fastWifi(ctx: Context): WifiManager.WifiLock? = try {
        val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        @Suppress("DEPRECATION")
        val mode = if (Build.VERSION.SDK_INT >= 29) WifiManager.WIFI_MODE_FULL_LOW_LATENCY else WifiManager.WIFI_MODE_FULL_HIGH_PERF
        val l = wm.createWifiLock(mode, "lmg-transfer")
        l.setReferenceCounted(false)
        l.acquire()
        l
    } catch (_: Exception) { null }

    /**
     * Sends files to the computer. Blocking: call it from a worker thread.
     * progress(index, count, bytes of this file, size of this file, name) is called a few times a second. Returns how many files arrived.
     */
    fun send(ctx: Context, client: LmgClient, uris: List<Uri>, progress: (Int, Int, Long, Long, String) -> Unit): Int {
        val lock = fastWifi(ctx)
        var sent = 0
        try {
            Xfer(client.host, client.xtoken, client.fingerprint).use { x ->
                x.open()
                for ((i, u) in uris.withIndex()) {
                    val item = describe(ctx, u)
                    var size = item.size
                    var tmp: File? = null
                    try {
                        val input: InputStream
                        if (size < 0) {
                            // the size is unknown (some apps hand over a stream): copy to a cache file first, the computer needs the size
                            val t = File.createTempFile("send", ".tmp", ctx.cacheDir)
                            tmp = t
                            ctx.contentResolver.openInputStream(u)?.use { s -> FileOutputStream(t).use { o -> s.copyTo(o, CHUNK) } }
                            size = t.length()
                            input = t.inputStream()
                        } else {
                            input = ctx.contentResolver.openInputStream(u) ?: throw IOException("cannot open the file")
                        }
                        var last = 0L
                        input.use { src ->
                            x.put(src, size, item.name) { done ->
                                val now = System.currentTimeMillis()
                                if (now - last > 250 || done == size) {
                                    last = now
                                    progress(i, uris.size, done, size, item.name)
                                }
                            }
                        }
                        sent++
                    } finally {
                        tmp?.delete()
                    }
                }
            }
        } finally {
            try { lock?.release() } catch (_: Exception) {}
        }
        return sent
    }

    /** Fetches one file the computer offered into Downloads/LMG Connector. Blocking. Returns the name. */
    fun receive(ctx: Context, client: LmgClient, id: String, progress: (Long, Long) -> Unit): String {
        val lock = fastWifi(ctx)
        try {
            Xfer(client.host, client.xtoken, client.fingerprint).use { x ->
                x.open()
                var last = 0L
                return x.get(id, DownloadSink(ctx)) { done, size ->
                    val now = System.currentTimeMillis()
                    if (now - last > 250 || done == size) {
                        last = now
                        progress(done, size)
                    }
                }
            }
        } finally {
            try { lock?.release() } catch (_: Exception) {}
        }
    }
}
