package com.mineswordteam.lmgconnector

import android.app.Activity
import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.widget.Toast
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.media.AudioManager
import android.net.wifi.WifiManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.TextView

class ControlActivity : Activity(), LmgClient.Callback {
    override fun attachBaseContext(base: android.content.Context) { super.attachBaseContext(Lang.wrap(base)) }

    private lateinit var screen: ScreenView
    private lateinit var overlay: TextView
    private lateinit var catcher: KeyCatcher
    private lateinit var modeBtn: Button
    private lateinit var qualityBtn: Button
    private var client: LmgClient? = null
    private val player = AudioPlayer()
    private var soundOn = true
    private lateinit var soundBtn: Button
    private var finished = false
    private var host = ""
    private var code = ""
    private var retries = 0
    private val ui = Handler(Looper.getMainLooper())
    private var wifiLock: WifiManager.WifiLock? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private val mods = LinkedHashSet<String>()
    private val modButtons = HashMap<String, Button>()
    private var q = 1
    private lateinit var progress: TextView
    private val PICK = 71
    private val presets = listOf(Triple(640, 8, 10), Triple(960, 12, 6), Triple(1280, 15, 4), Triple(1600, 20, 3))
    private val qNames = listOf(R.string.q_low, R.string.q_mid, R.string.q_high, R.string.q_max)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        volumeControlStream = AudioManager.STREAM_MUSIC

        screen = ScreenView(this)
        overlay = TextView(this)
        overlay.text = getString(R.string.connecting)
        overlay.setTextColor(NEON)
        overlay.textSize = 20f
        overlay.gravity = Gravity.CENTER
        catcher = KeyCatcher(this, { sendText(it) }, { sendKey(it) })

        val stage = FrameLayout(this)
        stage.addView(screen, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        stage.addView(overlay, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        stage.addView(catcher, FrameLayout.LayoutParams(dp(2), dp(2)))

        val bar = LinearLayout(this)
        bar.orientation = LinearLayout.HORIZONTAL
        bar.setPadding(dp(6), dp(4), dp(6), dp(4))
        add(bar, getString(R.string.kb)) { toggleKeyboard() }
        modeBtn = add(bar, getString(R.string.mode_pad)) { toggleMode() }
        soundBtn = add(bar, getString(R.string.sound)) { toggleSound() }
        style(soundBtn, soundOn)
        add(bar, getString(R.string.send_files)) { pickFiles() }
        add(bar, getString(R.string.send_text)) { sendClipboard() }
        add(bar, getString(R.string.right_click)) { client?.click(3) }
        add(bar, "Esc") { sendKey("Escape") }
        add(bar, "Tab") { sendKey("Tab") }
        mod(bar, "Ctrl", "ctrl")
        mod(bar, "Alt", "alt")
        mod(bar, "Super", "super")
        add(bar, "Shift") { toggleMod("shift") }.also { modButtons["shift"] = it }
        add(bar, "←") { sendKey("Left") }
        add(bar, "↑") { sendKey("Up") }
        add(bar, "↓") { sendKey("Down") }
        add(bar, "→") { sendKey("Right") }
        add(bar, "Del") { sendKey("Delete") }
        add(bar, "Enter") { sendKey("Return") }
        qualityBtn = add(bar, getString(R.string.quality) + ": " + getString(qNames[q])) { cycleQuality() }
        add(bar, getString(R.string.disconnect)) { finish() }
        val scroll = HorizontalScrollView(this)
        scroll.isHorizontalScrollBarEnabled = false
        scroll.setBackgroundColor(PANEL)
        scroll.addView(bar)

        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setBackgroundColor(DARK)
        root.addView(stage, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        progress = TextView(this)
        progress.setTextColor(NEON)
        progress.textSize = 13f
        progress.setPadding(dp(10), dp(4), dp(10), dp(4))
        progress.setBackgroundColor(PANEL)
        progress.visibility = View.GONE
        root.addView(progress, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.keepInsideSystemBars()
        setContentView(root)

        host = intent.getStringExtra("host") ?: ""
        code = intent.getStringExtra("code") ?: ""
        // keep the Wi-Fi radio and the CPU awake while this screen exists: leaving the app for a moment (file picker, another app) must not drop the link
        try {
            wifiLock = (applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager).createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "lmg:link").also { it.setReferenceCounted(false); it.acquire() }
            wakeLock = (getSystemService(Context.POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "lmg:link").also { it.setReferenceCounted(false); it.acquire(6 * 60 * 60 * 1000L) }
        } catch (_: Exception) {}
        startClient()
        if (Build.VERSION.SDK_INT < 29 && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.WRITE_EXTERNAL_STORAGE), 72)
    }

    private fun startClient() {
        client = LmgClient(host, code, this)
        screen.client = client
        Session.client = client
        client?.connect()
    }

    private fun add(bar: LinearLayout, label: String, onClick: () -> Unit): Button {
        val b = neonButton(label)
        b.textSize = 13f
        b.setPadding(dp(10), 0, dp(10), 0)
        b.setOnClickListener { onClick() }
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(44))
        lp.marginEnd = dp(6)
        bar.addView(b, lp)
        return b
    }

    private fun mod(bar: LinearLayout, label: String, name: String) {
        modButtons[name] = add(bar, label) { toggleMod(name) }
    }

    private fun style(b: Button, on: Boolean) {
        val bg = GradientDrawable()
        bg.cornerRadius = dp(12).toFloat()
        bg.setColor(if (on) NEON else PANEL)
        bg.setStroke(dp(1), NEON)
        b.background = bg
        b.setTextColor(if (on) DARK else NEON)
    }

    private fun toggleMod(name: String) {
        if (!mods.add(name)) mods.remove(name)
        refreshMods()
    }

    private fun refreshMods() {
        for ((n, b) in modButtons) style(b, n in mods)
    }

    private fun sendKey(k: String) {
        client?.key(k, mods.toList())
        if (mods.isNotEmpty()) { mods.clear(); refreshMods() }
    }

    private fun sendText(s: String) {
        val c = client ?: return
        if (mods.isNotEmpty() && s.length == 1 && s[0].code < 128 && s[0].isLetterOrDigit()) {
            c.key(s.lowercase(), mods.toList())
            mods.clear(); refreshMods()
        } else {
            c.text(s)
        }
    }

    private fun toggleKeyboard() {
        val imm = getSystemService(Context.INPUT_METHOD_SERVICE) as InputMethodManager
        if (catcher.hasFocus() && imm.isActive(catcher)) {
            imm.hideSoftInputFromWindow(catcher.windowToken, 0)
            catcher.clearFocus()
        } else {
            catcher.requestFocus()
            imm.showSoftInput(catcher, InputMethodManager.SHOW_FORCED)
        }
    }

    private fun toggleMode() {
        screen.direct = !screen.direct
        modeBtn.text = getString(if (screen.direct) R.string.mode_direct else R.string.mode_pad)
    }

    private fun toggleSound() {
        soundOn = !soundOn
        style(soundBtn, soundOn)
        client?.audio(soundOn)
        if (soundOn) player.start() else player.stop()
    }

    private fun cycleQuality() {
        q = (q + 1) % presets.size
        val p = presets[q]
        client?.quality(p.first, p.second, p.third)
        qualityBtn.text = getString(R.string.quality) + ": " + getString(qNames[q])
    }

    // ---- files and text
    private fun say(msg: String) = runOnUiThread { Toast.makeText(this, msg, Toast.LENGTH_LONG).show() }

    private fun showProgress(t: String?) = runOnUiThread {
        if (t == null) progress.visibility = View.GONE else { progress.text = t; progress.visibility = View.VISIBLE }
    }

    private fun pickFiles() {
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT)
        i.addCategory(Intent.CATEGORY_OPENABLE)
        i.type = "*/*"
        i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        @Suppress("DEPRECATION")
        startActivityForResult(i, PICK)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK || resultCode != RESULT_OK || data == null) return
        val uris = ArrayList<Uri>()
        val cd = data.clipData
        if (cd != null) for (k in 0 until cd.itemCount) uris.add(cd.getItemAt(k).uri) else data.data?.let { uris.add(it) }
        sendUris(uris)
    }

    private fun sendUris(uris: List<Uri>) {
        if (uris.isEmpty()) return
        Thread {
            try {
                // the link may be re-opening (the app was away while the picker was open): wait for it
                var waited = 0
                while (client?.ready != true && waited < 150 && !finished) { Thread.sleep(100); waited++ }
                val c = client ?: return@Thread
                val n = Transfers.send(this, c, uris) { i, cnt, done, size, name ->
                    showProgress(getString(R.string.xfer_progress, name, i + 1, cnt, if (size > 0) (done * 100 / size).toInt() else 100))
                }
                showProgress(null)
                say(getString(R.string.sent_n, n))
            } catch (e: Exception) {
                showProgress(null)
                say(getString(R.string.xfer_failed, e.message ?: e.javaClass.simpleName))
            }
        }.start()
    }

    private fun sendClipboard() {
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val t = cm.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(this)?.toString() ?: ""
        if (t.isEmpty()) { say(getString(R.string.clip_empty)); return }
        client?.clip(t)
        say(getString(R.string.clip_sent))
    }

    override fun onOffer(id: String, name: String, size: Long) {
        val c = client ?: return
        Thread {
            try {
                val got = Transfers.receive(this, c, id) { done, total ->
                    showProgress(getString(R.string.xfer_progress, name, 1, 1, if (total > 0) (done * 100 / total).toInt() else 100))
                }
                showProgress(null)
                say(getString(R.string.got_file, got))
            } catch (e: Exception) {
                showProgress(null)
                say(getString(R.string.xfer_failed, e.message ?: e.javaClass.simpleName))
            }
        }.start()
    }

    override fun onClip(text: String) {
        runOnUiThread {
            val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
            cm.setPrimaryClip(ClipData.newPlainText("LMG", text))
            Toast.makeText(this, getString(R.string.clip_got), Toast.LENGTH_SHORT).show()
        }
    }

    // ---- connection callbacks (called on a network thread)
    override fun onReady(w: Int, h: Int, name: String) {
        runOnUiThread {
            screen.remoteW = w
            screen.remoteH = h
            retries = 0
            overlay.visibility = View.GONE
            val p = presets[q]
            client?.quality(p.first, p.second, p.third)
            if (soundOn) {
                player.start()
                client?.audio(true)
            }
        }
    }

    override fun onAudio(pcm: ByteArray, offset: Int, length: Int) {
        player.push(pcm, offset, length)
    }

    override fun onFrame(jpeg: ByteArray) {
        val b = BitmapFactory.decodeByteArray(jpeg, 0, jpeg.size) ?: return
        screen.setFrame(b)
    }

    override fun onFail(reason: String) {
        runOnUiThread {
            if (finished) return@runOnUiThread
            // a lost link (the phone slept, the app was away for a moment, Wi-Fi hiccup) is re-opened by itself with the same code;
            // only a wrong code / a locked computer ends the screen at once
            if (reason != "code" && reason != "locked" && retries < 90) {
                retries++
                overlay.text = getString(R.string.reconnecting)
                overlay.visibility = View.VISIBLE
                try { client?.close() } catch (_: Exception) {}
                ui.postDelayed({ if (!finished) startClient() }, if (retries < 5) 800L else 2000L)
                return@runOnUiThread
            }
            Last.error = reason
            finish()
        }
    }

    override fun onDestroy() {
        finished = true
        ui.removeCallbacksAndMessages(null)
        try { wifiLock?.release() } catch (_: Exception) {}
        try { wakeLock?.release() } catch (_: Exception) {}
        if (Session.client === client) Session.client = null
        client?.close()
        player.stop()
        super.onDestroy()
    }
}
