# HANDOFF: start here (for Claude Code on a new laptop)

You are taking over the **Driving Assistant** final year project from another Claude Code session.
Read this file fully, then `CLAUDE.md`, `CONTEXT.md` and `DESIGN.md`. Then set up the project
(section 5) and tell the user what state it is in. Last update: 2026-12-09.

## 1. What the project is (simple words)

An app that helps people who **do not see well while driving**: mainly people with **peripheral (side) vision loss**
and **night blindness**. Four phones act as cameras (front, back, left, right). They send video to a laptop server.
The server finds and reads things on the road and the dashboard **warns the driver** with colour and **voice**:

- approaching cars, bikes, buses and **people** (with distance, e.g. "Car ahead, 6 m", "Car on the left")
- **traffic lights** and their colour (red / yellow / green)
- **stop signs and road signs**
- **sign boards**, read aloud in **English and Urdu**
- **potholes and speed breakers**
- **night vision**: dark frames are brightened before detection

The main UI rule: front camera big in the centre, left / right / back slots always there and black unless they have
a warning. Tapping shows only two buttons: Windscreen (AR mirror) and Settings.

## 2. Team

| Member | Owns |
| --- | --- |
| Alishba | React web app (`clients/react-web`, main app) and shared JS client (`clients/shared`). Plain JavaScript, no TypeScript. |
| Zain | Next.js app (`clients/nextjs-web`). GitHub account `dev-zainkhan`. |
| Bilawal | Flutter app (`clients/flutter_app`) |
| Bilal | React Native (later) |

The server (`server/`, Python FastAPI) is shared by everyone.

## 3. What is done (status on 2026-12-10)

- **Phase 1 (done):** phones stream video over WebSocket, YOLOv8n on the GPU in one inference thread, newest frame wins
  (no queues), boxes sent as JSON with 0..1 coordinates, tracker + smoothing, distance-based warnings, REST settings and
  incidents, backup mode that plays video files as fake cameras, system check screen, voice alerts.
- **Phase 3 (done, asked by the supervisor):**
  - road area with TwinLiteNet (`server/app/core/road.py`): only vehicles on the road get boxes
  - traffic light colour (`lights.py`), stop signs
  - night vision (`night.py`)
  - sign boards in English + Urdu with EasyOCR in its own thread (`ocr.py`)
  - our own fine-tuned YOLOv8n `server/weights/road_objects.pt` for potholes, speed breakers and 60+ road signs
    (built by `server/tools/build_road_objects_dataset.py` + `train_road_objects.py` from free CC BY 4.0 datasets)
- **Model result (trained 2026-11-29, 50 epochs, ~8,700 pictures, 65 classes):** mAP50 0.78 overall, mAP50-95 0.67.
  Stop sign 0.98, speed breaker 0.91, **pothole only 0.44 (weak)**.
- **Fixes after the clean-picture test (2026-12-09):** OCR letter fixes and fuzzy matching of board words
  (`board_phrases.py`, `ocr_fuzzy_max`); a road sign next to a board takes the board's words (`apply_board`); the same
  object from both models is merged (`merge_duplicates`); per-camera `horizon_y` (default 0.45, **measure it on the
  mounted phone**); a smaller road margin for people (`people_road_side` / `people_road_below`).
- **Incident detection, phase A (video only, 2026-12-09):** `server/app/core/incidents.py`.
  - The phones send only video, so the car's movement is measured from the front picture in its own thread
    (`MotionWorker`, newest picture wins). The inference thread only makes a small grey copy (~0.15 ms).
  - **Hard jolt saves by itself** (`incident_auto`): the whole picture jumps up/down (`cv2.phaseCorrelate`, ~0.45 ms per
    picture). A jolt just after a pothole / speed breaker within 8 m is ignored unless it is very big. Measured on
    22 minutes of normal dashcam video: 0 false jolts; 30 of 30 made-up jolts found.
  - **Sudden brake is OFF** (`brake_auto` = false) until phase B: the speed read from the video (optical flow, ~2.9 ms)
    gave ~22 false brakes an hour, and no threshold brought it under 1 an hour without missing most real brakes. While
    it is off the optical flow does not run. Turn on only for tests.
  - The save waits `incident_after_s` (5 s) and uses the existing 90 s recorder; the `incident` message has an optional
    `peak` field (what was measured). All rules are Advanced settings, group "Incidents"; see `docs/protocol.md` section 6.
  - Measure the rules on videos: `server/tools/eval_incidents.py <videos> --kind normal|brake|pothole --horizon 0.72
    --synthetic 10 --flat-model --json out.json` (or `--labels clips.csv` with lines `path,kind[,start,end]`).
    It always measures brakes too. Results of 2026-12-09 are in section 4.
  - Live speed (4 cameras on `videos/abc.mp4`, GPU): front 19.0 checks/s with incidents off, 18.5–19.0 with them on;
    left 8, right 8, back 10. No GIL slowdown from the motion thread.
- **React Native app (2026-12-12, `clients/react-native`):** React Native CLI 0.89 (not Expo), plain JavaScript.
  Uses `clients/shared` through Metro (`metro.config.js`), `src/logic.js` is a copy of `react-web/src/logic.js`.
  Native packages: react-native-svg (boxes), react-native-tts (voice), async-storage (server address). Same screens
  as React except demo screens; no beep, no picture brightening. 28 Jest tests + `npm run bundle:check` (Metro
  bundle) pass. **Not built as an APK or run on a phone yet** (the first Gradle build downloads 1-2 GB). Not an npm
  workspace (React Native dislikes hoisting): `npm install` inside the folder; `run_tests.bat` runs its tests.
- **Lane change check (2026-12-10, asked for drivers with weak side vision):** `server/app/core/lanes.py` uses the road
  model's lane lines (they were thrown away before; no extra model, no extra time). Moving into the left/right lane ->
  that side's camera and the back camera are checked -> front warning `LANE_LEFT`/`LANE_RIGHT`: red "Car on left, stay
  in lane" or blue "Moving into left lane, left is clear", shown as a banner in the middle and spoken. Tests:
  `tests/test_lanes.py`. Only checked on `videos/abc.mp4` (a one-lane road: 3 false alarms at junctions/turns, fixed
  with the lane-width and crossing checks, now 0) and on drawn lane changes. **Needs Pakistani road videos with real
  lane changes** to set the numbers (Advanced group "Lane change"). Flutter has the banner and voice but is not compiled.
- **Fix of 2026-12-10 (found by the feature test):** a camera that went offline kept its old pictures in the 90 s
  recorder, so a save made the videos minutes long (273 s seen) and took very long. Now a save takes only the last
  `record_seconds` (test `test_a_camera_that_went_offline_does_not_stretch_the_videos`).
- **Work of 2026-12-09/10 (KAAM 1-8):**
  - **Incident save in the background** (`server/app/core/recorder.py`): the 90 s x 4 cameras snapshot (~58 MB, new
    lists sharing the phones' JPEG bytes) is taken at once on the event loop; one writer thread at idle priority encodes
    the cameras one after the other (~230 s for 4 x 90 s). At most one incident waits; a third is dropped (log
    "dropped, save in progress"). New optional message `incident_detected` (`status` saving / queued / dropped) goes out
    at once; the old `incident` follows when written. Front checks/s while saving: 16 -> 15 on a hot laptop (the save
    itself costs ~1/s; the 18 target was missed because the hot laptop gave only 16 without a save). Pinning the writer
    to one CPU did not help.
  - **Own car in the side cameras:** `side_camera_facing` rear (default) / forward, own-car area x 0-0.35 (left camera)
    / 0.65-1 (right), y 0.1-1; a box is dropped only if 80% of it is inside (`ignore_min_inside`). **Defaults, measure
    on the mounted phones.**
  - **Lane setup** in React, Next.js and Flutter: per-camera horizon line (drag or slider) and camera height; default
    0.45 until set. Test `server/tests/test_horizon.py` checks its effect on pothole distance.
  - **Rickshaw** (tools only, no training): new last class id 65 in the dataset builder, `--classes rickshaw` in
    `prelabel.py` (starting boxes from COCO car/bus/truck, `--coco-model weights\yolov8n.pt`), vehicle class in
    protocol, shared client and Flutter, real height 1.8 m. Found only after `road_objects.pt` is retrained with it.
  - **Phase B code** (not yet tried on a phone): camera page sends `motion` (devicemotion + GPS speed) on HTTPS;
    server parses it (bad values dropped quietly); hard jolt from `jolt_g` / `crash_g`; sudden brake from the phone's
    accelerometer or GPS (`sensor_brake`, on) while `brake_auto` (video) stays off. HTTPS: `run_server.bat https`
    (port 8443, certificate from `server/tools/make_cert.py`, uses Git's openssl); plain http on 8000 stays default.
  - **Flutter:** handles `incident_detected`, `peak` text, track id / conf / predicted, protocol version check,
    rickshaw. **Not compiled or tested here: no Flutter SDK on this laptop.**
- **Apps:** React (main), Next.js (kept in step with React), Flutter (has all phase 3 features; 12 tests passed before
  2026-12-09, the new code is not yet run).
- **Pitch deck:** `docs/pitch/Driving Assistant Pitch.pptx` (7 slides). See section 7 for the rules the user gave.

## 4. Open problems / next steps

0. **The 2-3 checks/s problem is the laptop running on battery (found 2026-12-10).** On battery the GPU is held
   to its power limit (P5, ~10 W, throttle reason 0x24) and every model is 3-5x slower: backup mode gave ~4 checks/s
   on every camera, 4 phones (`fake_camera.py --all`) 1.5-2.5. On the charger the same test gives front 15, left 8,
   right 8, back 10. **Always run the demo on the charger** (Windows power mode Best performance helps too).
   Since 2026-12-10 the server reports it (`power` in `/api/health` and `stats`, a log warning) and the React /
   Next.js system check and System status screens say "Laptop on battery ... Plug in the charger." Flutter does not show it yet.
1. **Detection speed in backup mode (KAAM 4, 2026-12-10).** The 2-3 checks/s of 2026-12-08 could not be made again:
   with 4 cameras on `videos/abc.mp4`, backup mode and the dashboard open, today's numbers were front ~14, left 8,
   right 8, back 10. Measured cause of the front camera's shortfall: the one inference thread is busy 100% of the time
   (per second: YOLO ~580 ms, road model ~180 ms, road_objects model ~120 ms, JPEG decode ~50 ms). One YOLO call of 3
   pictures takes ~23 ms alone but ~45 ms inside the server, because OpenCV and torch each start one CPU thread per
   CPU (12) and fight the 4 video readers. **Fix:** new settings `cv_threads` (1) and `torch_threads` (2), set when the
   server starts (in `create_app`, before any other thread; set later inside the inference thread it did not help): front
   12-15 (5 runs) -> 15-17 (3 runs), others unchanged. Also removed `half=False` from the YOLO calls (ultralytics 8.4
   printed a warning on every call, ~20 lines/s). Tried and did NOT help: road model in its own thread (front 10, it
   fights YOLO for the GPU and the GIL; reverted), `imgsz` 480, a shorter GIL switch interval, OCR off. Still below 20
   on the front: the next step would be fewer road model runs (`road_fps`) or a faster model (TensorRT), a decision
   for the team. **Decision (user, 2026-12-10): 15-17 checks/s on the front is good enough; no more speed work.** If 2-3 checks/s ever comes back, note the laptop's power mode and temperature and what else runs.
2. **Pothole accuracy is weak (0.44).** The user offered to collect and label Pakistani road videos and pictures.
3. Keep Next.js and Flutter in step with React when screens change.
4. **Saving an incident (done 2026-12-09, KAAM 1):** one camera at a time at idle priority, see section 3. Still open:
   on a hot laptop the front camera is at ~15-16 checks/s with or without a save (target 18-20), see item 1.
5. **Incident rules need real clips:** none of our videos has a real hard brake or a pothole / speed breaker hit.
   Needed: 10+ hard brake clips (30–60 km/h to a stop) and 10+ pothole / speed breaker clips, plus a CSV
   `path,kind,start,end` for `eval_incidents.py`.
6. **Phase B (code done 2026-12-09, needs a real phone in a car):** check that the phone browser gives devicemotion
   and GPS speed on our self-signed HTTPS page (`run_server.bat https`), set `sensor_axis_sign`, and tune `jolt_g` /
   `crash_g` on real roads. See `docs/protocol.md` section 6 ("What could not be tested here").
7. **Lesson: a changed default does not change an existing database.** `advanced_settings` keeps the value saved when the
   server first ran. On 2026-12-09 an old `motion_cut_response` (0.05) in this laptop's DB made every video loop a
   "hard jolt"; fixed by hand. After changing a default, check the DB too.

## 5. Set up on this laptop (Windows)

1. Install **Python 3.12** (tick "Add to PATH"), **Node.js 20+**, and **Git**.
2. In the project folder run `setup.bat` (creates `.venv`, installs PyTorch, server packages, EasyOCR models ~300 MB,
   dashboard packages). It picks the GPU build if `nvidia-smi` exists.
3. **PyTorch rule:** use `torch==2.14.0` and `torchvision==0.29.0`. GPU: from `https://download.pytorch.org/whl/cu126`.
   Never install cu128 or newer, or torch newer than 2.14 (the original laptop has a GTX 1070 / Pascal and newer builds
   drop it). On another GPU, check `torch.cuda.is_available()` is True before testing detection.
4. Weights in `server/weights/`: `yolov8n.pt`, `road_objects.pt`, `twinlitenet.pth` are in the repo. EasyOCR models are
   downloaded by `setup.bat` (or `server\tools\download_ocr_models.py`).
5. Datasets (`datasets/`) are **not** in the repo (too big). Only needed to retrain; the build script downloads them.
6. Run: `start.bat` (server + dashboard) or `run_server.bat`. **Double-click (2026-12-12):** `start_server.bat` (phones; prints server + phone camera links, laptop and Wi-Fi), `start_test_server.bat` (videos; prints the server link), `stop_server.bat`, `start_nextjs.bat` (builds only if there is no build; `nextjs.bat rebuild` after code changes; opens the browser), `stop_nextjs.bat`. They call **`server.bat`** `normal` (phones; prints the camera page links for this laptop and the Wi-Fi), `test` (abc.mp4 front + test videos as the 4 cameras; prints the server link), `stop` (ends whatever listens on port 8000); no option = menu. Helper: `server/tools/server_helper.py`. Fake cameras: `run_fake_cameras.bat`.
7. Tests: `run_tests.bat`, or `pytest` in `server/` and `npm test` in `clients/`. Format client code with
   `npm run format` in `clients/`.
8. Before a big download, tell the user the size, run it in the background, and do not keep waiting on it.

## 6. Hard rules for code (also in CLAUDE.md)

- `docs/protocol.md` is the contract. If a message changes, update it, `server/app/core/protocol.py`, `clients/shared`
  and their tests together.
- Never block the asyncio loop; models and JPEG decoding only in the inference thread.
- Never queue frames; one slot per camera, newest wins. Never re-encode video for viewers.
- Coordinates to clients are 0..1. Every threshold is a setting, never hard-coded.
- Detection fps: front 20, back 10, left 8, right 8. Display 30 fps.
- Client code is **JavaScript only** (no TypeScript). Build new screens in React first, then copy to Next.js
  (`src/screens` + a route in `app/` + `ROUTES` in `src/DAProvider.jsx`), and to Flutter.
- Use `pathlib` and give `.bat` scripts, not bash.

## 7. How the user likes to work (important)

- The user writes in **Roman Urdu** or English. Answer in **simple** Roman Urdu or English, short.
- The user has **low usage limits**: be quick, do not wait on long jobs, do not poll.
- **Show the plan first and wait for approval** before building something big or visual (the user said: show me what
  you are doing first, implement only after I approve).
- Do not overwrite the user's own edits (for example in PPT files): work in a copy, swap only after approval, and send old
  files to the **Recycle Bin**, never hard delete.
- Ask before pushing to GitHub or sending anything outside.

### Pitch deck rules the user gave (after several rejected versions)

- Professional and **short**, very little text, a clean **white** design (dark designs were rejected as "same as before").
- **No technical content** for the audience: no cameras/server/AI-model/"how it works" slides. Only what the driver gets.
- **Do not write** words like "real accident", "real news", "real roads" on the slides.
- **No 3D cartoon animations** (rejected as fake). Use pictures of our app working on road video/photos.
- One or two news cutouts are fine, shown with place and year only. Current ones:
  ABC News Apr 2023 (driver with lost side vision killed a cyclist, Australia) and Bloom Pakistan Oct 2026
  (Lahore CTO proposes night blindness tests for drivers).
- No "low cost" claims, no "next steps" slide, last slide is just "Thank you".
- Deck builder: `tools/pitch/make_pitch_vision.js` (pptxgenjs) + `tools/pitch/animate.ps1` (PowerPoint COM adds fade/zoom
  animations from shape names `anim:<group>:<effect>`). Demo pictures/GIFs: `tools/pitch/real_demo.py`,
  `tools/pitch/real_signal.py` (output in `tools/pitch/pro/real/`).

## 8. Where things are

| Path | What |
| --- | --- |
| `server/app/core/` | detector, scheduler, warnings, road, lights, night, ocr, road_objects, protocol, incidents, recorder |
| `server/tools/` | dataset build, training, OCR download, fake cameras, benchmarks |
| `clients/shared` | shared JS client (WebSocket + REST) |
| `clients/react-web` | main React dashboard |
| `clients/nextjs-web` | Next.js copy of the React screens |
| `clients/flutter_app` | Flutter app |
| `docs/protocol.md` | message formats (the contract) |
| `docs/pitch/` | the current pitch deck |
| `tools/make_github_copy.py` | rebuilds `github-repo/` for GitHub |
| `videos/` | test road videos (`abc.mp4`, `test/front.webm` ...) |
