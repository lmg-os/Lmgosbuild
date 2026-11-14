package com.mineswordteam.lmgconnector

import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.view.View
import android.view.WindowInsets
import android.widget.Button

val NEON = Color.parseColor("#00E5FF")
val DARK = Color.parseColor("#070B16")
val PANEL = Color.parseColor("#101A33")

fun Context.dp(v: Int): Int = (v * resources.displayMetrics.density + 0.5f).toInt()

/** Pads a view by the status bar, navigation bar and keyboard (Android 15 draws apps edge to edge). */
fun View.keepInsideSystemBars(base: Int = 0) {
    setOnApplyWindowInsetsListener { v, insets ->
        val l: Int
        val t: Int
        val r: Int
        val b: Int
        if (Build.VERSION.SDK_INT >= 30) {
            val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            val ime = insets.getInsets(WindowInsets.Type.ime())
            l = bars.left; t = bars.top; r = bars.right; b = maxOf(bars.bottom, ime.bottom)
        } else {
            @Suppress("DEPRECATION")
            l = insets.systemWindowInsetLeft
            @Suppress("DEPRECATION")
            t = insets.systemWindowInsetTop
            @Suppress("DEPRECATION")
            r = insets.systemWindowInsetRight
            @Suppress("DEPRECATION")
            b = insets.systemWindowInsetBottom
        }
        v.setPadding(base + l, base + t, base + r, base + b)
        insets
    }
}

fun Context.neonButton(text: String, filled: Boolean = false): Button {
    val b = Button(this)
    b.text = text
    b.isAllCaps = false
    b.setTextColor(if (filled) DARK else NEON)
    val bg = GradientDrawable()
    bg.cornerRadius = dp(12).toFloat()
    bg.setColor(if (filled) NEON else PANEL)
    bg.setStroke(dp(1), NEON)
    b.background = bg
    b.minimumHeight = dp(44)
    b.minHeight = dp(44)
    return b
}
