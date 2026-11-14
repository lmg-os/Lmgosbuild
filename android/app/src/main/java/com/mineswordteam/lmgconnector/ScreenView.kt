package com.mineswordteam.lmgconnector

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.min

/**
 * Shows the computer's screen and turns touches into mouse actions.
 * Touchpad mode: one finger moves the pointer, a tap clicks, a long press then drag holds the button, two fingers scroll, a two-finger tap is a right click.
 * Direct mode: the pointer goes to the place you touch.
 */
class ScreenView(ctx: Context) : View(ctx) {
    var client: LmgClient? = null
    var remoteW = 1280
    var remoteH = 720
    var direct = false

    @Volatile private var bmp: Bitmap? = null
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private val dst = RectF()
    private val slop = ViewConfiguration.get(ctx).scaledTouchSlop
    private val scrollStep = 34f * ctx.resources.displayMetrics.density

    private var startX = 0f
    private var startY = 0f
    private var lastX = 0f
    private var lastY = 0f
    private var downTime = 0L
    private var moved = false
    private var dragging = false
    private var ignore = false
    private var twoDown = 0L
    private var twoMoved = false
    private var twoLastY = 0f
    private var scrollAcc = 0f

    private val longPress = Runnable {
        if (!moved && !ignore) {
            dragging = true
            client?.down(1)
            performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS)
        }
    }

    fun setFrame(b: Bitmap) {
        bmp = b
        postInvalidate()
    }

    private fun fit() {
        val w = width.toFloat()
        val h = height.toFloat()
        val s = min(w / remoteW, h / remoteH)
        val dw = remoteW * s
        val dh = remoteH * s
        dst.set((w - dw) / 2, (h - dh) / 2, (w + dw) / 2, (h + dh) / 2)
    }

    override fun onDraw(c: Canvas) {
        c.drawColor(Color.BLACK)
        val b = bmp ?: return
        fit()
        c.drawBitmap(b, null, dst, paint)
    }

    private fun sendAbs(x: Float, y: Float) {
        fit()
        val nx = ((x - dst.left) / dst.width()).coerceIn(0f, 1f)
        val ny = ((y - dst.top) / dst.height()).coerceIn(0f, 1f)
        client?.abs(nx, ny)
    }

    private fun avgY(ev: MotionEvent): Float {
        var s = 0f
        for (i in 0 until ev.pointerCount) s += ev.getY(i)
        return s / ev.pointerCount
    }

    override fun onTouchEvent(ev: MotionEvent): Boolean {
        val c = client ?: return true
        when (ev.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                startX = ev.x; startY = ev.y; lastX = ev.x; lastY = ev.y
                downTime = ev.eventTime
                moved = false; dragging = false; ignore = false
                removeCallbacks(longPress)
                postDelayed(longPress, 500)
            }
            MotionEvent.ACTION_POINTER_DOWN -> {
                removeCallbacks(longPress)
                if (dragging) { c.up(1); dragging = false }
                if (ev.pointerCount == 2) {
                    twoDown = ev.eventTime; twoMoved = false; twoLastY = avgY(ev); scrollAcc = 0f
                }
            }
            MotionEvent.ACTION_MOVE -> {
                if (ignore) return true
                if (ev.pointerCount >= 2) {
                    val y = avgY(ev)
                    val dy = y - twoLastY
                    twoLastY = y
                    if (abs(dy) > 0.5f) scrollAcc += dy
                    if (abs(scrollAcc) > slop) twoMoved = true
                    val steps = (scrollAcc / scrollStep).toInt()
                    if (steps != 0) {
                        c.scroll(-steps)        // fingers down = content follows = view goes up
                        scrollAcc -= steps * scrollStep
                    }
                } else {
                    val dx = ev.x - lastX
                    val dy = ev.y - lastY
                    lastX = ev.x; lastY = ev.y
                    if (!moved && hypot(ev.x - startX, ev.y - startY) > slop) {
                        moved = true
                        removeCallbacks(longPress)
                    }
                    if (moved || dragging) {
                        if (direct) sendAbs(ev.x, ev.y)
                        else {
                            fit()
                            val gain = 1.3f * remoteW / maxOf(dst.width(), 1f)
                            c.move(dx * gain, dy * gain)
                        }
                    }
                }
            }
            MotionEvent.ACTION_POINTER_UP -> {
                if (ev.pointerCount == 2 && !twoMoved && ev.eventTime - twoDown < 350) c.click(3)
                ignore = true
            }
            MotionEvent.ACTION_UP -> {
                removeCallbacks(longPress)
                if (dragging) {
                    c.up(1); dragging = false
                } else if (!ignore && !moved && ev.eventTime - downTime < 350) {
                    if (direct) sendAbs(ev.x, ev.y)
                    c.click(1)
                }
                ignore = false
            }
            MotionEvent.ACTION_CANCEL -> {
                removeCallbacks(longPress)
                if (dragging) { c.up(1); dragging = false }
                ignore = false
            }
        }
        return true
    }
}
