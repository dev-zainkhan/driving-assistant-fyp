package com.fyp.driving_assistant

import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Handler
import android.os.Looper
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    /** "da/beep": the short beep before a spoken warning (setting "Beep"), see lib/voice.dart. */
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "da/beep").setMethodCallHandler { call, result ->
            if (call.method != "beep") {
                result.notImplemented()
                return@setMethodCallHandler
            }
            val volume = ((call.argument<Double>("volume") ?: 0.85) * 100).toInt().coerceIn(0, 100)
            try {
                val tone = ToneGenerator(AudioManager.STREAM_MUSIC, volume)
                tone.startTone(ToneGenerator.TONE_PROP_BEEP, 150)
                Handler(Looper.getMainLooper()).postDelayed({ tone.release() }, 400)
                result.success(true)
            } catch (e: RuntimeException) {
                result.success(false) // no beep on this phone; the voice still speaks
            }
        }
    }
}
