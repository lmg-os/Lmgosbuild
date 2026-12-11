package com.mineswordteam.lmgconnector

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

/** "Share" target: pick LMG Connector in any app's share sheet and the photo, file or text goes to the computer. */
class ShareActivity : Activity() {
    override fun attachBaseContext(base: android.content.Context) { super.attachBaseContext(Lang.wrap(base)) }

    private lateinit var status: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        status = TextView(this)
        status.setTextColor(NEON)
        status.textSize = 18f
        status.gravity = Gravity.CENTER
        status.setPadding(dp(24), dp(24), dp(24), dp(24))
        val root = LinearLayout(this)
        root.setBackgroundColor(DARK)
        root.gravity = Gravity.CENTER
        root.addView(status)
        root.keepInsideSystemBars()
        setContentView(root)

        val c = Session.client
        if (c == null || c.xtoken.isEmpty()) {
            Toast.makeText(this, getString(R.string.share_need_connection), Toast.LENGTH_LONG).show()
            finish()
            return
        }
        val uris = ArrayList<Uri>()
        @Suppress("DEPRECATION")
        when (intent.action) {
            Intent.ACTION_SEND -> {
                val u: Uri? = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java) else intent.getParcelableExtra(Intent.EXTRA_STREAM)
                if (u != null) uris.add(u)
                else {
                    val t = intent.getStringExtra(Intent.EXTRA_TEXT)
                    if (!t.isNullOrEmpty()) {
                        c.clip(t)
                        Toast.makeText(this, getString(R.string.clip_sent), Toast.LENGTH_SHORT).show()
                        finish()
                        return
                    }
                }
            }
            Intent.ACTION_SEND_MULTIPLE -> {
                val l: ArrayList<Uri>? = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri::class.java) else intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM)
                if (l != null) uris.addAll(l)
            }
        }
        if (uris.isEmpty()) { finish(); return }
        status.text = getString(R.string.send_files)
        Thread {
            try {
                val n = Transfers.send(this, c, uris) { i, cnt, done, size, name ->
                    runOnUiThread { status.text = getString(R.string.xfer_progress, name, i + 1, cnt, if (size > 0) (done * 100 / size).toInt() else 100) }
                }
                runOnUiThread { Toast.makeText(this, getString(R.string.sent_n, n), Toast.LENGTH_LONG).show(); finish() }
            } catch (e: Exception) {
                runOnUiThread { Toast.makeText(this, getString(R.string.xfer_failed, e.message ?: e.javaClass.simpleName), Toast.LENGTH_LONG).show(); finish() }
            }
        }.start()
    }
}
