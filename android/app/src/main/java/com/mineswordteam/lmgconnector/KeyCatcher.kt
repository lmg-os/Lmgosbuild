package com.mineswordteam.lmgconnector

import android.content.Context
import android.text.InputType
import android.view.KeyEvent
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.view.inputmethod.InputConnectionWrapper
import android.widget.EditText

/**
 * An invisible text field that only receives what the on-screen keyboard produces and passes it on.
 * Typed text goes to onText, special keys (backspace, enter...) to onKey; the field itself stays empty.
 */
class KeyCatcher(ctx: Context, private val onText: (String) -> Unit, private val onKey: (String) -> Unit) : EditText(ctx) {
    init {
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        alpha = 0f
        background = null
        isFocusableInTouchMode = true
    }

    override fun onCreateInputConnection(outAttrs: EditorInfo): InputConnection? {
        val base = super.onCreateInputConnection(outAttrs) ?: return null
        outAttrs.imeOptions = outAttrs.imeOptions or EditorInfo.IME_FLAG_NO_FULLSCREEN or EditorInfo.IME_FLAG_NO_EXTRACT_UI
        outAttrs.imeOptions = outAttrs.imeOptions and EditorInfo.IME_MASK_ACTION.inv()
        return object : InputConnectionWrapper(base, false) {
            private var composing = ""

            private fun apply(text: String) {
                var cp = 0
                while (cp < composing.length && cp < text.length && composing[cp] == text[cp]) cp++
                repeat(composing.length - cp) { onKey("BackSpace") }
                val add = text.substring(cp)
                if (add.isNotEmpty()) onText(add)
                composing = text
            }

            override fun setComposingText(text: CharSequence, newCursorPosition: Int): Boolean {
                apply(text.toString()); return true
            }

            override fun commitText(text: CharSequence, newCursorPosition: Int): Boolean {
                apply(text.toString()); composing = ""; return true
            }

            override fun finishComposingText(): Boolean {
                composing = ""; return true
            }

            override fun deleteSurroundingText(beforeLength: Int, afterLength: Int): Boolean {
                if (composing.isNotEmpty()) {
                    composing = composing.dropLast(1)
                    onKey("BackSpace")
                } else {
                    repeat(maxOf(beforeLength, 1)) { onKey("BackSpace") }
                }
                return true
            }

            override fun sendKeyEvent(event: KeyEvent): Boolean {
                if (event.action == KeyEvent.ACTION_DOWN) {
                    composing = ""
                    when (event.keyCode) {
                        KeyEvent.KEYCODE_DEL -> onKey("BackSpace")
                        KeyEvent.KEYCODE_FORWARD_DEL -> onKey("Delete")
                        KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_NUMPAD_ENTER -> onKey("Return")
                        KeyEvent.KEYCODE_TAB -> onKey("Tab")
                        KeyEvent.KEYCODE_ESCAPE -> onKey("Escape")
                        KeyEvent.KEYCODE_DPAD_LEFT -> onKey("Left")
                        KeyEvent.KEYCODE_DPAD_RIGHT -> onKey("Right")
                        KeyEvent.KEYCODE_DPAD_UP -> onKey("Up")
                        KeyEvent.KEYCODE_DPAD_DOWN -> onKey("Down")
                        else -> {
                            val u = event.unicodeChar
                            if (u > 0 && !event.isCtrlPressed) onText(String(Character.toChars(u)))
                        }
                    }
                }
                return true
            }

            override fun performEditorAction(editorAction: Int): Boolean {
                onKey("Return"); return true
            }
        }
    }
}
