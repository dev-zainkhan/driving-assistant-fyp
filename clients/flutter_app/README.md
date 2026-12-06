# Driving Assistant: Flutter dashboard (Android)

The same dashboard as the React and Next.js apps, as an Android app. It talks to the same server
with the same protocol (`docs/protocol.md`), so the server needs no changes.

Screens: Start, Vision type (first start), System check, Camera not found, Live view (4 fixed slots,
boxes, warning pills, calm voice, Windscreen mirror, hold 1 s to save an incident, double-tap for
speed numbers and lane outline), Settings (voice, Detection & alerts, Vision type, System status,
Advanced, Backup mode, Saved incidents with 4-video playback).
Lane setup is done from the web dashboard for now.

Phase 3 (same as the web apps): the road area found by the road model (light green), traffic lights
boxed in their own colour, road signs and sign boards labelled, a red banner for a red or yellow
light, a blue banner for signs, sign boards (English and Urdu, read aloud when Announce is on) and
speed breakers.

## Run on a phone (Windows)

1. Phone: Developer options on, **USB debugging** on, connect with USB, press **Allow**.
2. Start the server on the laptop (`run_server.bat`).
3. Double-click `clients\flutter_app\run_on_phone.bat`. It forwards the phone's port 8000 to the
   laptop over USB (`adb reverse`), so the app's default address `localhost:8000` works without Wi-Fi.
4. On Wi-Fi instead: type `<laptop-ip>:8000` on the Start screen.

By hand:

```
flutter pub get
adb reverse tcp:8000 tcp:8000
flutter run
```

Tests: `flutter test`. Code check: `flutter analyze`. Build an APK to share: `build_apk.bat`
(the APK lands in `buildpp\outputslutter-apkpp-release.apk`).

## Files

- `lib/protocol.dart`: message formats (binary frame header, overlay, warning_state).
- `lib/client.dart`: WebSocket + REST client with auto reconnect (like `clients/shared`).
- `lib/voice.dart`: calm voice rules (only new orange warnings, no repeats, never cut off).
- `lib/widgets/camera_slot.dart`: one slot; decodes the newest JPEG (newest wins) and draws the boxes.
- `lib/screens/`: one file per screen.
