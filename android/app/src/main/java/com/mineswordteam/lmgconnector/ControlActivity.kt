package com.mineswordteam.lmgconnector

import android.app.Activity
import android.content.Context
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.media.AudioManager
import android.os.Bundle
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
    private val mods = LinkedHashSet<String>()
    private val modButtons = HashMap<String, Button>()
    private var q = 1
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
        root.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        root.keepInsideSystemBars()
        setContentView(root)

        val host = intent.getStringExtra("host") ?: ""
        val code = intent.getStringExtra("code") ?: ""
        client = LmgClient(host, code, this)
        screen.client = client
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

    // ---- connection callbacks (called on a network thread)
    override fun onReady(w: Int, h: Int, name: String) {
        runOnUiThread {
            screen.remoteW = w
            screen.remoteH = h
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
            if (!finished) {
                Last.error = reason
                finish()
            }
        }
    }

    override fun onDestroy() {
        finished = true
        client?.close()
        player.stop()
        super.onDestroy()
    }
}
