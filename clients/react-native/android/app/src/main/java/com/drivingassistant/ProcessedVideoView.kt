package com.drivingassistant

import android.graphics.Color
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.os.Handler
import android.os.HandlerThread
import android.view.Gravity
import android.view.Surface
import android.view.TextureView
import android.widget.FrameLayout
import android.widget.TextView
import com.facebook.react.uimanager.ThemedReactContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * A camera slot's processed video (boxes, warnings and sound made on the laptop). The WHOLE file
 * is downloaded once into the app's cache, then played from the phone in a loop, so a slow Wi-Fi
 * does not make it stutter. Used from JS as <DAProcessedVideo url="http://.../api/processed/x.mp4">.
 *
 * Why a TextureView + MediaPlayer and not a VideoView (2026-12-14, found on a TECNO BG7):
 * - VideoView stops its player on the main thread when the view goes away (MediaPlayer.reset). With
 *   4 videos playing this took over 5 s when leaving the live view, and Android closed the app
 *   ("not responding"). Here every player call runs on one background thread (MEDIA).
 * - VideoView draws on its own surface, which ignores the Windscreen mirror (scaleX -1 in JS). A
 *   TextureView is drawn like any other view, so the mirror flips the video too.
 */
class ProcessedVideoView(context: ThemedReactContext) : FrameLayout(context), TextureView.SurfaceTextureListener {
  private val texture = TextureView(context)
  private val label =
    TextView(context).apply {
      setTextColor(Color.WHITE)
      textSize = 12f
      gravity = Gravity.CENTER
      setBackgroundColor(0xCC1E293B.toInt())
      setPadding(16, 6, 16, 6)
    }
  private var url: String? = null // main thread only
  private var file: File? = null // the downloaded video (main thread only)
  private var surface: Surface? = null // where the video is drawn (main thread only)
  private var videoW = 0
  private var videoH = 0
  private var player: MediaPlayer? = null // MEDIA thread only

  // React Native lays out its own views only: lay out the native children ourselves
  // (made before init, which already asks for a layout).
  private val relayout = Runnable {
    measure(MeasureSpec.makeMeasureSpec(width, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(height, MeasureSpec.EXACTLY))
    layout(left, top, right, bottom)
  }

  init {
    setBackgroundColor(Color.BLACK)
    texture.surfaceTextureListener = this
    addView(texture, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT, Gravity.CENTER))
    addView(label, LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT, Gravity.CENTER))
  }

  /** Show a short message over the slot ("Getting the video… 40%"). */
  private fun show(text: String) {
    label.text = text
    label.visibility = VISIBLE
  }

  /** A new video for this slot (the url prop): stop the old one, download and play the new one. */
  fun setUrl(u: String?) {
    if (u == url) return
    url = u
    file = null
    stopPlayer()
    if (u.isNullOrEmpty()) return
    show("Getting the video…")
    Thread {
      try {
        val f = download(u)
        post {
          if (url == u) {
            file = f
            startPlayer()
          }
        }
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

  /** Play the downloaded file once both it and the drawing surface are there (player on MEDIA). */
  private fun startPlayer() {
    val f = file ?: return
    val s = surface ?: return
    MEDIA.post {
      stopOnMedia()
      val mp = MediaPlayer() // made on MEDIA, so its callbacks also run there
      player = mp
      try {
        mp.setAudioAttributes(
          AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build(),
        )
        mp.setDataSource(f.absolutePath)
        mp.setSurface(s)
        mp.isLooping = true
        mp.setOnPreparedListener {
          it.start()
          post { label.visibility = GONE }
        }
        mp.setOnVideoSizeChangedListener { _, w, h ->
          post {
            videoW = w
            videoH = h
            fit()
          }
        }
        mp.setOnErrorListener { _, _, _ ->
          post { show("Video could not play") }
          true
        }
        mp.prepareAsync()
      } catch (e: Exception) {
        post { show("Video could not play") }
      }
    }
  }

  /** Stop the video (on MEDIA, never on the main thread). */
  private fun stopPlayer() {
    MEDIA.post { stopOnMedia() }
  }

  /** Runs on MEDIA: free the player (reset can take seconds while 4 videos play). */
  private fun stopOnMedia() {
    val mp = player ?: return
    player = null
    try {
      mp.reset()
    } catch (e: Exception) {
    }
    mp.release()
  }

  /** Fill the whole slot without stretching, like the web apps' object-fit: cover (2026-12-14: the
   *  team did not want black bars); the overflowing edges are cut. */
  private fun fit() {
    val w = texture.width.toFloat()
    val h = texture.height.toFloat()
    if (videoW <= 0 || videoH <= 0 || w <= 0f || h <= 0f) return
    val k = maxOf(w / videoW, h / videoH)
    texture.setTransform(Matrix().apply { setScale(videoW * k / w, videoH * k / h, w / 2f, h / 2f) })
  }

  /** The slot is gone (React dropped it): stop playing. */
  fun release() {
    url = null
    file = null
    stopPlayer()
  }

  /** The drawing surface is ready: play the video if it is downloaded. */
  override fun onSurfaceTextureAvailable(st: SurfaceTexture, width: Int, height: Int) {
    surface = Surface(st)
    fit()
    startPlayer()
  }

  /** The slot changed size: fit the picture again. */
  override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, width: Int, height: Int) = fit()

  /** The surface is going away: stop the player first, then free the surface, both on MEDIA. */
  override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean {
    val s = surface
    surface = null
    MEDIA.post {
      stopOnMedia()
      s?.release()
      st.release()
    }
    return false // freed above, after the player stopped drawing into it
  }

  /** A new picture was drawn: nothing to do. */
  override fun onSurfaceTextureUpdated(st: SurfaceTexture) {}

  /** Ask for a layout and also lay out the native children (see relayout). */
  override fun requestLayout() {
    super.requestLayout()
    post(relayout)
  }

  companion object {
    /** One background thread for every slot's player calls, so the screen never waits for them. */
    val MEDIA: Handler by lazy { Handler(HandlerThread("da-media").apply { start() }.looper) }
  }
}
