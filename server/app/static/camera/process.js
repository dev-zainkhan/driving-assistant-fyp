// Process a whole video on the server, then play it with the saved boxes and warnings.
// REST: PUT /api/videos/upload, POST/GET /api/videos/jobs, GET /api/videos/jobs/{id}/result,
// GET /api/videos/file (docs/protocol.md section 2). The video is never re-encoded: the boxes are
// drawn here on a canvas over the original video.
"use strict";

const $ = (id) => document.getElementById(id);
const COLORS = { none: "#ffffff", caution: "#facc15", danger: "#fb923c", info: "#3b82f6" };
const LIGHTS = { red: "#ef4444", yellow: "#facc15", green: "#22c55e" };
const INFO_CLASSES = new Set(["stop sign", "road sign", "sign board"]);
const NEAR_COLOR = "#ef4444"; // things closer than their show distance (Advanced > Boxes)
const CAMERAS = ["front", "back", "left", "right"];
/** The camera written in a file name (front, back, left, right). */
const cameraIn = (name) => (name.toLowerCase().match(/(?:^|[_\-\s.])(front|back|left|right)(?=[_\-\s.]|$)/) || [])[1];
let jobs = [];
let videos = []; // GET /api/sources/videos
let playlist = null; // GET /api/playlist
let pollTimer = null;
let playlistTimer = null;
let result = null; // the result being shown
let resultJobId = null;

/** Call a server route and return its JSON (or throw its error message). */
async function api(path, options = {}) {
  const r = await fetch(path, options);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body?.error?.message || `server said ${r.status}`);
  return body;
}

/** Make a page element with attributes and children. */
function el(tag, attrs = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const c of children) if (c != null) e.append(c);
  return e;
}

/** Seconds as m:ss. */
function clock(t) {
  t = Math.max(0, Math.round(t));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}

// ---------------- lists ----------------
async function loadServerVideos() {
  try {
    ({ videos } = await api("/api/sources/videos"));
    // backup videos first, then the newest uploads
    videos.sort((a, b) => (b.path.startsWith("videos/backup/") - a.path.startsWith("videos/backup/")) || b.name.localeCompare(a.name));
    renderVideos();
    renderPlaylist();
  } catch (e) {
    $("serverVideos").replaceChildren(el("div", { class: "error" }, `Could not list the videos: ${e.message}`));
  }
}

/** The newest job of this video as this camera (jobs are newest first). */
function jobFor(path, camera) {
  return jobs.find((j) => j.path === path && (j.camera || "front") === camera);
}

const picked = {}; // path -> camera chosen in the Videos list (kept across refreshes)

/** The Videos list: each video with its camera, status and Process button. */
function renderVideos() {
  const box = $("serverVideos");
  box.replaceChildren();
  if (!videos.length) box.append(el("div", { class: "muted" }, "No videos in the server's videos folder."));
  for (const v of videos) {
    const pick = el("select", { class: "small", title: "Which camera filmed it" });
    for (const c of CAMERAS) pick.append(el("option", { value: c }, c));
    pick.value = picked[v.path] || cameraIn(v.name) || "front";
    const status = el("div", { class: "muted" });
    const show = () => {
      const j = jobFor(v.path, pick.value);
      status.textContent = !j
        ? `${v.size_mb} MB · not processed as ${pick.value} yet`
        : j.status === "done"
          ? `${v.size_mb} MB · processed as ${pick.value} ✓`
          : j.status === "failed"
            ? `failed: ${j.error || "?"}`
            : j.status === "queued"
              ? `waiting to be processed as ${pick.value}…`
              : `processing as ${pick.value}… ${Math.round(j.progress * 100)}%`;
    };
    pick.addEventListener("change", () => {
      picked[v.path] = pick.value;
      show();
    });
    show();
    const backup = v.path.startsWith("videos/backup/");
    box.append(
      el(
        "div",
        { class: "item" },
        el(
          "div",
          { class: "grow" },
          el("div", { class: "name" }, v.name, backup ? el("span", { class: "cam" }, "backup") : null),
          status,
        ),
        pick,
        el("button", { class: "small", onclick: () => startJob(v.path, false, pick.value) }, "Process"),
      ),
    );
  }
}

// ---------------- cameras in the app (PUT /api/playlist) ----------------
async function loadPlaylist() {
  try {
    playlist = await api("/api/playlist");
    renderPlaylist();
    const busy = Object.values(playlist.cameras).some((c) => ["queued", "running", "starting", "waiting"].includes(c.state));
    clearTimeout(playlistTimer);
    if (busy) playlistTimer = setTimeout(loadPlaylist, 1500);
  } catch (e) {
    $("playlist").replaceChildren(el("div", { class: "error" }, `Could not read the cameras: ${e.message}`));
  }
}

const STATE_WORDS = {
  playing: "plays in the app ✓",
  starting: "processed, starting…",
  running: "processing…",
  queued: "waiting to be processed…",
  waiting: "waiting…",
  failed: "could not be processed",
  off: "off",
};

/** The Cameras in the app list: the chosen video of each camera and its state. */
function renderPlaylist() {
  const box = $("playlist");
  if (!playlist || box.querySelector("select:focus")) return; // never redraw under the user's finger
  box.replaceChildren();
  if (!playlist.enabled) box.append(el("div", { class: "error" }, "Playing chosen videos is switched off (Advanced > Video files)."));
  for (const cam of CAMERAS) {
    const c = playlist.cameras[cam];
    const pick = el("select", { class: "small", "data-camera": cam });
    pick.append(el("option", { value: "" }, "Off (no video)"));
    const paths = new Set(videos.map((v) => v.path));
    if (c.path && !paths.has(c.path)) pick.append(el("option", { value: c.path }, `${c.path.split("/").pop()} (missing)`));
    for (const v of videos) pick.append(el("option", { value: v.path }, v.path.startsWith("videos/backup/") ? `${v.name} (backup)` : v.name));
    pick.value = c.path || "";
    const pct = c.state === "running" ? ` ${Math.round(c.progress * 100)}%` : "";
    box.append(
      el(
        "div",
        { class: "item" },
        el("div", { class: "grow" }, el("div", { class: "name" }, cam[0].toUpperCase() + cam.slice(1)),
          el("div", { class: `state ${c.state}` }, (STATE_WORDS[c.state] || c.state) + pct + (c.error ? `: ${c.error}` : ""))),
        pick,
      ),
    );
  }
}

/** PUT /api/playlist: save the choice; each video is processed, then plays. */
async function savePlaylist(body) {
  $("playlistNote").textContent = "Saving…";
  try {
    playlist = await api("/api/playlist", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    $("playlistNote").textContent =
      "Saved. Each chosen video is processed first (if it is not yet, as that camera), then it plays in the app.";
    renderPlaylist();
    loadJobs();
    loadPlaylist();
  } catch (e) {
    $("playlistNote").textContent = `Could not save: ${e.message}`;
  }
}

$("savePlaylist").addEventListener("click", () => {
  const body = {};
  for (const s of $("playlist").querySelectorAll("select[data-camera]")) body[s.dataset.camera] = s.value || null;
  savePlaylist(body);
});

$("useBackup").addEventListener("click", () => {
  const b = playlist?.backup || {};
  savePlaylist(Object.fromEntries(CAMERAS.map((c) => [c, b[c] || null])));
});

/** GET /api/videos/jobs: refresh the processed videos and their progress. */
async function loadJobs() {
  try {
    const body = await api("/api/videos/jobs");
    jobs = body.jobs;
    const note = $("detector");
    note.hidden = body.detector === "ready";
    note.textContent =
      body.detector === "loading"
        ? "The server is still loading its models. Videos will be processed in a moment."
        : `The detector is ${body.detector}: videos cannot be processed now.`;
    renderJobs();
    renderVideos();
    const busy = jobs.some((j) => j.status === "queued" || j.status === "running");
    clearTimeout(pollTimer);
    if (busy || body.detector !== "ready") pollTimer = setTimeout(loadJobs, 1000);
  } catch (e) {
    $("jobs").replaceChildren(el("div", { class: "error" }, `Could not reach the server: ${e.message}`));
    clearTimeout(pollTimer);
    pollTimer = setTimeout(loadJobs, 3000);
  }
}

/** The Processed videos list with Show buttons. */
function renderJobs() {
  const box = $("jobs");
  box.replaceChildren();
  if (!jobs.length) box.append(el("div", { class: "muted" }, "None yet."));
  for (const j of jobs) {
    const status =
      j.status === "done"
        ? `Done in ${j.processing_s ?? "?"} s · ${j.summary?.headline ?? ""}`
        : j.status === "running"
          ? `Processing… ${Math.round(j.progress * 100)}%`
          : j.status === "queued"
            ? "Waiting…"
            : "Failed";
    const bar = el("div", { class: "bar" }, el("div"));
    bar.firstChild.style.width = `${Math.round(j.progress * 100)}%`;
    box.append(
      el(
        "div",
        { class: "item" },
        el(
          "div",
          { class: "grow" },
          el("div", { class: "name" }, j.name, el("span", { class: "cam" }, j.camera || "front")),
          el("div", { class: "muted" }, status),
          j.status === "running" || j.status === "queued" ? bar : null,
          j.error ? el("div", { class: "error" }, j.error) : null,
        ),
        j.status === "done" ? el("button", { class: "small", onclick: () => showResult(j.id) }, "Show") : null,
      ),
    );
  }
}

/** POST /api/videos/jobs: process a video as a camera. */
async function startJob(path, show = true, camera = undefined) {
  try {
    const job = await api("/api/videos/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path, camera }),
    });
    await loadJobs();
    if (!show) return;
    if (job.status === "done") showResult(job.id); // processed before: show it at once
    else waitAndShow(job.id);
  } catch (e) {
    alert(`Could not start: ${e.message}`);
  }
}

/** Open the result by itself once this job is done. */
function waitAndShow(id) {
  const check = () => {
    const j = jobs.find((x) => x.id === id);
    if (j?.status === "done") return showResult(id);
    if (j?.status === "failed") return;
    setTimeout(check, 1000);
  };
  setTimeout(check, 1000);
}

// ---------------- upload ----------------
// One button per camera. The video is uploaded with its camera (kept in the file name) and queued
// for processing as soon as it is on the server (the server checks them one by one).
for (const input of document.querySelectorAll("input[data-camera]")) {
  input.addEventListener("change", () => {
    const files = [...input.files];
    input.value = "";
    if (files.length) uploadAll(files, input.dataset.camera);
  });
}

/** Upload the chosen files one by one for a camera. */
async function uploadAll(files, camera) {
  $("upload").hidden = false;
  let done = 0;
  for (const [i, file] of files.entries()) {
    const which = files.length > 1 ? ` (${i + 1} of ${files.length})` : "";
    $("uploadText").textContent = `Uploading ${file.name} (${camera} camera)${which}, ${(file.size / 1e6).toFixed(1)} MB…`;
    $("uploadBar").style.width = "0%";
    try {
      const body = await uploadOne(file, camera);
      picked[body.path] = camera;
      done++;
    } catch (e) {
      $("uploadText").textContent = `Upload of ${file.name} failed: ${e.message}`;
      return;
    }
  }
  $("uploadText").textContent =
    `Uploaded the ${camera} video. Press "Process" next to it in "Videos", then choose it in "Cameras in the app".`;
  loadServerVideos();
}

/** PUT /api/videos/upload: send one video file with a progress bar. */
function uploadOne(file, camera) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", `/api/videos/upload?name=${encodeURIComponent(file.name)}&camera=${camera}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) $("uploadBar").style.width = `${Math.round((e.loaded / e.total) * 100)}%`;
    };
    xhr.onload = () => {
      let body = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* not JSON */
      }
      if (xhr.status === 201) resolve(body);
      else reject(new Error(body?.error?.message || `server said ${xhr.status}`));
    };
    xhr.onerror = () => reject(new Error("the server could not be reached"));
    xhr.send(file);
  });
}

// ---------------- sound: beep + voice, like the live app ----------------
// Uses the settings as they are now (GET /api/settings when a result is opened): Voice, Beep,
// Volume and Speech speed from "Voice and audio", and the calm rules voice_repeat_s / voice_gap_s.
// Like the live app, only urgent (orange) warnings are said out loud.
let settings = null;
let audioCtx = null;
let soundOn = true;
let lastT = 0; // video time at the last check, to find warnings passed since then
let lastSaid = -Infinity; // video time of the last sentence
const saidAt = new Map(); // sentence -> video time it was last said

/** Browsers allow sound only after a tap: call this from a click. */
function unlockSound() {
  try {
    audioCtx ??= new AudioContext();
    void audioCtx.resume();
  } catch {
    /* no Web Audio */
  }
}

/** Short beep before a spoken warning. */
function beep(volume) {
  try {
    audioCtx ??= new AudioContext();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.frequency.value = 880;
    gain.gain.value = 0.25 * volume;
    osc.connect(gain).connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + 0.15);
  } catch {
    /* no Web Audio */
  }
}

/** Say a warning with the calm rules (no repeats too soon). */
function announce(text, t) {
  const s = settings || {};
  const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
  if (synth && (synth.speaking || synth.pending)) return; // never cut a sentence off
  if (t - lastSaid < (s.voice_gap_s ?? 4)) return;
  if (t - (saidAt.get(text) ?? -Infinity) < (s.voice_repeat_s ?? 15)) return;
  const volume = s.volume ?? 0.85;
  if (s.beep ?? true) beep(volume);
  if ((s.voice ?? true) && synth) {
    const u = new SpeechSynthesisUtterance(text);
    u.volume = volume;
    u.rate = s.speech_speed ?? 1;
    synth.speak(u);
  }
  lastSaid = t;
  saidAt.set(text, t);
}

/** While the video plays: say the urgent warnings it has just passed. */
function soundTick() {
  const v = $("video");
  const now = v.currentTime;
  if (lastT >= 0 && now >= lastT && !v.paused && soundOn && result) {
    const boards = settings?.alerts?.sign_boards?.announce === true; // Detection and alerts > Sign boards
    for (const e of result.events) {
      if (e.t <= lastT || e.t > now) continue;
      if (e.level === "danger") announce(e.text, e.t);
      else if (e.kind === "board" && boards && e.say) announce(e.say, e.t);
    }
  }
  lastT = now;
}

$("video").addEventListener("timeupdate", soundTick);
$("video").addEventListener("seeking", () => {
  lastT = -1; // the user moved the video: say nothing that was skipped
  lastSaid = -Infinity;
});

/** Forget what was said (a new video or a jump). */
function resetSound() {
  lastT = 0;
  lastSaid = -Infinity;
  saidAt.clear();
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
}

$("soundBtn").addEventListener("click", () => {
  unlockSound();
  soundOn = !soundOn;
  $("soundBtn").textContent = `Sound: ${soundOn ? "on" : "off"}`;
  if (!soundOn && "speechSynthesis" in window) window.speechSynthesis.cancel();
});

// ---------------- result player ----------------
async function showResult(id) {
  unlockSound();
  try {
    settings = await api("/api/settings");
  } catch {
    settings = null; // sound still works with the usual values
  }
  try {
    result = await api(`/api/videos/jobs/${id}/result`);
  } catch (e) {
    alert(`Could not load the result: ${e.message}`);
    return;
  }
  resultJobId = id;
  resetSound();
  $("resultView").hidden = false;
  $("resultName").textContent = `${result.name} · ${result.camera || "front"} camera`;
  const v = $("video");
  v.src = `/api/videos/file?path=${encodeURIComponent(result.path)}`;
  $("summary").replaceChildren(...result.summary.lines.slice(0, 3).map((l) => el("p", {}, l)));
  const events = $("events");
  events.replaceChildren();
  if (!result.events.length) events.append(el("div", { class: "muted" }, "No warnings in this video."));
  for (const e of result.events) {
    events.append(
      el(
        "div",
        {
          class: `event ${e.level}`,
          onclick: () => {
            v.currentTime = Math.max(0, e.t - 1);
            v.play();
            window.scrollTo({ top: $("resultView").offsetTop, behavior: "smooth" });
          },
        },
        el("b", {}, clock(e.t)),
        el("span", {}, `${e.level === "danger" ? "URGENT" : e.level === "caution" ? "Early" : "Info"}: ${e.text}`),
      ),
    );
  }
  window.scrollTo({ top: 0, behavior: "smooth" });
  v.play().catch(() => {}); // a phone may want a tap first
}

$("closeResult").addEventListener("click", () => {
  $("video").pause();
  $("video").removeAttribute("src");
  $("resultView").hidden = true;
  resetSound();
  result = resultJobId = null;
});

/** Index of the last checked picture at or before time t (binary search). */
function frameAt(frames, t) {
  let lo = 0;
  let hi = frames.length - 1;
  if (hi < 0 || t < frames[0].t) return -1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (frames[mid].t <= t) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/** Boxes at time t: moved smoothly between two checked pictures when the same object is in both. */
function objectsAt(t) {
  const frames = result.frames;
  const i = frameAt(frames, t);
  if (i < 0) return { objects: [], frame: null };
  const a = frames[i];
  const b = frames[i + 1];
  const step = b ? b.t - a.t : 0.1;
  if (t - a.t > step * 2.5) return { objects: [], frame: a }; // past the end of the checked part
  const k = b ? Math.min(1, Math.max(0, (t - a.t) / step)) : 0;
  const next = new Map((b?.objects ?? []).map((o) => [o.id, o]));
  const objects = a.objects.map((o) => {
    const n = next.get(o.id);
    if (!n) return o;
    return { ...o, box: o.box.map((v, j) => v + (n.box[j] - v) * k) };
  });
  return { objects, frame: a };
}

/** Draw the boxes and banner of the current video time on the canvas. */
function draw() {
  requestAnimationFrame(draw);
  const v = $("video");
  const c = $("overlay");
  if (!result || !v.videoWidth) return;
  const dpr = window.devicePixelRatio || 1;
  const cw = c.clientWidth;
  const ch = c.clientHeight;
  if (c.width !== Math.round(cw * dpr) || c.height !== Math.round(ch * dpr)) {
    c.width = Math.round(cw * dpr);
    c.height = Math.round(ch * dpr);
  }
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cw, ch);
  // the picture inside the <video> box (letterboxed, like object-fit: contain)
  const scale = Math.min(cw / v.videoWidth, ch / v.videoHeight);
  const w = v.videoWidth * scale;
  const h = v.videoHeight * scale;
  const ox = (cw - w) / 2;
  const oy = (ch - h) / 2;
  const { objects, frame } = objectsAt(v.currentTime);
  if (frame?.road) {
    ctx.fillStyle = "rgba(59,130,246,0.18)";
    for (const poly of frame.road) {
      ctx.beginPath();
      poly.forEach(([x, y], j) => (j ? ctx.lineTo(ox + x * w, oy + y * h) : ctx.moveTo(ox + x * w, oy + y * h)));
      ctx.closePath();
      ctx.fill();
    }
  }
  const order = { none: 0, info: 1, caution: 2, danger: 3 };
  ctx.font = "bold 13px system-ui, sans-serif";
  ctx.textBaseline = "bottom";
  for (const o of [...objects].sort((p, q) => (order[p.level] ?? 0) - (order[q.level] ?? 0))) {
    const [x1, y1, x2, y2] = o.box;
    const color = o.state
      ? LIGHTS[o.state]
      : INFO_CLASSES.has(o.cls)
        ? COLORS.info
        : o.near
          ? NEAR_COLOR
          : COLORS[o.level] || COLORS.none;
    ctx.strokeStyle = color;
    ctx.lineWidth = o.level === "danger" ? 4 : o.level === "caution" ? 3 : 2;
    ctx.strokeRect(ox + x1 * w, oy + y1 * h, (x2 - x1) * w, (y2 - y1) * h);
    let label = o.label || o.text || o.cls; // sign boards: what was read
    if (o.state) label += ` (${o.state})`;
    if (o.distance_m != null) label += ` ${Math.round(o.distance_m)} m`;
    const tw = ctx.measureText(label).width + 8;
    const lx = ox + x1 * w;
    const ly = Math.max(oy + 16, oy + y1 * h);
    ctx.fillStyle = color;
    ctx.fillRect(lx, ly - 16, tw, 16);
    ctx.fillStyle = "#111";
    ctx.fillText(label, lx + 4, ly - 1);
  }
  const banner = $("banner");
  const warning = frame?.warning;
  if (warning && warning.level !== "none" && warning.text) {
    banner.hidden = false;
    banner.textContent = warning.text;
    banner.style.background = warning.level === "danger" ? COLORS.danger : warning.level === "caution" ? COLORS.caution : "#93c5fd";
  } else if (frame?.board) {
    banner.hidden = false; // blue: a sign board, as English words
    banner.textContent = `Board: ${frame.board.say || frame.board.text}`;
    banner.style.background = "#93c5fd";
  } else banner.hidden = true;
}

loadServerVideos();
loadJobs();
loadPlaylist();
// /camera/?job=<id> opens that result at once (handy for showing a demo).
const openJob = new URLSearchParams(location.search).get("job");
if (openJob) showResult(openJob);
requestAnimationFrame(draw);
