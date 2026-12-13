package com.drivingassistant

import com.facebook.react.ReactPackage
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.uimanager.SimpleViewManager
import com.facebook.react.uimanager.ThemedReactContext
import com.facebook.react.uimanager.ViewManager
import com.facebook.react.uimanager.annotations.ReactProp

/** <DAProcessedVideo url="..."/> for JS (src/components/ProcessedVideo.jsx). */
class ProcessedVideoManager : SimpleViewManager<ProcessedVideoView>() {
  override fun getName(): String = "DAProcessedVideo"

  override fun createViewInstance(context: ThemedReactContext): ProcessedVideoView = ProcessedVideoView(context)

  @ReactProp(name = "url")
  fun setUrl(view: ProcessedVideoView, url: String?) = view.setUrl(url)

  override fun onDropViewInstance(view: ProcessedVideoView) {
    view.release()
    super.onDropViewInstance(view)
  }
}

/** Registers the processed video view (added by hand in MainApplication.kt). */
class ProcessedVideoPackage : ReactPackage {
  override fun createViewManagers(reactContext: ReactApplicationContext): List<ViewManager<in Nothing, in Nothing>> =
    listOf(ProcessedVideoManager())
}
