package com.mineswordteam.lmgconnector

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import org.json.JSONObject
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.NetworkInterface
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.X509Certificate
import java.util.concurrent.TimeUnit
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManager
import javax.net.ssl.X509TrustManager

const val TCP_PORT = 47111
const val UDP_PORT = 47110

fun sha256Hex(b: ByteArray): String =
    MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

fun hmacHex(key: String, msg: String): String {
    val m = Mac.getInstance("HmacSHA256")
    m.init(SecretKeySpec(key.toByteArray(Charsets.UTF_8), "HmacSHA256"))
    return m.doFinal(msg.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) }
}

/** Last problem, handed from the remote screen back to the first screen. */
object Last {
    @Volatile var error: String? = null
}

/**
 * Connection to the LMG Connector server on the computer.
 * The certificate of the computer is self-signed, so it is not checked by a chain. Instead the pairing code is mixed with the
 * certificate fingerprint and a random value from the server (HMAC-SHA256): someone in the middle who does not know the code cannot answer.
 */
class LmgClient(val host: String, private val code: String, private val cb: Callback) {
    interface Callback {
        fun onReady(w: Int, h: Int, name: String)
        fun onFrame(jpeg: ByteArray)
        fun onAudio(pcm: ByteArray, offset: Int, length: Int)
        fun onFail(reason: String)   // "code", "locked", "connect", "lost"
        fun onOffer(id: String, name: String, size: Long) {}   // the computer wants to send a file
        fun onClip(text: String) {}                              // the computer sent a text
    }

    @Volatile private var fp = ""
    /** SHA-256 of the computer's certificate, as seen in this connection; the file channel must show the same one. */
    val fingerprint: String get() = fp
    /** One-session key for the file channel, given by the computer after the code was accepted. */
    @Volatile var xtoken = ""
        private set
    @Volatile private var socket: WebSocket? = null
    @Volatile private var closing = false
    @Volatile var ready = false
        private set

    private val trust = object : X509TrustManager {
        override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {}
        override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
            fp = sha256Hex(chain[0].encoded)
        }
        override fun getAcceptedIssuers(): Array<X509Certificate> = arrayOf()
    }

    fun connect() {
        val ctx = SSLContext.getInstance("TLS")
        ctx.init(null, arrayOf<TrustManager>(trust), SecureRandom())
        val http = OkHttpClient.Builder()
            .sslSocketFactory(ctx.socketFactory, trust)
            .hostnameVerifier { _, _ -> true }
            .connectTimeout(8, TimeUnit.SECONDS)
            .readTimeout(0, TimeUnit.MILLISECONDS)
            .pingInterval(10, TimeUnit.SECONDS)
            .build()
        val req = Request.Builder().url("https://$host:$TCP_PORT/ws").build()
        socket = http.newWebSocket(req, object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                try {
                    val m = JSONObject(text)
                    when (m.optString("t")) {
                        "hello" -> {
                            val mac = hmacHex(code, m.getString("nonce") + fp)
                            webSocket.send(JSONObject().put("t", "auth").put("mac", mac).toString())
                        }
                        "ok" -> {
                            xtoken = m.optString("xtoken")
                            ready = true
                            cb.onReady(m.optInt("w", 1280), m.optInt("h", 720), m.optString("name"))
                        }
                        "offer" -> cb.onOffer(m.optString("id"), m.optString("name"), m.optLong("size", -1))
                        "clip" -> cb.onClip(m.optString("s"))
                        "fail" -> {
                            closing = true
                            cb.onFail(if (m.optString("why") == "locked") "locked" else "code")
                            webSocket.close(1000, null)
                        }
                    }
                } catch (e: Exception) {
                    // ignore a malformed message
                }
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
                if (!ready) return
                val b = bytes.toByteArray()
                if (b.size > 1 && b[0] == 0x41.toByte()) cb.onAudio(b, 1, b.size - 1) else cb.onFrame(b)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                if (!closing) {
                    closing = true
                    cb.onFail(if (ready) "lost" else "connect")
                }
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                if (!closing) {
                    closing = true
                    cb.onFail("lost")
                }
            }
        })
    }

    fun send(o: JSONObject) {
        if (ready) socket?.send(o.toString())
    }

    fun close() {
        closing = true
        socket?.close(1000, null)
    }

    // ---- what the phone can ask the computer to do
    fun move(dx: Float, dy: Float) = send(JSONObject().put("t", "move").put("dx", dx.toDouble()).put("dy", dy.toDouble()))
    fun abs(x: Float, y: Float) = send(JSONObject().put("t", "abs").put("x", x.toDouble()).put("y", y.toDouble()))
    fun click(b: Int) = send(JSONObject().put("t", "click").put("b", b))
    fun down(b: Int) = send(JSONObject().put("t", "down").put("b", b))
    fun up(b: Int) = send(JSONObject().put("t", "up").put("b", b))
    fun scroll(n: Int) = send(JSONObject().put("t", "scroll").put("n", n))
    fun audio(on: Boolean) = send(JSONObject().put("t", "audio").put("on", on))
    fun text(s: String) = send(JSONObject().put("t", "text").put("s", s))
    fun clip(s: String) = send(JSONObject().put("t", "clip").put("s", s))
    fun key(k: String, mods: List<String> = emptyList()) {
        val o = JSONObject().put("t", "key").put("k", k)
        if (mods.isNotEmpty()) o.put("m", org.json.JSONArray(mods))
        send(o)
    }
    fun quality(w: Int, fps: Int, q: Int) = send(JSONObject().put("t", "quality").put("w", w).put("fps", fps).put("q", q))
}

data class Found(val name: String, val ip: String)

object Discovery {
    /** Broadcasts a question on every network of the phone (Wi-Fi, hotspot) and collects the answers. Blocking: call from a thread. */
    fun scan(onFound: (Found) -> Unit) {
        val seen = HashSet<String>()
        var sock: DatagramSocket? = null
        try {
            sock = DatagramSocket()
            sock.broadcast = true
            sock.soTimeout = 300
            val msg = "LMGCONNECTOR?".toByteArray()
            val targets = HashSet<InetAddress>()
            targets.add(InetAddress.getByName("255.255.255.255"))
            val ifs = NetworkInterface.getNetworkInterfaces()
            while (ifs != null && ifs.hasMoreElements()) {
                val ni = ifs.nextElement()
                if (!ni.isUp || ni.isLoopback) continue
                for (ia in ni.interfaceAddresses) ia.broadcast?.let { targets.add(it) }
            }
            for (round in 0 until 3) {
                for (t in targets) {
                    try { sock.send(DatagramPacket(msg, msg.size, t, UDP_PORT)) } catch (_: Exception) {}
                }
                val end = System.currentTimeMillis() + 900
                while (System.currentTimeMillis() < end) {
                    val buf = ByteArray(512)
                    val p = DatagramPacket(buf, buf.size)
                    try { sock.receive(p) } catch (_: Exception) { continue }
                    val ip = p.address.hostAddress ?: continue
                    if (!seen.add(ip)) continue
                    val name = try { JSONObject(String(p.data, 0, p.length)).optString("name", ip) } catch (_: Exception) { ip }
                    onFound(Found(name, ip))
                }
            }
        } catch (_: Exception) {
        } finally {
            sock?.close()
        }
    }
}
