# Driving Assistant: React Native app (CLI, Android first)

The same dashboard as the React web app (`clients/react-web`), as a phone/tablet app made with the
**React Native CLI** (not Expo). Plain **JavaScript** (`.js` / `.jsx`), no TypeScript.

It talks to the laptop server with the shared client `clients/shared` (`@da/client`): WebSocket for
live video and boxes, REST for settings and incidents (`docs/protocol.md`). Metro reads `../shared`
directly (see `metro.config.js`), so the protocol code is written once for all JavaScript apps.

## What it has

- Start screen (laptop address, remembered), first-time Vision type, System check, Camera not found (spoken)
- Live view with the constant layout: left | front (big) + back | right. Side and back slots are black
  unless their camera warns. Boxes and the road area are drawn with `react-native-svg` on the phone's
  JPEG (the server never re-encodes video). Warning pills, red/blue banners (red light, stop sign, road
  sign, sign board, **lane change**), "Incident saved" notice, connection lost banner
- Tap: only two buttons, **Windscreen** (mirror) and **Settings**. Hold 1 s: save the last 90 s (incident)
- Voice with `react-native-tts`, same calm rules as the web app (`src/logic.js` is a copy of
  `react-web/src/logic.js`; keep them in step)
- Settings: voice, volume, speech speed, Detection & alerts, Vision type, System status (with the
  **battery warning**), Lane setup (own lane + distance horizon + camera height on the live picture),
  Advanced (every tuning number from the server, incl. the "Lane change" group), Saved incidents
  (picture, warnings before it, videos open in the phone's player, delete), Backup mode

Not in this app (yet): the beep before a warning, a brighter picture in night vision (boxes get thick and
labelled), demo screens, keeping the screen awake.

## Run it on an Android phone

Needs Node 22+, JDK 17 and the Android SDK (Android Studio). The first Gradle build downloads about
1-2 GB (Gradle, Android libraries, NDK).

```
cd clients\react-native
npm install
npx react-native run-android
```

USB debugging on the phone, or an emulator. Start the server on the laptop (`run_server.bat`), then type
the laptop's address in the app, for example `192.168.1.10:8000` (emulator: `10.0.2.2:8000`). Phone and
laptop must be on the same Wi-Fi. The release build allows plain `http://` for this
(`android/app/build.gradle`).

## Tests

```
npm test               (Jest: frames, boxes, live view, start screen, the shared rules)
npm run bundle:check   (Metro builds the Android JavaScript bundle: every import resolves)
```

`run_tests.bat` in the project folder runs these too once `npm install` was done here.
