# Project context (everything decided so far)

Last updated: 2026-11-19. Written so that a new Claude Code session, or a new team member, knows everything without asking again.

## 1. The project in one paragraph

This is the final year project (FYP) of a team of 4: a **Driving Assistant** with 4 cameras (front, left, right, back) that detects objects and warns the driver. The presentation frames it as "AR guidance for drivers with low vision", so warnings are large, colour-coded and spoken aloud. There are **no real cameras and no road testing**. Four phones stand in for the cameras. Each phone opens a web page served by the laptop, picks a position, picks a road video from its gallery and presses Play. The page then sends frames to the laptop over WebSocket on the same Wi-Fi. The laptop runs YOLOv8n and sends video plus detections to the dashboard apps.

## 2. Deadline and supervisor

- **Supervisor check: Monday 2026-11-23.** A realistic target for then is DESIGN.md milestones M0 to M4 plus the React live view (part of M5). Backup mode (M6) is the safety net if the Wi-Fi misbehaves.
- The supervisor requires the "camera node" architecture: phones as cameras that send frames to the server.
- The supervisor said some delay is acceptable.
- The university gave no document template, so the design uses the standard FYP structure (Introduction, SRS, SDS, implementation plan, testing, references).
- Still open: whether the Next.js dashboard also has to be shown working on Monday (asked as a comment in the design doc).

## 3. Team

| Member | Frontend | Notes |
| --- | --- | --- |
| Alishba (user) | React JS (JavaScript, no TypeScript) | Also owns the shared JavaScript client library (`clients/shared`) |
| Zain | Next.js | |
| Bilawal | Flutter | Later, not now |
| Bilal | React Native | Later, not now |

For now the focus is only the **React and Next.js** frontends. The backend must stay client-agnostic so Flutter and React Native can connect later without changes.

## 4. Hardware and software on the server laptop

- MSI GS65 Stealth Thin 8RF: Intel i7-8750H, 16 GB RAM, NVIDIA GTX 1070 Max-Q 8 GB (Pascal, compute capability 6.1), Windows 11.
- Python 3.12. `ultralytics` is installed, but **the installed PyTorch is CPU-only**. Replace it with:
  ```
  pip uninstall -y torch torchvision torchaudio
  pip install torch==2.14.0 torchvision==0.29.0 --index-url https://download.pytorch.org/whl/cu126
  ```
  PyTorch's CUDA 12.8+ builds dropped Pascal GPUs, and 2.14 is the last release with cu126 wheels (PyTorch notice, Sept 2026).
- Keep the laptop on power and in best-performance mode during demos. Allow Python through the Windows Firewall on Private networks.
- Prefer a 5 GHz router over a phone hotspot. 4 streams x 30 fps x 640x360 JPEG come to roughly 40 to 50 Mbit/s (an estimate).

## 5. Technical decisions (treat as the spec)

| Topic | Decision |
| --- | --- |
| Server | Python + FastAPI + Uvicorn, runs locally on the laptop |
| Model | YOLOv8n pretrained on COCO, FP32, on CUDA |
| Phase 1 classes | Car and person only (other vehicles optional) |
| Camera input | Phone browser page plays a gallery video, grabs frames with a canvas, sends ~640x360 JPEG at 30 fps over WebSocket |
| Backup | The server can read video files directly as fake camera streams |
| Display rate | 30 fps |
| Detection rate | Front 20, back 10, left 8, right 8 fps; always use the latest frame, drop stale ones |
| Smoothing | A lightweight tracker (ByteTrack) plus box prediction between detections |
| Transport | WebSocket for live video and detections; REST/JSON for settings and incidents |
| Warnings | Based on estimated distance in metres (pinhole estimate), colour levels as in the slides |
| Phase 3 (2026-11-27) | Supervisor asked: find road boundaries automatically, boxes only on vehicles inside the road, read and detect road signs (Urdu boards too), red/green lights. Plan agreed with the user: two models we train or fine-tune (YOLOv8n detection + TwinLiteNet road), done in parts. Done by 2026-11-29: road area, light colour, stop sign, night vision, sign board OCR (English + Urdu), own model for potholes / speed breakers / road signs (trained 2026-11-29 on 8,700 free pictures, 65 classes, 50 rounds: mAP50 0.78 overall, stop sign 0.98, speed breaker 0.91, pothole only 0.44; next: Pakistani pothole and sign pictures). Pitch deck: docs/pitch/Driving Assistant Pitch - Real News.pptx (v6 style + slide 2 with real news screenshots about poor eyesight: ProPakistani Jul 2025 Sindh truck drivers, Daily Pakistan Dec 2024 blind man licence, ProPakistani Oct 2026 Lahore eyesight and colour blindness tests, Dawn Jul 2026 truck kills three bikers; NO fog (product is for visually impaired and normal drivers); user then kept only 2 news (Sindh truck drivers + Dawn Karachi bikers) and slide 2 links them: news -> "Cannot see well" -> our animation -> news, made by tools/pitch/link_news.ps1; user did NOT want a newspaper-style deck; Pakistani 3D street; user wants it short and Pakistan-only; teacher rejected the older feature-list decks; sources in tools/pitch). 2026-12-08: user asked for a NEW professional deck from scratch: docs/pitch/Driving Assistant Pitch - Professional.pptx, 9 slides, dark slate theme, built by tools/pitch/make_pitch_pro.js + animate.ps1; news: CarBase Jul 2025 Sindh truck drivers + ABC News Apr 2023 driver with lost side vision killed a cyclist; flow: news -> 4 problems -> problem GIFs -> how it works -> problem/solution map -> solved GIFs -> prototype -> thank you. User rejected it (3D animations look fake, too much text) and explained the product: for drivers with PERIPHERAL VISION LOSS and NIGHT BLINDNESS; warns about approaching cars and people, traffic signals, sign boards, potholes and speed breakers. New deck docs/pitch/Driving Assistant Pitch - Vision.pptx (2026-12-08): no 3D; news = ABC Apr 2023 peripheral-vision crash + Bloom Pakistan Oct 2026 Lahore night blindness tests; simulated views + REAL detections from our models on real video/photos made by tools/pitch/real_demo.py and real_signal.py (pro/real/*.gif). User rejected that too: do NOT write "real accident / real news / real roads" on slides, design must look clearly different, and NO technical content (no cameras/server/models/how it works) since the audience is users. Current deck: docs/pitch/Driving Assistant Pitch.pptx (7 slides, white design, benefits only), built by tools/pitch/make_pitch_vision.js + animate.ps1; Vision and Professional decks sent to Recycle Bin |
| Frontends | React is the main app. Next.js was paused on 2026-11-20 and brought back in step with React on 2026-11-22 (same screens, plus routes /settings/lane and /settings/advanced) |

## 6. Phases

1. **Basic (now):** 4 camera nodes, streaming, car and person detection, tracking, warnings, constant dashboard in React and Next.js, file backup mode.
2. Settings screens, spoken alerts, system check and status, incident saving (last 90 s from all 4 cameras), AR mirror.
3. Traffic lights, stop signs, potholes, speed breakers, road signs, speed limits.
4. Night vision, top-down "Tesla view", Flutter and React Native apps.

## 7. Presentation summary (Driving_Assistant_Presentation_constant_layout.pptx, 49 slides)

**Live view layout (slides 16 to 23).** Landscape screen. (2026-11-20: Alishba asked for wider side slots: now left/right about 18%, front/back about 64% wide, front 66% and back 34% tall; boxes have no text.)
- Left camera: a tall strip on the left edge, about 13% of the width, full height.
- Front camera: centre top, about 72% wide and 70% tall.
- Back camera: centre bottom, under the front view, about 72% wide and 28% tall.
- Right camera: a tall strip on the right edge, about 13% wide.

Each slot has a round badge (L, F, R, B), and the front badge has a blue dot. The side and back slots are black when nothing is near. When something is near, the slot shows that camera's video with an orange pill ("Car", "Car behind") and the near object boxed in orange. Both sides, or all three, can be on at once, and the layout never changes.

**Colours (slide 3).**
- Orange: near, warn now.
- Yellow: a little near.
- White: far away, just tracked.
- Blue: traffic signs and sign boards.

Every warning is also spoken, with direction and distance.

**Tap menu (slide 17).** Tapping shows only two buttons: the windscreen (AR) mirror and Settings.

**AR mirror (slide 18).** The view is flipped left to right so it reads correctly on the glass.

**Setup screens.**
- Start (slide 5): one big "Start Driving Assistant" button.
- Vision type (slides 6 to 13): pick any of peripheral vision, night blindness or night vision.
- System check (slide 14): checks the 4 cameras, the server and the speaker.
- Camera not found (slide 15): also announced aloud, with a Try again button.

**Alert screens (slides 24 to 28).**
- Pothole: coloured by distance.
- Person crossing: the person is orange, other road users white.
- Red light: a red banner at the top left saying "Stop, wait for green", read aloud.
- Road sign: blue box and blue banner with the text and distance, read aloud.
- Speed limit (40 km/h) and speed breaker (14 m ahead): shown together in one blue banner.

**Night vision (slides 29 and 30).** The image is brightened, and every object gets a thick labelled box with its distance. It turns on automatically for night blindness.

**Tesla view (slides 31 to 33).** A top-down road with your car in the middle and the detected objects around it. It has a Day/Night switch and is turned on from the tap menu.

**Settings (slide 34).** Three cards: voice and audio, detection and alerts, and system (which opens Saved incidents).

**Detection and alerts (slide 35).** One row per object, each with Detect, Announce, Alert at (in metres, with minus and plus buttons) and Show text. The recommended values are below, and a "Reset to recommended" button restores them.

| Object | Alert at | Notes |
| --- | --- | --- |
| Vehicles | 20 m | Safety |
| People | 6 m | Safety |
| Traffic lights | 15 m | Safety |
| Traffic signs | 17 m | Show text on |
| Speed breakers | 14 m | |
| Potholes | 20 m | |
| Sign boards | 6 m | Announce off, show text on |

**System status (slide 44).** Shows the cameras, the server and audio, with a reload button.

**Incidents (slides 45 to 48).**
- The system always keeps the last 90 seconds from all 4 cameras.
- After a sudden brake, a jolt or a manual save, those 90 seconds are saved and a notice appears.
- The incident list shows the front picture, the cause, and the date and time. There's no limit.
- Playback shows all 4 clips together, with the incident mark on the timeline and the warnings given before it.
- Videos can't be watched while driving.
- Nothing about the driver is stored and there's no login.

## 8. Useful open-source references (details and links in DESIGN.md section 7)

- **Ultralytics track mode:** `model.track(persist=True, tracker="bytetrack.yaml")`.
- **Roboflow supervision / trackers:** ByteTrack.
- **Websocket CAM (umercodez):** binary JPEG over WebSocket, the same idea as our camera node.
- **HomeVision:** FastAPI + YOLOv8 with several cameras.
- **OpenADAS** and **Copilot:** warning ideas (time to collision, signs, top view).
- **people-tracking-cv:** canvas box overlay in Next.js.
- **Pothole datasets and weights** (Roboflow, Hugging Face): for phase 3.

## 9. Files in this folder

| File | What |
| --- | --- |
| `CLAUDE.md` | Short rules for Claude Code |
| `CONTEXT.md` | This file |
| `DESIGN.md` | The full design document (also kept as a shareable Claude Doc) |
| `Driving_Assistant_Presentation_constant_layout.pptx` | UI mockups and demo slides |
