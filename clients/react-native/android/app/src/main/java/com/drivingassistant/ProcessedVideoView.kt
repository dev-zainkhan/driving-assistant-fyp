package com.drivingassistant

import android.graphics.Color
import android.media.AudioManager
import android.os.Build
import android.view.Gravity
import android.widget.FrameLayout
import android.widget.TextView
import android.widget.VideoView
import com.facebook.react.uimanager.ThemedReactContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * A camera slot's processed video (boxes, warnings and sound made on the laptop). The WHOLE file
 * is downloaded once into the app's cache, then played from the phone in a loop, so a slow Wi-Fi
 * does not make it stutter. Used from JS as <DAProcessedVideo url="http://.../api/processed/x.mp4">.
 */
class ProcessedVideoView(context: ThemedReactContext) : FrameLayout(context) {
  private val video = VideoView(context)
  private val label =
    TextView(context).apply {
      setTextColor(Color.WHITE)
      textSize = 12f
      gravity = Gravity.CENTER
      setBackgroundColor(0xCC1E293B.toInt())
      setPadding(16, 6, 16, 6)
    }
  private var url: String? = null

  init {
    setBackgroundColor(Color.BLACK)
    addView(video, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT, Gravity.CENTER))
    addView(label, LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.CENTER))
    if (Build.VERSION.SDK_INT >= 26) video.setAudioFocusRequest(AudioManager.AUDIOFOCUS_NONE) // 4 slots play together
    video.setOnPreparedListener { mp ->
      mp.isLooping = true
      label.visibility = GONE
      video.start()
    }
    video.setOnErrorListener { _, _, _ ->
      show("Video could not play")
      true
    }
  }

  private fun show(text: String) {
    label.text = text
    label.visibility = VISIBLE
  }

  fun setUrl(u: String?) {
    if (u == url) return
    url = u
    video.stopPlayback()
    if (u.isNullOrEmpty()) return
    show("Getting the video…")
    Thread {
      try {
        val file = download(u)
        post { if (url == u) video.setVideoPath(file.absolutePath) }
      } catch (e: Exception) {
        post { if (url == u) show("Video not loaded") }
      }
    }.start()
  }

  /** The file in the app's cache (named by the server's key, so a new video gets a new name). */
  private fun download(u: String): File {
    val dir = File(context.cacheDir, "processed").apply { mkdirs() }
    val name = u.substringAfterLast('/').substringBefore('?')
    val file = File(dir, name)
    if (file.isFile && file.length() > 0) return file
    val part = File(dir, "$name.part")
    val conn = URL(u).openConnection() as HttpURLConnection
    conn.connectTimeout = 10_000
    conn.readTimeout = 60_000
    val total = conn.contentLength.toLong()
    var lastShown = -1L
    conn.inputStream.use { input ->
      part.outputStream().use { out ->
        val buf = ByteArray(64 * 1024)
        var got = 0L
        while (true) {
          val n = input.read(buf)
          if (n < 0) break
          out.write(buf, 0, n)
          got += n
          val pct = if (total > 0) got * 100 / total else -1
          if (pct != lastShown && pct >= 0) {
            lastShown = pct
            post { if (url == u) show("Getting the video… $pct%") }
          }
        }
      }
    }
    if (!part.renameTo(file)) throw IllegalStateException("could not save the video")
    return file
  }

  fun release() {
    url = null
    video.stopPlayback()
  }

  // React Native lays out its own views only: lay out the native children ourselves.
  private val relayout = Runnable {
    measure(MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(height, MeasureSpec.EXACTLY))
    layout(left, top, right, bottom)
  }

  override fun requestLayout() {
    super.requestLayout()
    post(relayout)
  }
}
