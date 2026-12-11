package com.mineswordteam.lmgconnector

import android.app.AlertDialog
import android.content.Context
import android.content.res.Configuration
import java.util.Locale

/** The language of the app: asked once on the first start ("en" / "fa"), kept in the preferences, changeable from the first screen. */
object Lang {
    private const val KEY = "lang"

    fun get(ctx: Context): String = ctx.getSharedPreferences("lmg", Context.MODE_PRIVATE).getString(KEY, "") ?: ""

    fun set(ctx: Context, lang: String) {
        ctx.getSharedPreferences("lmg", Context.MODE_PRIVATE).edit().putString(KEY, lang).apply()
    }

    /** Context that uses the chosen language (the system one until the person has chosen). Use in attachBaseContext. */
    fun wrap(base: Context): Context {
        val l = get(base)
        if (l.isEmpty()) return base
        val loc = Locale(l)
        Locale.setDefault(loc)
        val c = Configuration(base.resources.configuration)
        c.setLocale(loc)
        c.setLayoutDirection(loc)
        return base.createConfigurationContext(c)
    }

    /** The one-time (or later, on request) language question. [done] runs after a choice was saved. */
    fun ask(activity: android.app.Activity, cancelable: Boolean, done: () -> Unit) {
        val names = arrayOf("English", "فارسی")
        val codes = arrayOf("en", "fa")
        val d = AlertDialog.Builder(activity)
            .setTitle("Language / زبان")
            .setItems(names) { _, i -> set(activity, codes[i]); done() }
            .setCancelable(cancelable)
            .create()
        d.show()
    }
}
