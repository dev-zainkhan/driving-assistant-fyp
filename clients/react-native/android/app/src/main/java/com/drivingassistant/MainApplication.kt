package com.drivingassistant

import android.app.Application
import android.util.Log
import com.facebook.react.PackageList
import com.facebook.react.ReactApplication
import com.facebook.react.ReactHost
import com.facebook.react.ReactNativeApplicationEntryPoint.loadReactNative
import com.facebook.react.defaults.DefaultReactHost.getDefaultReactHost
import java.io.File

class MainApplication : Application(), ReactApplication {

  override val reactHost: ReactHost by lazy {
    getDefaultReactHost(
      context = applicationContext,
      packageList =
        PackageList(this).packages.apply {
          // Packages that cannot be autolinked yet can be added manually here, for example:
          // add(MyReactNativePackage())
          add(BeepPackage()) // NativeModules.DABeep: beep before a spoken warning
          add(ProcessedVideoPackage()) // <DAProcessedVideo>: a slot's processed video file
        },
    )
  }

  override fun onCreate() {
    super.onCreate()
    saveCrashes()
    loadReactNative(this)
  }

  /**
   * When the app closes on an error (Java/Kotlin, or a JavaScript error in the release APK), keep
   * the error in a file. MainActivity shows it the next time the app opens, so it can be reported
   * without a cable or adb.
   */
  private fun saveCrashes() {
    val previous = Thread.getDefaultUncaughtExceptionHandler()
    Thread.setDefaultUncaughtExceptionHandler { thread, error ->
      try {
        File(filesDir, CRASH_FILE).writeText(Log.getStackTraceString(error).take(6000))
      } catch (_: Throwable) {
        // nothing more we can do
      }
      previous?.uncaughtException(thread, error)
    }
  }

  companion object {
    const val CRASH_FILE = "last_crash.txt"
  }
}
