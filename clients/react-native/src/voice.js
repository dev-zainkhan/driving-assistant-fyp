// Speech with react-native-tts. The calm rules (what to say and when) are the same as the React
// app: nextAnnouncement() in logic.js (a copy of react-web/src/logic.js).
import { useEffect, useRef } from "react";
import { NativeModules } from "react-native";
import Tts from "react-native-tts";
import { newVoiceState, nextAnnouncement } from "./logic";

let started = false;
let speaking = false;

/** Set up the phone's text-to-speech once. */
function start() {
  if (started) return;
  started = true;
  try {
    Tts.getInitStatus()?.catch?.(() => {});
    Tts.addEventListener("tts-start", () => (speaking = true));
    Tts.addEventListener("tts-finish", () => (speaking = false));
    Tts.addEventListener("tts-cancel", () => (speaking = false));
  } catch {
    /* no speech engine on this device */
  }
}

/** Say one sentence now (setup messages, "Incident saved", sign boards). */
export function say(text, settings) {
  if (!text || settings?.voice === false) return;
  start();
  try {
    const speed = settings?.speech_speed ?? 1;
    // react-native-tts: 0.5 is normal speed on both Android and iOS (on Android it maps 0.5 -> 1.0
    // and 1.0 -> 3x as fast), so speech_speed 1 means 0.5 here.
    const rate = Math.min(1, 0.5 * (Number(speed) || 1));
    // Promises: "not ready" / "no engine" must not end up as unhandled rejections.
    Tts.setDefaultRate(rate)?.catch?.(() => {});
    Tts.speak(String(text), {
      androidParams: {
        KEY_PARAM_VOLUME: Number(settings?.volume ?? 0.85) || 0.85,
        KEY_PARAM_STREAM: "STREAM_MUSIC",
      },
    })?.catch?.(() => {});
  } catch {
    /* ignore */
  }
}

/** Short beep before a spoken warning (setting "Beep"): Android's ToneGenerator (BeepModule.kt). */
export function beep(volume = 0.85) {
  try {
    NativeModules.DABeep?.beep(volume);
  } catch {
    /* no beep on this phone */
  }
}

/** Speak each new warning once, with the same rules as the React app; a beep first when "Beep" is on. */
export function useVoice(warnings, settings) {
  const state = useRef(newVoiceState());
  useEffect(() => {
    const sentence = nextAnnouncement(state.current, warnings, settings, Date.now(), speaking);
    if (!sentence) return;
    if (settings?.beep ?? true) beep(settings?.volume ?? 0.85);
    say(sentence, settings);
  }, [warnings, settings]);
}
