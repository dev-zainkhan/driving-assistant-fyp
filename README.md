# Driving Assistant (FYP)

A driving assistant for drivers with weak vision. Four cameras (front, back, left, right) see the
road; a server on a laptop finds cars, people, potholes, speed breakers, traffic lights, signs and
sign boards (English and Urdu), works out their distance, and warns the driver with colours and a
voice. Apps show the four cameras with the boxes and warnings.

**AI assistants and new team members: read [AGENTS.md](AGENTS.md) first** (the knowledge base: how it works, rules, state, what is open).

The full guide (every API with its URL, the database, the flow, the models and the libraries) is
**[docs/index.html](docs/index.html)**: open it in a browser.

## Run it (Windows)

| What | Double-click | Needs |
| --- | --- | --- |
| Server | `run_server.bat` | Python 3.12 ([python.org](https://www.python.org/downloads/), tick "Add python.exe to PATH"). An NVIDIA card is used if there is one. |
| React dashboard | `clients/react-web/run.bat` | Node.js 20+ ([nodejs.org](https://nodejs.org)) |
| Next.js dashboard | `clients/nextjs-web/run.bat` | Node.js 20+ |
| React Native app | `clients/react-native/run.bat` (builds and installs on a USB phone) | Node.js, JDK 17, Android SDK |
| Flutter app | `clients/flutter_app/run.bat` (builds and installs on a USB phone) | Flutter SDK, Android SDK |

**Phone apps without building:** download the APKs from the
[Releases page](https://github.com/dev-zainkhan/driving-assistant-fyp/releases) (or from
`http://<laptop>:8000/downloads/` while the server runs) and open them on the phone.

The first start of `run_server.bat` installs everything into `.venv` (PyTorch, packages and the
sign board models, about 2-4 GB, 10-30 minutes). Later starts take seconds. It then prints the
addresses to use, for example:

```
Server (type this in the apps)   http://192.168.1.5:8000
Choose and process videos        http://192.168.1.5:8000/camera
A phone as a live camera         http://192.168.1.5:8000/camera/live.html
```

The phones must be on the same Wi-Fi as the laptop. In an app's server box type `<laptop>:8000`;
type `<laptop>:8000/camera` to open the video page instead.

## How it is used

1. **Videos (demo):** the four backup videos in `videos/backup/` play by default. On `/camera` you
   can upload a video for each camera, press **Process**, and choose under **Cameras in the app**
   which video plays as which camera. Every video is checked whole on the laptop with the app's
   settings of that moment, made into one finished video (boxes, warnings and voice burned in),
   and the apps download that file once and play it, so a slow Wi-Fi does not lag.
2. **Live:** open `/camera/live.html` on a phone, choose its position and press Play: that phone
   becomes a live camera. Its pictures are checked as they come.
3. Settings changed in any app (alert distances, voice, beep...) are saved on the server and used
   by every app and by the next processed video.

## What is in this repository

```
run_server.bat            the one file to start the server
server/
  app/                    the server (FastAPI): api/, core/ (detection, warnings, videos), storage/ (SQLite)
  app/static/camera/      the /camera video page and the live phone camera page
  weights/                our models: yolov8n.pt, road_objects.pt (own), twinlitenet.pth (road)
  tools/                  helper scripts (OCR model download, certificate, dataset and training tools)
  tests/                  pytest tests (run: .venv\Scripts\python -m pytest server\tests)
clients/
  shared/                 the JavaScript client every JS app uses (REST + WebSocket + drawing)
  react-web/              React dashboard (Vite)
  nextjs-web/             Next.js dashboard (same screens, one route per screen)
  react-native/           Android app (React Native)
  flutter_app/            Android app (Flutter)
videos/backup/            the four backup videos (front, back, left, right)
docs/index.html           the full project guide
docs/protocol.md          the exact message formats (the contract between server and apps)
```

## Tests

```
.venv\Scripts\python -m pytest server\tests
cd clients && npm test
cd clients\react-native && npx jest
cd clients\flutter_app && flutter test
```

## Same settings on every laptop

`server/team_settings.json` holds the team laptop's settings. Every laptop applies it when the server starts (once per version of the file). To share new settings: change them on the team laptop, run `.venv\Scripts\python server\tools\server_helper.py save-team-settings`, commit and push the file.
