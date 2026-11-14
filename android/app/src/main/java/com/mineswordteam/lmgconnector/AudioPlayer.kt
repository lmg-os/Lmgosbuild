package com.mineswordteam.lmgconnector

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit

/** Plays the computer's sound: raw 16-bit stereo PCM at 44100 Hz. If the phone falls behind, the oldest sound is dropped so the delay stays small. */
class AudioPlayer {
    private val queue = ArrayBlockingQueue<ByteArray>(24)
    @Volatile private var running = false
    private var track: AudioTrack? = null
    private var worker: Thread? = null

    fun start() {
        if (running) return
        val min = AudioTrack.getMinBufferSize(44100, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT)
        val t = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(44100)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                    .build()
            )
            .setBufferSizeInBytes(maxOf(min, 16384))
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
        track = t
        running = true
        t.play()
        worker = Thread {
            while (running) {
                val b = queue.poll(200, TimeUnit.MILLISECONDS) ?: continue
                try { t.write(b, 0, b.size) } catch (_: Exception) { }
            }
        }.also { it.start() }
    }

    fun push(data: ByteArray, offset: Int, length: Int) {
        if (!running) return
        val c = data.copyOfRange(offset, offset + length)
        if (!queue.offer(c)) {
            queue.poll()
            queue.offer(c)
        }
    }

    fun stop() {
        running = false
        queue.clear()
        try { worker?.join(300) } catch (_: Exception) { }
        try { track?.stop() } catch (_: Exception) { }
        try { track?.release() } catch (_: Exception) { }
        track = null
    }
}
