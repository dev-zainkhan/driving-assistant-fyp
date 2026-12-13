package com.drivingassistant

import android.app.AlertDialog
import android.os.Bundle
import com.facebook.react.ReactActivity
import com.facebook.react.ReactActivityDelegate
import com.facebook.react.defaults.DefaultReactActivityDelegate
import java.io.File

class MainActivity : ReactActivity() {

  /**
   * Returns the name of the main component registered from JavaScript. This is used to schedule
   * rendering of the component.
   */
  override fun getMainComponentName(): String = "DrivingAssistant"

  /**
   * Returns the instance of the [ReactActivityDelegate].
   */
  override fun createReactActivityDelegate(): ReactActivityDelegate =
      DefaultReactActivityDelegate(this, mainComponentName)

  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    showLastCrash()
  }

  /** If the app closed on an error last time, show the error once (take a screenshot of it). */
  private fun showLastCrash() {
    try {
      val file = File(filesDir, MainApplication.CRASH_FILE)
      if (!file.exists()) return
      val text = file.readText()
      file.delete()
      AlertDialog.Builder(this)
          .setTitle("The app closed last time")
          .setMessage("Please send a screenshot of this:\n\n$text")
          .setPositiveButton("OK", null)
          .show()
    } catch (_: Throwable) {
      // never stop the app from opening because of this
    }
  }
}
