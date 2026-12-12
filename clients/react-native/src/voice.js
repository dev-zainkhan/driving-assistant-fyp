// Speech with react-native-tts. The calm rules (what to say and when) are the same as the React
// app: nextAnnouncement() in logic.js (a copy of react-web/src/logic.js).
import { useEffect, useRef } from "react";
import { Platform } from "react-native";
import Tts from "react-native-tts";
import { newVoiceState, nextAnnouncement } from "./logic";

let started = false;
let speaking = false;

function start() {
  if (started) return;
  started = true;
  try {
    Tts.getInitStatus().catch(() => {});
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
    // Android: 1.0 is normal speed; iOS: 0.5 is normal.
    Tts.setDefaultRate(Platform.OS === "ios" ? 0.5 * speed : speed);
    Tts.speak(text, {
      androidParams: { KEY_PARAM_VOLUME: settings?.volume ?? 0.85, KEY_PARAM_STREAM: "STREAM_MUSIC" },
    });
  } catch {
    /* ignore */
  }
}

/** Speak each new warning once, with the same rules as the React app (no beep on React Native). */
export function useVoice(warnings, settings) {
  const state = useRef(newVoiceState());
  useEffect(() => {
    const sentence = nextAnnouncement(state.current, warnings, settings, Date.now(), speaking);
    if (sentence) say(sentence, settings);
  }, [warnings, settings]);
}
