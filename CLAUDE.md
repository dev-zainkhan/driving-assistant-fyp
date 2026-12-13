# Driving Assistant FYP: instructions for Claude Code

**New laptop or new session? Read `HANDOFF.md` first** (full status, setup steps, open problems and how the user likes to work).

Read these two files before you do anything:

1. `DESIGN.md`: the full design (requirements, architecture, WebSocket and REST formats, folder layout, build order M0 to M9).
2. `CONTEXT.md`: every decision made so far, the team, the laptop, what the supervisor needs, and a slide-by-slide summary of the presentation.

`Driving_Assistant_Presentation_constant_layout.pptx` holds the UI mockups. When `DESIGN.md` and the slides disagree about the UI, the slides win. When they disagree about anything technical, `DESIGN.md` wins.

## How to work

- Build in the order of `DESIGN.md` section 5.5 (M0, M1, M2, ...). Finish each step's check before starting the next. Tell the user which step you are on.
- Phase 1 (cars and people) is done. **Phase 3 (2026-11-27/28), at the supervisor's request:** done: automatic road area (TwinLiteNet, `server/app/core/road.py`; only vehicles on the road get boxes), traffic light colour (`lights.py`), stop signs, night vision for detection (`night.py`), sign boards read in English and Urdu (EasyOCR in its own thread, `ocr.py`, models in `server/weights/easyocr/`, download with `server/tools/download_ocr_models.py`), and our own fine-tuned YOLOv8n for potholes, speed breakers and road signs (`road_objects.py`, `server/weights/road_objects.pt`, built by `server/tools/build_road_objects_dataset.py` and `train_road_objects.py` from free CC BY 4.0 datasets in `datasets/`). Next: improve the models with Pakistani road videos (the user offered to collect and label). Workflow (2026-12-09): `server/tools/extract_frames.py` (one frame per 2.5 s, split by video into train/val/test, `datasets/pk_frames/groups.csv`) -> `prelabel.py` (road_objects.pt boxes at conf 0.25, YOLO, `--zip` for Roboflow/CVAT) -> the user fixes boxes and puts them in `pk_frames/labels_checked/<split>/` -> `build_road_objects_dataset.py` (never copies pk test; drops near-duplicates; repeats pothole pictures; lists few-picture classes in `few_images.txt`) -> `train_road_objects.py` (only after the user approves) -> `eval_map.py --data datasets/pk_frames --split test --labels-dir ...labels_checked/test`. Licenses: `datasets/*/LICENSE.txt`. Two models (detection + road segmentation) plus OCR, not one model.
- This machine runs Windows 11 with Python 3.12, and a GTX 1070 Max-Q (Pascal, sm_61). Use `pathlib` and give `.bat` scripts, not bash.
- PyTorch must be the CUDA build: `torch==2.14.0` and `torchvision==0.29.0` from `https://download.pytorch.org/whl/cu126`. Never install cu128 or newer, or any version past 2.14: they don't support this GPU. Check that `torch.cuda.is_available()` is True before you test detection.
- The user is Alishba. She builds the React frontend (`clients/react-web`) and the shared client (`clients/shared`). Both are plain **JavaScript** (no TypeScript): the team has not learned TypeScript. Write `.js`/`.jsx`, and use JSDoc comments where a type helps. Zain owns the Next.js frontend (`clients/nextjs-web`, Next.js 14 App Router, JavaScript); its first version was made by copying the React screens into `src/` and giving each screen its own route in `app/`. The server is shared by the team.
- Explain things in simple English. The user may write in Roman Urdu.

- **React Native (2026-12-12):** `clients/react-native` is a React Native CLI app (JavaScript, no TypeScript, owner Bilal in DESIGN.md). It uses `clients/shared` via Metro and a copy of `react-web/src/logic.js`: when React's logic changes, copy it there too. See its README.
- **Whole video files for demos (2026-12-13, git branch `video-processing`, not on `main`):** `/camera` is now the video processing page (the live phone camera page moved to `/camera/live.html`; typing `<address>/camera` in any app's server box opens it in the browser). It uploads videos from the phone (several, checked one by one) or picks them in `videos/`; `server/app/core/video_jobs.py` checks it in the inference thread when no live picture waits, then the page plays the original video with the saved boxes and an English report. `server/tools/video_job_report.py` makes picture sheets and `demo_results/REPORT.md`; `server/tools/render_result_video.py` makes phone-playable MP4s with boxes and spoken warnings (`demo_results/processed_videos/`). The result player speaks urgent warnings by the current Voice settings. API and database guide for the team: `docs/API_and_Database_Guide.md` (Word/PDF in `demo_results/docs/`). Live demo: server videos as cameras (`start_test_server.bat` or `POST /api/sources/files`); test mode plays the user's road videos `videos/demo/road_1..4.mp4` as front, back, right, left (`DEMO_VIDEOS` in `server_helper.py`; road_1 and road_2 were filmed sideways and turned upright with ffmpeg, the originals are WhatsApp videos of 2026-12-12 in the user's Downloads). See `docs/protocol.md` section 9.
- **Next.js is in step with React (2026-11-22):** the React screens were copied into `clients/nextjs-web/src` again (React `pages/` = Next.js `screens/`) and the routes `/settings/lane` and `/settings/advanced` were added. React stays the main app: build new screens in React first, then copy the changed files into Next.js and add a route in `app/` plus `ROUTES` in `src/DAProvider.jsx`.

## Hard rules for the code

- `docs/protocol.md` (copied from `DESIGN.md` sections 3.4 and 3.5) is the contract. If a message format changes, update that file, `server/app/core/protocol.py`, `clients/shared` and their tests in the same change.
- The backend must work with any client: WebSocket for live video and detections, REST/JSON for settings and incidents. Flutter and React Native will connect later without server changes.
- Never block the asyncio event loop. The YOLO model and JPEG decoding run only in the one inference thread.
- Never queue frames. Each camera has one slot and the newest frame wins. Drop stale frames.
- Never re-encode video on the server for viewers. Forward the phone's JPEG and send boxes as JSON. The client draws the boxes.
- All coordinates sent to clients are normalised to 0..1.
- Every threshold (detection fps, alert distance, confidence and so on) is a setting, never a hard-coded number inside the rules.
- Display runs at 30 fps. Detection fps: front 20, back 10, left 8, right 8. Some delay is fine.
- UI layout never changes: front is always big in the centre; left, right and back slots are always there. A slot is fully black unless that camera has a warning. There's no camera picker and no slot swapping. Tapping shows only two buttons: Windscreen (AR mirror) and Settings.
- Run `pytest` and the client tests (`npm test` in `clients/`) before saying a step is done. Format client code with `npm run format` in `clients/`.
