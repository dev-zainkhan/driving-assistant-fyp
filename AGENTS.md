# Knowledge base: Driving Assistant (FYP)

**For any AI assistant or new team member continuing this project. Read this whole file first.**
Then read `docs/index.html` (APIs with URLs, database, flow, models, libraries) and `docs/protocol.md`
(exact message formats). Last update: 2026-12-13.

---

## 1. The project in short

A driving assistant for drivers who **do not see well**: mainly **peripheral (side) vision loss** and
**night blindness**. Four cameras (front, back, left, right) watch the road. A **server on a laptop** runs
AI models on their pictures and warns the driver with **colours, banners and a voice**:

- cars, buses, trucks, motorcycles, bicycles and **people**, with distance ("Car ahead, 5 m", "Person on left")
- **traffic lights** and their colour, **stop signs**, **road signs**
- **sign boards** in English and Urdu, read aloud ("9th Avenue, Zero Point, Sectors, I-10, I-11")
- **potholes** and **speed breakers**
- **lane change** check (moving into a lane with a car beside/behind)
- **night vision** (dark pictures brightened for the AI)
- **incidents**: the last 90 s of all cameras saved on a long-press or a hard jolt

It is a university final year project (FYP). There are no real car cameras: phones or recorded videos stand
in for them. The UI comes from the team's slides (`Driving_Assistant_Presentation_constant_layout.pptx`,
kept on the team laptop only).

### Team

| Member | Owns |
| --- | --- |
| Alishba | React dashboard (`clients/react-web`, the main app) and the shared JS client (`clients/shared`) |
| Zain | Next.js dashboard (`clients/nextjs-web`); GitHub account `dev-zainkhan` owns the repo |
| Bilawal | Flutter app (`clients/flutter_app`) |
| Bilal | React Native app (`clients/react-native`) |

The server (`server/`) is shared by everyone.

---

## 2. How it works

```
Phones (camera page in a browser)  --JPEG pictures over WebSocket-->  Server (laptop, FastAPI + models + SQLite)
                                                                         |
Apps (React, Next.js, React Native, Flutter)  <--pictures + boxes JSON + warnings + processed videos--
```

**Two ways to feed cameras:**

1. **Live:** a phone opens `http://<laptop>:8000/camera/live.html`, picks its position, presses Play and sends
   ~30 JPEG pictures a second over `ws://<laptop>:8000/ws/camera/{position}`. The server checks the newest
   picture of each camera (front 20/s, back 10/s, sides 8/s) and forwards the same JPEG to the apps with
   the boxes as JSON (`overlay`).
2. **Processed videos (the usual demo):** on `http://<laptop>:8000/camera` a video is chosen for each camera
   ("Cameras in the app"; default: the four backup videos `videos/backup/{front,back,left,right}.mp4`).
   Each video is checked **whole** as its camera with the settings of that moment (`video_jobs.py`),
   then one finished MP4 is made with the boxes, warning banner and beep/voice burned in
   (`processed_video.py`, needs ffmpeg). The apps get its `video_url` (in `welcome` and the `playlist`
   message), download the whole file once and play it in the slot. This was done because sending 120
   pictures a second lagged on the team's slow Wi-Fi. Without ffmpeg the server falls back to sending
   the pictures with the saved boxes (`replay.py`).

**Inside the server** (`server/app/`):

| Part | File | Job |
| --- | --- | --- |
| App setup | `main.py` | FastAPI app, routes, static pages (`/camera`, `/downloads`, `/debug`, `/app`) |
| REST API | `api/rest.py` | settings, incidents, videos, playlist, processed files (all listed in `docs/index.html`) |
| WebSockets | `api/ws_camera.py`, `api/ws_viewer.py` | phones in; apps out |
| Shared state | `core/runtime.py` | cameras, newest pictures, pipelines, warnings, playlist, broadcasting |
| Inference thread | `core/scheduler.py` | the ONLY thread that runs models and decodes JPEGs |
| Models | `core/detector.py`, `core/road.py`, `core/ocr.py` | YOLOv8n + our road objects model; TwinLiteNet road; EasyOCR |
| Tracking | `core/tracker.py`, `core/smoother.py` | same id per object; boxes moved smoothly at 30 fps |
| Distance | `core/distance.py`, `core/road_objects.py` | pinhole rule from box height; ground rule for potholes |
| Warnings | `core/warnings.py` | levels, codes, words, near-only boxes, on-road check |
| Lanes | `core/lanes.py` | lane change check from the road model's lane lines |
| Signs | `core/ocr.py`, `core/board_phrases.py`, `core/lights.py` | board reading and the English phrase to say; light colour |
| Incidents | `core/incidents.py`, `core/recorder.py` | hard jolt / sudden brake; saving the last 90 s |
| Videos | `core/video_jobs.py`, `core/processed_video.py`, `core/playlist.py`, `core/replay.py` | the processed video pipeline |
| Database | `storage/db.py` | SQLite file `server/data/driving_assistant.db` (12 tables, see `docs/index.html`) |
| Settings | `models/schemas.py` | every setting with default and checks |
| Pages | `static/camera/` | `index.html` + `process.js` (video page), `live.html` + `camera.js` (phone camera) |

**Models** (all on the server; phones and apps have none):
- `server/weights/yolov8n.pt`: COCO YOLOv8n (cars, people, lights, stop signs).
- `server/weights/road_objects.pt`: our YOLOv8n fine-tuned on free CC BY 4.0 datasets (potholes, speed
  breakers, 60+ road signs). Trained 2026-11-29: mAP50 0.78; stop sign 0.98, speed breaker 0.91, **pothole only 0.44**.
- `server/weights/twinlitenet.pth`: TwinLiteNet (drivable road + lane lines), MIT license.
- EasyOCR English + Urdu (downloaded into `server/weights/easyocr/` by `run_server.bat`, ~300 MB, not in git).

**Apps:** React (main) and Next.js (same screens, one route per screen) use `clients/shared`
(`DrivingAssistantClient`: REST + WebSocket + drawing). React Native uses `clients/shared` through Metro and
has a copy of `react-web/src/logic.js`. Flutter has its own client in Dart (`lib/client.dart`). Native
Android code: React Native `BeepModule.kt`, `ProcessedVideoView.kt` (download + VideoView); Flutter
`MainActivity.kt` (`da/beep` ToneGenerator channel).

---

## 3. Run, test, release

| What | How |
| --- | --- |
| Server | double-click `run_server.bat` (first start installs `.venv`: Python 3.12 needed; torch 2.14 cu126 if `nvidia-smi` exists, else CPU; requirements; easyocr; OCR models). `run_server.bat https` = port 8443 for phone sensors |
| React | `clients/react-web/run.bat` (http://localhost:5173) |
| Next.js | `clients/nextjs-web/run.bat` (http://localhost:3000; `run.bat rebuild` after code changes) |
| React Native | `clients/react-native/run.bat` (builds the APK with Gradle, installs on a USB phone) |
| Flutter | `clients/flutter_app/run.bat` (builds the APK, installs on a USB phone) |
| Server tests | `.venv\Scripts\python -m pytest server\tests` (about 200 tests) |
| JS tests | `cd clients && npm test` (shared, React, Next.js); `cd clients\react-native && npx jest`; format with `npm run format` in `clients` |
| Flutter tests | `cd clients\flutter_app && flutter test` and `flutter analyze` (only "deprecated material import" infos are expected) |
| APKs for phones | GitHub Releases page; on the team laptop also `demo_results/downloads/` served at `http://<laptop>:8000/downloads/` (Remote chat apps cannot send files over 30 MB) |

In an app's server box type `<laptop>:8000`; typing `<laptop>:8000/camera` opens the video page in the browser.
`<laptop>` is the Wi-Fi address `run_server.bat` prints (it changes when the Wi-Fi reconnects).

**GitHub:** `https://github.com/dev-zainkhan/driving-assistant-fyp`. `main` = this version; `old-main` =
the version before 2026-12-13 (kept as a backup). On the team laptop the working folder `D:\fyp-cld` is NOT
a git repo: `tools\make_github_copy.py` rebuilds `github-repo\` from scratch (it leaves out the database,
datasets, OCR models and the team's private notes), then commit and push there.

---

## 4. Hard rules (do not break them)

1. `docs/protocol.md` is the contract. If a message format changes, update it, `server/app/core/protocol.py`,
   `clients/shared`, the Flutter client and their tests in the same change. Keep `docs/index.html` and this file current.
2. Never block the asyncio event loop. Models and JPEG decoding run only in the inference thread
   (EasyOCR has its own thread; video file making has its own low-priority thread).
3. Never queue pictures: one slot per camera, the newest wins.
4. Never re-encode live pictures for viewers: forward the phone's JPEG and send boxes as JSON. (The processed
   video files are made once per chosen video, not per viewer.)
5. All coordinates sent to apps are 0..1 of the picture.
6. Every threshold is a setting (`models/schemas.py`, saved in SQLite `advanced_settings`), never a number in the rules.
   The app's Advanced screen shows only a few plain options (`SIMPLE_UI` in `storage/db.py`, asked by the team on
   2026-12-14 for drivers who are not technical); the other numbers have no screen: `GET /api/settings/advanced?all=true`
   lists them and `PATCH /api/settings` changes them.
   The Lane setup screen was removed from all apps on 2026-12-14 (team asked): lanes and horizons use their defaults.
   **Team settings (2026-12-14):** `server/team_settings.json` holds the team laptop's settings; every laptop writes it into
   its database on start once per version of the file (table `team_settings`). After changing settings on the team
   laptop run `.venv\Scripts\python server\tools\server_helper.py save-team-settings` and commit the file.
   **A changed default does NOT change an existing database**: add a migration in `storage/db.py` (see the
   `UPDATE advanced_settings ... WHERE value = <old default>` lines) when an old value must move.
7. Layout never changes: front big in the centre, left, right and back around it; every camera always shows its
   picture (`show_all_cameras`, asked by the team on 2026-12-13; the slides had black side slots without warnings).
   Tapping shows only two buttons: Windscreen (AR mirror) and Settings.
8. Client code is **JavaScript only** (no TypeScript), JSDoc where a type helps. Build new screens in React first,
   then copy to Next.js (`src/screens` + a route in `app/` + `ROUTES` in `src/DAProvider.jsx`), React Native and Flutter.
9. **Every function has a comment / docstring saying why it exists** (API functions name their method and URL). Keep it so.
   No dead code: remove what nothing uses.
10. Windows: use `pathlib`, give `.bat` files, not bash scripts.
11. PyTorch: `torch==2.14.0`, `torchvision==0.29.0` from `https://download.pytorch.org/whl/cu126` on NVIDIA. Never
    install cu128+ or torch newer than 2.14: the team laptop's GTX 1070 (Pascal) is dropped by newer builds.
    Check `torch.cuda.is_available()` before testing detection.
12. Run the tests (section 3) before saying something is done.

---

## 5. Settings that matter most

All in `GET /api/settings`, changed with `PATCH /api/settings` (every app's Settings screens do this).

| Setting | Meaning |
| --- | --- |
| `alerts.<object>.alert_at_m` | Detection and alerts distance (vehicles 20, people 6, ...). Also the distance within which a thing gets a **red box**; farther things get no box unless `show_far` |
| `voice`, `beep`, `volume`, `speech_speed`, `voice_gap_s`, `voice_repeat_s` | Voice and audio (apps and processed videos follow them) |
| `alerts.sign_boards.announce` | Speak sign boards (off by default) |
| `hfov_deg` (67) | Camera view across the LONG side of the picture (Samsung Galaxy A16 estimate, not measured); distance depends on it |
| `camera_height_m`, `horizon_y.<camera>` | For pothole / speed breaker distance; measure on the mounted phones |
| `road_filter`, `road_auto` | Road filtering by the road model; **off by default since 2026-12-14** (it hid real objects). The green road shape (`show_road`, `overlay.road`) was removed from the server and all apps on 2026-12-14; the model still gives lane lines for the lane change check |
| `ocr_top` (0.9), `ocr_fps`, `ocr_min_conf`, `ocr_min_height` | Sign board reading |
| `replay_uploads`, `show_all_cameras`, `show_far` | Processed videos as cameras; every slot always on; boxes on far things |
| `det_fps`, `cv_threads` (1), `torch_threads` (2) | Speed (front 15-17 checks/s on the GTX 1070 is accepted) |
| `brake_auto` (off), `incident_auto`, `sensor_brake` | Incidents: sudden brake from video is off (too many false alarms) |

---

## 6. Current state and what is open (2026-12-13)

Done and tested on the team laptop (MSI GS65, GTX 1070 Max-Q, Windows 11):
- Live cameras, processed video playlist with finished MP4s, sign boards in live and processed videos,
  near-only red boxes, beep on phones, every camera always on, incidents, lane change check, night vision.
- All four apps built: Flutter and React Native APKs (on GitHub Releases), React and Next.js.
- The backup videos are the user's WhatsApp videos (478x850, 30 fps); front and back were turned upright with ffmpeg.

Open / next:
1. **Distance accuracy is not measured.** It depends on `hfov_deg` (67 is an estimate for the Galaxy A16).
   Record a car/person standing at measured 5 m and 10 m, then set `hfov_deg` so the shown distance matches.
2. **Pothole model is weak (mAP50 0.44).** The user offered Pakistani road videos to label. Workflow:
   `server/tools/extract_frames.py` -> `prelabel.py` -> the user fixes labels into
   `datasets/pk_frames/labels_checked/<split>/` -> `build_road_objects_dataset.py` -> `train_road_objects.py`
   (**only after the user approves training**) -> `eval_map.py`. Datasets are not in git.
3. **Live camera size (640x360) is too small to read far sign boards**; processed videos (full size) read them well.
4. **Phone tests still to do:** the new APKs (beep, processed video player) were built but not tried on a phone
   by the assistant; phase B sensors (`run_server.bat https`) never tried in a car.
5. Lane change numbers need Pakistani videos with real lane changes.
6. Detection is 3-5x slower on battery: **always demo on the charger**.

---

## 7. How the team likes to work (important for an assistant)

- The user (Alishba) writes in **Roman Urdu**, English or Hindi script (speech to text). Answer **short and simple**,
  in Roman Urdu or English.
- Low usage limits: be quick, do not poll long jobs.
- **Ask before:** pushing to GitHub, deleting anything (send to the Recycle Bin, never hard delete), training a
  model, big downloads (say the size first), anything sent outside the laptop.
- Show the plan before building something big or visual; follow the user's decisions exactly.
- Do not break the old working version: big changes go on a branch first (`old-main` is the backup of the last main).
- Keep React, Next.js, React Native and Flutter in step when a feature changes.

---

## 8. History (short)

| Date | What |
| --- | --- |
| 2026-11-19 | Design (M0-M9), FastAPI server, YOLOv8n on GPU, phones as cameras, React + Next.js |
| 2026-11-20/22 | Settings, SQLite, voice, incidents (90 s recorder), Next.js back in step with React |
| 2026-11-27/29 | Phase 3 for the supervisor: road area (TwinLiteNet), lights, stop signs, night vision, sign boards (EasyOCR en+ur), own road objects model |
| 2026-12-09/10 | Incidents phase A/B, lane change check, speed work (cv/torch threads), battery warning |
| 2026-12-12 | React Native app; Flutter compiled; APKs |
| 2026-12-13 | Whole video processing per camera, playlist + backup videos, finished processed MP4s for phones (no lag), near-only red boxes, beep on phones, sign boards in processed videos, cleanup: one `run_server.bat`, `run.bat` per client, `docs/index.html`, every function commented, `main` replaced (old one in `old-main`) |
