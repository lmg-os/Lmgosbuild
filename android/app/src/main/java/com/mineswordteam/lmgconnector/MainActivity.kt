package com.mineswordteam.lmgconnector

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.text.InputFilter
import android.text.InputType
import android.view.Gravity
import android.view.ViewGroup
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    override fun attachBaseContext(base: android.content.Context) { super.attachBaseContext(Lang.wrap(base)) }

    private lateinit var list: LinearLayout
    private lateinit var ip: EditText
    private lateinit var code: EditText
    private lateinit var status: TextView
    private lateinit var searchBtn: android.widget.Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Lang.get(this).isEmpty()) { Lang.ask(this, false) { recreate() }; return }       // first start: ask the language once
        val root = LinearLayout(this)
        root.orientation = LinearLayout.VERTICAL
        root.setBackgroundColor(DARK)
        root.setPadding(dp(20), dp(20), dp(20), dp(20))
        root.gravity = Gravity.CENTER_HORIZONTAL

        val logo = ImageView(this)
        logo.setImageResource(R.mipmap.ic_launcher)
        root.addView(logo, LinearLayout.LayoutParams(dp(96), dp(96)))

        val title = TextView(this)
        title.text = getString(R.string.app_name)
        title.setTextColor(NEON)
        title.textSize = 26f
        title.typeface = Typeface.DEFAULT_BOLD
        title.gravity = Gravity.CENTER
        root.addView(title)

        val tag = TextView(this)
        tag.text = getString(R.string.tagline)
        tag.setTextColor(Color.parseColor("#9FB4D8"))
        tag.gravity = Gravity.CENTER
        tag.setPadding(0, dp(4), 0, dp(16))
        root.addView(tag)

        searchBtn = neonButton(getString(R.string.search))
        searchBtn.setOnClickListener { search() }
        root.addView(searchBtn, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        list = LinearLayout(this)
        list.orientation = LinearLayout.VERTICAL
        root.addView(list, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        ip = field(getString(R.string.ip_hint), InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI)
        ip.setText(getSharedPreferences("lmg", MODE_PRIVATE).getString("ip", ""))
        code = field(getString(R.string.code_hint), InputType.TYPE_CLASS_NUMBER)
        code.filters = arrayOf(InputFilter.LengthFilter(7))
        code.textSize = 24f
        code.gravity = Gravity.CENTER
        root.addView(ip)
        root.addView(code)

        val go = neonButton(getString(R.string.connect), true)
        go.setOnClickListener { connect() }
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.topMargin = dp(12)
        root.addView(go, lp)

        status = TextView(this)
        status.setTextColor(Color.parseColor("#FF8A80"))
        status.setPadding(0, dp(12), 0, 0)
        status.gravity = Gravity.CENTER
        root.addView(status)

        val help = TextView(this)
        help.text = getString(R.string.help)
        help.setTextColor(Color.parseColor("#9FB4D8"))
        help.setPadding(0, dp(16), 0, 0)
        help.gravity = Gravity.CENTER
        root.addView(help)

        val langBtn = TextView(this)
        langBtn.text = "Language / زبان"
        langBtn.setTextColor(NEON)
        langBtn.setPadding(0, dp(18), 0, dp(6))
        langBtn.gravity = Gravity.CENTER
        langBtn.setOnClickListener { Lang.ask(this, true) { recreate() } }
        root.addView(langBtn)

        val scroll = ScrollView(this)
        scroll.setBackgroundColor(DARK)
        scroll.isFillViewport = true
        scroll.addView(root)
        scroll.keepInsideSystemBars()
        setContentView(scroll)
    }

    private fun field(hint: String, type: Int): EditText {
        val e = EditText(this)
        e.hint = hint
        e.inputType = type
        e.setTextColor(Color.WHITE)
        e.setHintTextColor(Color.parseColor("#5C6E92"))
        e.setSingleLine(true)
        val lp = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
        lp.topMargin = dp(8)
        e.layoutParams = lp
        return e
    }

    override fun onResume() {
        super.onResume()
        if (!::status.isInitialized) return        // the language question is still open
        val e = Last.error
        if (e != null) {
            Last.error = null
            status.text = when (e) {
                "code" -> getString(R.string.err_code)
                "locked" -> getString(R.string.err_locked)
                "lost" -> getString(R.string.err_lost)
                else -> getString(R.string.err_connect)
            }
        }
    }

    private fun search() {
        list.removeAllViews()
        status.text = ""
        searchBtn.isEnabled = false
        searchBtn.text = getString(R.string.searching)
        Thread {
            var n = 0
            Discovery.scan { f ->
                n++
                runOnUiThread {
                    val b = neonButton("${f.name}   (${f.ip})")
                    b.setOnClickListener { ip.setText(f.ip); code.requestFocus() }
                    list.addView(b)
                }
            }
            runOnUiThread {
                searchBtn.isEnabled = true
                searchBtn.text = getString(R.string.search)
                if (n == 0) status.text = getString(R.string.none_found)
            }
        }.start()
    }

    private fun connect() {
        val host = ip.text.toString().trim()
        val c = code.text.toString().filter { it.isDigit() }
        if (host.isEmpty() || c.length != 6) {
            Toast.makeText(this, getString(R.string.need_both), Toast.LENGTH_SHORT).show()
            return
        }
        getSharedPreferences("lmg", MODE_PRIVATE).edit().putString("ip", host).apply()
        status.text = ""
        startActivity(Intent(this, ControlActivity::class.java).putExtra("host", host).putExtra("code", c))
    }
}
