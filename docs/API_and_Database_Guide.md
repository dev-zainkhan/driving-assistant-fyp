# Driving Assistant: API and database guide

2026-12-13 · Server: FastAPI on the MSI laptop, port 8000 · Database: SQLite

## 1. The big picture

The server runs on the laptop. Every app (React web, Next.js, React Native, Flutter) and the phone camera page talk to it in two ways:

- **REST API (JSON over HTTP):** for things that happen once in a while: read or change settings, list and play incidents, start test videos, upload and process whole videos. Base address: `http://<laptop-ip>:8000`, e.g. `http://192.168.1.2:8000`.
- **WebSocket:** for live things that never stop: phone cameras send pictures (`/ws/camera/{position}`), and apps receive pictures, boxes and warnings (`/ws/viewer`).

Where the API code is:

| Part | File | What it holds |
| --- | --- | --- |
| REST routes (server) | `server/app/api/rest.py` | One Python function per API |
| Camera WebSocket (server) | `server/app/api/ws_camera.py` | Receives phone pictures |
| Viewer WebSocket (server) | `server/app/api/ws_viewer.py` | Sends pictures, boxes, warnings to apps |
| Pages (server) | `server/app/main.py` | `/`, `/app`, `/camera`, `/debug` |
| Shared JS client | `clients/shared/src/client.js` | `DrivingAssistantClient`: one JS function per API, used by React web, Next.js and React Native |
| Flutter client | `clients/flutter_app/lib/client.dart` | The same functions in Dart |
| Phone camera page | `server/app/static/camera/live.html` + `camera.js` | Sends the phone camera to `/ws/camera/...` |
| Video processing page | `server/app/static/camera/index.html` + `process.js` | Upload, process and play whole videos |
| The contract | `docs/protocol.md` | Exact message formats; change it together with the code |

**Errors** always look the same: `{"error": {"code": "NOT_FOUND", "message": "incident 99 not found"}}`.

**Try any API in the browser:** open `http://localhost:8000/docs` (FastAPI makes this page by itself). You can press "Try it out" on every route.

## 2. REST APIs, one by one

Columns: the HTTP method and path, what it does, the Python function in `rest.py`, the JS function in `clients/shared` (Flutter uses the same name in `client.dart`), and the screens that use it.

### 2.1 Server health and information

| API | What it does | Server function | Client function | Used where |
| --- | --- | --- | --- | --- |
| `GET /api/health` | Is the server alive? Returns `status`, GPU (`device`), model, detector state (`ready`, `loading`, `stalled`...), protocol version and laptop battery (`power`) | `health()` | `getHealth()` | Start screen of every app (checks the address before starting), System check (setup), System status screen; React Native and Flutter setup screens |
| `GET /api/meta` | Lists camera positions, object classes, warning codes and the protocol version, so apps do not hard-code them | `meta()` | `getMeta()` | Ready in the client for new apps; no screen calls it today |
| `GET /api/status` | Each camera: online or offline, pictures per second in, checks per second, delay in ms, source (phone or file) | `status()` | `getStatus()` | Phone camera page (`camera.js`), Flutter; the apps get the same numbers live from the `stats` WebSocket message |
| `GET /api/database` | Rows in every database table, e.g. `{"tables": {"incidents": 6, ...}}` | `database_summary()` | `getDatabaseSummary()` | For the demo, to show the database is real: open it in a browser |

### 2.2 Settings

| API | What it does | Server function | Client function | Used where |
| --- | --- | --- | --- | --- |
| `GET /api/settings` | All settings as one JSON object (voice, beep, volume, alerts per object, cameras, lane areas, advanced numbers) | `get_settings()` | `getSettings()` | `useDrivingAssistant` hook (React, Next.js, React Native) when the app opens; video processing page (for the sounds) |
| `PATCH /api/settings` | Change only some settings, e.g. `{"volume": 0.6}` or `{"alerts": {"people": {"alert_at_m": 8}}}`. Checks the values, saves them in the database and sends the new settings to every connected app | `patch_settings()` | `patchSettings(patch)` | Settings, Voice and audio, Detection and alerts, Vision type, Lane setup, Advanced screens (all apps) |
| `POST /api/settings/alerts/reset` | "Reset to recommended" on Detection and alerts: every alert distance back to the recommended one | `reset_alerts()` | `resetAlerts()` | Detection and alerts screen |
| `GET /api/settings/advanced` | The fine-tuning numbers with value, default, min, max, step, unit, group and a plain-English description | `advanced_settings()` | `getAdvancedSettings()` | Advanced settings screen (`AdvancedPage.jsx`, React Native `TuningScreens.jsx`, Flutter `advanced_screen.dart`) |
| `POST /api/settings/advanced/reset` | Every fine-tuning number back to its default | `reset_advanced()` | `resetAdvanced()` | Advanced settings screen, "Reset" button |

PATCH errors (status 400): `UNKNOWN_SETTING`, `UNKNOWN_OBJECT`, `NOT_EDITABLE` (model and device cannot be changed from an app), `INVALID_SETTING` (e.g. volume above 1).

### 2.3 Saved incidents

| API | What it does | Server function | Client function | Used where |
| --- | --- | --- | --- | --- |
| `GET /api/incidents?limit=100` | List of saved incidents, newest first, and the total count | `list_incidents()` | `listIncidents()` | Saved incidents screen (`IncidentsPage.jsx`), Settings screen (count), React Native `IncidentScreens.jsx`, Flutter `incidents_screen.dart` |
| `POST /api/incidents` | Save the last 90 seconds of all four cameras now (`{"cause": "saved_by_driver"}`). Videos are written in the background; an `incident` WebSocket message comes when ready | `save_incident()` | `saveIncident()` | Live view: long-press the screen for 1 second, or the `S` key |
| `GET /api/incidents/{id}` | One incident with its videos and the warnings before it | `get_incident()` | `getIncident(id)` | Incident playback screen (`PlaybackPage.jsx`) |
| `DELETE /api/incidents/{id}` | Delete an incident, its videos, warnings and folder | `delete_incident()` | `deleteIncident(id)` | Playback screen, "Delete" |
| `GET /api/incidents/{id}/video/{camera}` | One camera's video of the incident (WebM, plays in browsers) | `incident_video()` | `incidentVideoUrl(id, camera)` (gives the address) | Playback screen plays all four videos together |
| `GET /api/incidents/{id}/picture` | The front camera picture shown in the incident list | `incident_picture()` | `incidentPictureUrl(id)` | Saved incidents list |
| `POST /api/incidents/sample` | DEMO ONLY: makes a sample incident from the test videos | `create_sample_incident()` | `createSampleIncident()` | Demo page (`DemoPage.jsx`) |

### 2.4 Backup mode: server videos as live cameras

| API | What it does | Server function | Client function | Used where |
| --- | --- | --- | --- | --- |
| `GET /api/sources/videos` | Video files in the `videos/` folder (path, name, size) | `list_videos()` | `listVideos()` | Backup mode panel (`BackupMode.jsx`), React Native settings, video processing page ("Videos on the server") |
| `GET /api/sources/files` | Which cameras are playing a server video now | `file_sources_status()` | `getFileSources()` | Backup mode panel |
| `POST /api/sources/files` | Start videos as live cameras (detection runs on them): `{"front": "videos/backup/front.mp4"}`. With `?backup=true` only on cameras that have no video chosen on /camera | `start_file_sources()` | `startFileSources(files)` | Backup mode panel |
| `DELETE /api/sources/files` | Stop all server videos | `stop_file_sources()` | `stopFileSources()` | Backup mode panel |

### 2.5 Whole video processing (the /camera page)

| API | What it does | Server function | Client function | Used where |
| --- | --- | --- | --- | --- |
| `PUT /api/videos/upload?name=clip.mp4&camera=back` | Upload one whole video for one camera; the request body is the raw file. Saved in `videos/uploads/` with the camera in its name (limit `video_upload_max_mb`, 500 MB) | `upload_video()` | `uploadOne()` in `process.js` | Video processing page, "Front / Back / Left / Right video" buttons |
| `POST /api/videos/jobs` | Process a video as a camera: `{"path": "videos/backup/front.mp4", "camera": "front"}`. The same file, camera and settings are not processed twice | `add_video_job()` | `startJob()` in `process.js` | "Process" button in "Videos" (with a camera list) |
| `GET /api/playlist` | Which video plays as which camera in the apps, whether it is processed / playing, and the 4 backup videos | `get_playlist()` | `loadPlaylist()` in `process.js` | "Cameras in the app" |
| `GET /api/processed/<key>.mp4` | A finished processed video (boxes, warnings and sound burned in) for the apps to download once and play | `processed_video()` | `client.videoUrl(video_url)` | Live view slots (all apps) |
| `PUT /api/playlist` | Choose videos: `{"front": "videos/uploads/...mp4", "left": null}` (null = that camera off). Each is processed first as that camera with the settings of now, then plays in the apps with its saved boxes | `put_playlist()` | `savePlaylist()` in `process.js` | "Save and play", "Use the 4 backup videos" |
| `GET /api/videos/jobs` | All jobs (queued, running, done, failed) with progress and summary | `list_video_jobs()` | `loadJobs()` in `process.js` | "Processed videos" list; `server/tools/video_job_report.py` |
| `GET /api/videos/jobs/{id}` | One job and its progress (0 to 1) | `get_video_job()` | `waitAndShow()` in `process.js` | Progress while a video is being checked |
| `GET /api/videos/jobs/{id}/result` | Boxes and warnings for every checked picture, the warning list (`events`) and the English report | `video_job_result()` | `showResult()` in `process.js` | Result player; `video_job_report.py` (picture sheets) |
| `GET /api/videos/file?path=videos/...` | The original video file (with seeking) to play under the boxes | `video_file()` | `showResult()` in `process.js` | Result player |

Typing `<laptop-ip>:8000/camera` in the server box of any app (React, Next.js, React Native, Flutter) opens this page in the browser (`processingPageUrl()` in `clients/shared`, Flutter `client.dart`).

### 2.6 How to call an API (examples)

From JavaScript (React, Next.js, React Native):

```
import { DrivingAssistantClient } from "@da/client";
const da = new DrivingAssistantClient({ baseUrl: "192.168.1.2:8000" });
const health = await da.getHealth();            // GET /api/health
await da.patchSettings({ volume: 0.6 });         // PATCH /api/settings
const { incidents } = await da.listIncidents();  // GET /api/incidents
```

From a command line (PowerShell or Git Bash):

```
curl http://localhost:8000/api/health
curl -X PATCH http://localhost:8000/api/settings -H "Content-Type: application/json" -d "{\"volume\": 0.6}"
curl -X POST http://localhost:8000/api/videos/jobs -H "Content-Type: application/json" -d "{\"path\": \"videos/demo/road_1.mp4\"}"
```

## 3. WebSocket APIs

### 3.1 ws://<laptop-ip>:8000/ws/camera/{position} (phone camera to server)

`position` is `front`, `left`, `right` or `back`. Server function: `ws_camera.py`. Used by the phone camera page (`/camera/live.html`, `camera.js`) and the test tool `server/tools/fake_camera.py`.

| Direction | Message | Meaning |
| --- | --- | --- |
| Phone → server | `hello` (text) | First message: position, picture size, fps, video name |
| Phone → server | Binary frame | 16-byte header (version, type, picture number, capture time) + the JPEG picture |
| Phone → server | `stats` | Every 2 s: pictures sent per second, dropped pictures |
| Phone → server | `motion` | Phone accelerometer and GPS speed (for sudden brake and hard jolt) |
| Phone → server | `ping` | Round-trip time check; server answers `pong` |
| Server → phone | `ack` | Connected, session id, server time |
| Server → phone | `config` | fps, JPEG quality, width, height to use |
| Server → phone | `replaced` | Another phone took this position |
| Server → phone | `error` | e.g. `BAD_POSITION` |

### 3.2 ws://<laptop-ip>:8000/ws/viewer (server to apps)

Server function: `ws_viewer.py`. Used by `DrivingAssistantClient.open()` in `clients/shared` (through the `useDrivingAssistant` hook in React, Next.js and React Native) and by Flutter `client.dart`.

| Direction | Message | Meaning |
| --- | --- | --- |
| App → server | `subscribe` | `video`: `auto` (front always, others only with a warning), `all` or `none` |
| Server → app | `welcome` | Sent once: protocol version, cameras online, all settings |
| Server → app | Binary frame | The phone's JPEG, forwarded unchanged (never re-encoded) with camera, number and times |
| Server → app | `overlay` | After each picture: boxes (0 to 1), class, distance, level (none, caution, danger, info), `near` (closer than its show distance: drawn red; far things are not sent), road area, traffic light colour, sign labels |
| Server → app | `warning_state` | When a camera's warning changes: level, codes, text ("Person ahead, 5 m") |
| Server → app | `camera_status` | A camera came online or went offline |
| Server → app | `stats` | Once per second: fps, checks per second, delay, GPU, battery |
| Server → app | `settings` | Settings changed (by any app) |
| Server → app | `incident_detected` / `incident` | An incident is being saved / is saved |
| Server → app | `board` | A sign board was read (English or Urdu) and what to say |
| Server → app | `playlist` | Each camera's processed video: state (`making_video`, `ready`...) and `video_url` to download and play |

All box positions are 0 to 1 of the picture, so any screen size works. The apps draw the boxes and speak the warnings themselves.

## 4. Pages served by the server

| Address | What it is |
| --- | --- |
| `/` | Goes to `/app/` (the built React dashboard) or `/docs` |
| `/app/` | The React web app, when it was built (`clients/react-web/dist`) |
| `/camera` | Video processing page: give videos, they are checked one by one, then played with boxes, warnings, sounds and a report |
| `/camera/live.html` | Live phone camera page (a phone becomes front, left, right or back camera) |
| `/debug` | Team debug page |
| `/downloads/` | APKs, this guide and processed videos for a phone on the same Wi-Fi |
| `/docs` | Automatic API page (try every REST API) |

## 5. The database

One **SQLite** file on the laptop: `server/data/driving_assistant.db`. Only the server reads and writes it (code: `server/app/storage/db.py`, tests: `server/tests/test_database.py`). Apps never open the file; they use the API. So every app sees the same settings, and nothing is lost when the server restarts. Video files stay in folders; the database keeps only their paths.

There are **12 tables**: 1 for the version, 8 for settings and 3 for saved incidents.

| # | Table | Rows now | Why it exists |
| --- | --- | --- | --- |
| 1 | `schema_version` | 1 | Remembers the database layout version, so the server can update an old file safely |
| 2 | `general_settings` | 1 | Voice and audio screen (slide 34) |
| 3 | `vision_types` | 3 | The driver's vision problem (slides 6-13, 36-43) |
| 4 | `object_settings` | 7 | Detection and alerts screen (slide 35), one row per object type |
| 5 | `yolo_classes` | 8 | Links what the AI detects (car, bus...) to an object row, and its real height for distance |
| 6 | `cameras` | 4 | The four cameras (slide 44) |
| 7 | `warning_areas` | 8 | Lane setup: where in the picture something counts as danger |
| 8 | `ignore_areas` | 0 | Parts of a picture to ignore (own dashboard or bonnet) |
| 9 | `advanced_settings` | 121 | Fine-tuning numbers for the team, one per row |
| 10 | `incidents` | 6 | Saved incidents (slides 45-46) |
| 11 | `incident_videos` | 20 | One video per camera per incident (slide 47) |
| 12 | `incident_warnings` | 104 | Warnings that came before an incident (slide 47) |

(Rows counted on 2026-12-13 with `GET /api/database`.)

### 5.1 schema_version

| Column | Type | Meaning |
| --- | --- | --- |
| `version` | INTEGER | Layout version of the database (now 1) |

### 5.2 general_settings (always exactly one row)

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | INTEGER, primary key | Always 1 |
| `voice_on` | 0/1 | Speak warnings out loud |
| `beep_on` | 0/1 | Beep before a spoken warning |
| `voice_volume` | 0 to 100 | Voice volume (the API gives it as 0 to 1) |
| `speech_speed` | 0.5 to 2.0 | How fast the voice speaks |
| `mirror_on` | 0/1 | AR windscreen mirror view |
| `updated_at` | TEXT | When the settings were last changed |
| `side_camera_facing` | `rear` / `forward` | Which way the side phones look (to ignore our own car's body) |

### 5.3 vision_types

| Column | Type | Meaning |
| --- | --- | --- |
| `name` | TEXT, primary key | `peripheral_vision`, `night_blindness`, `night_vision` |
| `title` | TEXT | Name on screen, e.g. "Peripheral vision" |
| `description` | TEXT | Short explanation, e.g. "Hard to see things at the sides" |
| `is_chosen` | 0/1 | Chosen by the driver |

### 5.4 object_settings (one row per object)

Rows: vehicles, people, traffic lights, traffic signs, speed breakers, potholes, sign boards.

| Column | Type | Meaning |
| --- | --- | --- |
| `name` | TEXT, primary key | e.g. `vehicles`, `people` |
| `title` | TEXT | Name on screen |
| `is_safety` | 0/1 | Shows the "Safety" badge |
| `detect` | 0/1 | Look for this object at all |
| `announce` | 0/1 | Speak a warning for it |
| `alert_distance_m` | REAL | Warn when it is closer than this (metres) |
| `recommended_distance_m` | REAL | Value used by "Reset to recommended" |
| `min_distance_m` | REAL | Lowest value the minus button allows |
| `max_distance_m` | REAL | Highest value the plus button allows |
| `show_text` | 0/1 | Show the warning text on screen |
| `phase` | INTEGER | Project phase it belongs to (1 or 3) |

Rule checked by the database: `min_distance_m <= alert_distance_m <= max_distance_m`.

### 5.5 yolo_classes

Rows: car, bus, truck, motorcycle, bicycle, person, traffic light, stop sign.

| Column | Type | Meaning |
| --- | --- | --- |
| `name` | TEXT, primary key | What YOLO calls it, e.g. `car` |
| `object` | TEXT → `object_settings.name` | Which object row it belongs to (car → vehicles) |
| `yolo_id` | INTEGER, unique | YOLO's class number (car = 2) |
| `usual_height_m` | REAL | Usual real height, used to guess the distance (car 1.5 m) |

### 5.6 cameras

| Column | Type | Meaning |
| --- | --- | --- |
| `name` | TEXT, primary key | `front`, `left`, `right`, `back` |
| `checks_per_second` | REAL | How often the AI checks it (front 20, back 10, sides 8) |
| `is_on` | 0/1 | Detection on or off for this camera |
| `horizon_y` | 0.05 to 0.95 | Height of the horizon in the picture, for pothole and speed breaker distance |

### 5.7 warning_areas

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | INTEGER, primary key | Row number |
| `camera` | TEXT → `cameras.name` | Which camera |
| `object` | TEXT → `object_settings.name` | For people or vehicles |
| `corners` | TEXT (JSON) | Corner points `[[x, y], ...]` of the area (our lane), 0 to 1 |

One area per camera and object (`UNIQUE (camera, object)`). Set on the Lane setup screen.

### 5.8 ignore_areas

| Column | Type | Meaning |
| --- | --- | --- |
| `camera` | TEXT, primary key → `cameras.name` | Which camera |
| `x1`, `y1`, `x2`, `y2` | REAL, 0 to 1 | Rectangle to ignore (own dashboard or bonnet); boxes inside it are dropped |

No row means nothing is ignored on that camera.

### 5.9 advanced_settings

| Column | Type | Meaning |
| --- | --- | --- |
| `name` | TEXT, primary key | Setting name, e.g. `conf`, `hold_seconds`, `road_filter` |
| `value` | REAL | Its value (yes/no settings are 1 or 0) |
| `unit` | TEXT | `s`, `m`, `fps`, `px`... |
| `description` | TEXT | Plain-English meaning |

Keeps every threshold out of the code (the rule: no hard-coded numbers). Shown on the Advanced settings screen in groups (Detection, Road area, Sign boards, Lane change, Incidents, Video files...).

### 5.10 incidents

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | INTEGER, primary key, auto | Incident number |
| `cause` | TEXT | `sudden_brake`, `hard_jolt` or `saved_by_driver` |
| `happened_at` | TEXT | Date and time |
| `length_s` | INTEGER | Video length (90 s) |
| `front_picture` | TEXT | Path of the front picture, e.g. `7/front.jpg` |

### 5.11 incident_videos

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | INTEGER, primary key | Row number |
| `incident` | INTEGER → `incidents.id` | Which incident (deleted with it) |
| `camera` | TEXT → `cameras.name` | Which camera |
| `video_file` | TEXT | Path of the WebM video, e.g. `7/front.webm` |

### 5.12 incident_warnings

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | INTEGER, primary key | Row number |
| `incident` | INTEGER → `incidents.id` | Which incident (deleted with it) |
| `camera` | TEXT → `cameras.name` | Which camera gave the warning |
| `time_in_video_s` | INTEGER | Second in the video (85 = 1:25) |
| `message` | TEXT | e.g. "Person crossing" |
| `distance_m` | INTEGER | Distance in metres (may be empty) |
| `colour` | `orange` / `yellow` | Orange = danger, yellow = caution |
| `was_spoken` | 0/1 | Whether it was said out loud |

### 5.13 How the tables connect

- `object_settings` 1 → many `yolo_classes` (vehicles = car, bus, truck, motorcycle, bicycle).
- `cameras` and `object_settings` 1 → many `warning_areas`.
- `cameras` 1 → 0 or 1 `ignore_areas`.
- `incidents` 1 → 4 `incident_videos` and many `incident_warnings`. Deleting an incident deletes them too (`ON DELETE CASCADE`).

### 5.14 Which API uses which table

| API | Tables |
| --- | --- |
| `GET /api/settings` | Reads `general_settings`, `vision_types`, `object_settings`, `yolo_classes`, `cameras`, `warning_areas`, `ignore_areas`, `advanced_settings` and joins them into one JSON object |
| `PATCH /api/settings`, both resets | Write the same settings tables |
| `GET /api/settings/advanced` | `advanced_settings` (plus ranges from the code) |
| `/api/incidents...` | `incidents`, `incident_videos`, `incident_warnings` |
| `GET /api/database` | Counts rows of all tables |

**Not in the database:** processed video results are JSON files in `server/data/video_jobs/<key>.json`. The key includes the file and all settings, so a settings change makes the video get checked again. Incident videos are in `server/data/incidents/<id>/`.
