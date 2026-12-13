package com.drivingassistant

import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Handler
import android.os.Looper
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod

/** NativeModules.DABeep.beep(volume): the short beep before a spoken warning (setting "Beep"). */
class BeepModule(context: ReactApplicationContext) : ReactContextBaseJavaModule(context) {
  override fun getName(): String = NAME

  @ReactMethod
  fun beep(volume: Double) {
    try {
      val tone = ToneGenerator(AudioManager.STREAM_MUSIC, (volume * 100).toInt().coerceIn(0, 100))
      tone.startTone(ToneGenerator.TONE_PROP_BEEP, 150)
      Handler(Looper.getMainLooper()).postDelayed({ tone.release() }, 400)
    } catch (e: RuntimeException) {
      // no beep on this phone; the voice still speaks
    }
  }

  companion object {
    const val NAME = "DABeep"
  }
}
