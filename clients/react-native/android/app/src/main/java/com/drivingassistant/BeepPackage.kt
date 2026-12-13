package com.drivingassistant

import com.facebook.react.BaseReactPackage
import com.facebook.react.bridge.NativeModule
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.module.model.ReactModuleInfo
import com.facebook.react.module.model.ReactModuleInfoProvider

/** Registers BeepModule (added by hand in MainApplication.kt). */
class BeepPackage : BaseReactPackage() {
  override fun getModule(name: String, reactContext: ReactApplicationContext): NativeModule? =
    if (name == BeepModule.NAME) BeepModule(reactContext) else null

  override fun getReactModuleInfoProvider(): ReactModuleInfoProvider =
    object : ReactModuleInfoProvider {
      override fun getReactModuleInfos(): Map<String, ReactModuleInfo> =
        mapOf(
          BeepModule.NAME to
            ReactModuleInfo(BeepModule.NAME, BeepModule::class.java.name, false, false, false, false),
        )
    }
}
