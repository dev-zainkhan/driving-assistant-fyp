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

## 3. What is done (status on 2026-12-09)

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
- **Apps:** React (main), Next.js (kept in step with React), Flutter (has all phase 3 features, 12 tests pass).
- **Pitch deck:** `docs/pitch/Driving Assistant Pitch.pptx` (7 slides). See section 7 for the rules the user gave.

## 4. Open problems / next steps

1. **Detection got slow:** in the last run (2026-12-08, backup mode, 4 cameras on `videos/abc.mp4`) each camera got only
   **2 to 3 detections per second** instead of ~18 on the front camera before. GPU was only 26% busy, laptop on charger,
   turning OCR off did not help, the server process used ~1.7 CPU cores. Suspects: CPU work inside the inference loop
   (road model, road_objects model, JPEG decode in backup mode) or GIL contention. Not fixed yet. Use
   `server/tools/bench_detector.py` and `/api/status` (det_fps, infer_ms) to investigate.
2. **Pothole accuracy is weak (0.44).** The user offered to collect and label Pakistani road videos and pictures.
3. Keep Next.js and Flutter in step with React when screens change.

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
6. Run: `start.bat` (server + dashboard) or `run_server.bat`. Fake cameras: `run_fake_cameras.bat`.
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
| `server/app/core/` | detector, scheduler, warnings, road, lights, night, ocr, road_objects, protocol |
| `server/tools/` | dataset build, training, OCR download, fake cameras, benchmarks |
| `clients/shared` | shared JS client (WebSocket + REST) |
| `clients/react-web` | main React dashboard |
| `clients/nextjs-web` | Next.js copy of the React screens |
| `clients/flutter_app` | Flutter app |
| `docs/protocol.md` | message formats (the contract) |
| `docs/pitch/` | the current pitch deck |
| `tools/make_github_copy.py` | rebuilds `github-repo/` for GitHub |
| `videos/` | test road videos (`abc.mp4`, `test/front.webm` ...) |
