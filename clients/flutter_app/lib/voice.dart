// Calm voice rules, the same as nextAnnouncement() in the React app (react-web/src/logic.js):
// - only orange (danger) warnings are spoken, and only when they newly appear;
// - the same warning code is not spoken again within voice_repeat_s;
// - at most one sentence every voice_gap_s;
// - never interrupt a sentence: if speech is busy, the new warning is skipped, not queued.
import 'package:flutter/services.dart';
import 'package:flutter_tts/flutter_tts.dart';

import 'protocol.dart';

/// The Detection and alerts row of a warning code.
String? groupOfCode(String code) {
  if (code.startsWith('PERSON_')) return 'people';
  if (code.startsWith('VEHICLE_')) return 'vehicles';
  if (code == 'RED_LIGHT' || code == 'YELLOW_LIGHT') return 'traffic_lights';
  if (code == 'STOP_SIGN' || code == 'ROAD_SIGN') return 'traffic_signs';
  if (code == 'POTHOLE') return 'potholes';
  if (code == 'SPEED_BREAKER') return 'speed_breakers';
  return null;
}

/// Spoken even when not orange (danger): signs, speed breakers, potholes and a yellow light.
const Set<String> alwaysSpoken = {
  'STOP_SIGN', 'ROAD_SIGN', 'SPEED_BREAKER', 'POTHOLE', 'YELLOW_LIGHT',
  'LANE_LEFT', 'LANE_RIGHT', // lane change check (2026-12-10): the blue "left is clear" is said too
};

/// "Car on left, 12 m" -> "Car on the left, 12 metres".
String spokenText(CameraWarning w) => w.text
    .replaceAllMapped(RegExp(r' on (left|right)$'), (m) => ' on the ${m[1]}')
    .replaceAllMapped(RegExp(r'(\d+) m$'), (m) => '${m[1]} metres');

/// Memory for the calm voice rules (what was said and when).
class VoiceState {
  final Map<String, Set<String>> active = {};
  final Map<String, double> lastByCode = {};
  double lastSpokenAt = double.negativeInfinity;
}

/// Decide what to say for the current warnings. Mutates [state]; returns the sentence or null.
String? nextAnnouncement(
  VoiceState state,
  Map<String, CameraWarning> warnings,
  Map<String, dynamic>? settings,
  double nowMs, {
  bool busy = false,
}) {
  final repeatMs = ((settings?['voice_repeat_s'] as num?) ?? 15) * 1000;
  final gapMs = ((settings?['voice_gap_s'] as num?) ?? 4) * 1000;
  final alerts = settings?['alerts'] as Map<String, dynamic>?;
  String? sentence;
  final candidates = <String>[];
  warnings.forEach((pos, w) {
    final before = state.active[pos] ?? <String>{};
    final now = w.level == 'danger' ? w.codes.toSet() : w.codes.where(alwaysSpoken.contains).toSet();
    state.active[pos] = now;
    final wanted = now.where((c) {
      if (before.contains(c)) return false;
      final g = groupOfCode(c);
      final allowed = g == null || (alerts?[g] as Map?)?['announce'] != false;
      return allowed && nowMs - (state.lastByCode[c] ?? double.negativeInfinity) >= repeatMs;
    }).toList();
    if (wanted.isEmpty) return;
    candidates.addAll(wanted);
    sentence ??= spokenText(w);
  });
  if (sentence == null) return null;
  for (final c in candidates) {
    state.lastByCode[c] = nowMs; // handled, spoken or not, so it does not pop up later
  }
  if (settings?['voice'] == false || busy || nowMs - state.lastSpokenAt < gapMs) return null;
  state.lastSpokenAt = nowMs;
  return sentence;
}

/// Text to speech on the phone (Android TTS engine).
/// Short beep before a spoken warning (setting "Beep"): Android's ToneGenerator in MainActivity.kt.
/// Falls back to the system alert sound where that channel is missing.
const MethodChannel _beepChannel = MethodChannel('da/beep');

/// Short beep before a spoken warning (Android ToneGenerator, MainActivity.kt).
Future<void> beep(double volume) async {
  try {
    await _beepChannel.invokeMethod('beep', {'volume': volume});
  } catch (_) {
    await SystemSound.play(SystemSoundType.alert);
  }
}

/// Speaks new warnings with the phone's text-to-speech.
class Voice {
  final FlutterTts _tts = FlutterTts();
  final VoiceState state = VoiceState();
  final Stopwatch _clock = Stopwatch()..start();
  bool _speaking = false;

  Voice() {
    _tts.setStartHandler(() => _speaking = true);
    _tts.setCompletionHandler(() => _speaking = false);
    _tts.setCancelHandler(() => _speaking = false);
    _tts.setErrorHandler((_) => _speaking = false);
    _tts.setLanguage('en-US');
  }

  /// Call whenever the warnings change.
  Future<void> onWarnings(Map<String, CameraWarning> warnings, Map<String, dynamic>? settings) async {
    final sentence =
        nextAnnouncement(state, warnings, settings, _clock.elapsedMilliseconds.toDouble(), busy: _speaking);
    if (sentence == null) return;
    if (settings?['beep'] ?? true) await beep(((settings?['volume'] as num?) ?? 0.85).toDouble());
    await say(sentence, settings);
  }

  /// Say a sentence at the set volume and speed (if Voice is on).
  Future<void> say(String text, Map<String, dynamic>? settings) async {
    if (settings?['voice'] == false) return;
    final volume = ((settings?['volume'] as num?) ?? 0.85).toDouble();
    final speed = ((settings?['speech_speed'] as num?) ?? 1.0).toDouble();
    await _tts.setVolume(volume);
    await _tts.setSpeechRate((speed * 0.5).clamp(0.1, 1.0)); // Android: 0.5 = normal speed
    _speaking = true;
    await _tts.speak(text);
  }

  void dispose() => _tts.stop();
}
