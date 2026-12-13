// WebSocket + REST client for the Driving Assistant server, with auto reconnect.
// Framework-free: React, Next.js and plain JS can all use it.
import { parseServerMessage, parseViewerFrame } from "./protocol";
import { POSITIONS } from "./types";

/** The server address as http://host:port, whatever the user typed ("192.168.1.2:8000", with or without http). */
export function normaliseBaseUrl(base) {
  let b = base.trim().replace(/\/+$/, "");
  if (!/^https?:\/\//i.test(b)) b = "http://" + b;
  return b;
}

/**
 * The server's video processing page when the typed address ends with /camera, else null.
 * "192.168.1.2:8000/camera" -> "http://192.168.1.2:8000/camera/" (videos given there are checked
 * fully on the server first, then shown; see docs/protocol.md section 9).
 * @param {string} address
 * @returns {string | null}
 */
export function processingPageUrl(address) {
  const a = (address ?? "").trim().replace(/\/+$/, "");
  if (!/\/camera$/i.test(a)) return null;
  const host = a.replace(/\/camera$/i, "");
  return host ? normaliseBaseUrl(host) + "/camera/" : null;
}

/** The WebSocket address (ws:// or wss://) of a server path. */
export function wsUrl(base, path) {
  return normaliseBaseUrl(base).replace(/^http/i, "ws") + path;
}

const EMPTY_WARNING = { level: "none", codes: [], text: "", since: 0 };

export class DrivingAssistantClient {
  baseUrl;
  opts;
  ws = null;
  listeners = {};
  attempt = 0;
  timer = null;
  stopped = true;
  connection = "idle";
  cameras = { front: "offline", left: "offline", right: "offline", back: "offline" };
  warnings = { front: EMPTY_WARNING, left: EMPTY_WARNING, right: EMPTY_WARNING, back: EMPTY_WARNING };
  settings = null;
  stats = null;
  /** camera -> { state, video_url, progress, name } of the processed video it plays (2026-12-13). */
  playlist = {};

  /** Options: baseUrl (the server), video mode, reconnect delays. */
  constructor(options) {
    this.opts = { video: "auto", backoffMs: [1000, 2000, 4000, 5000], ...options };
    this.baseUrl = normaliseBaseUrl(options.baseUrl);
  }

  // ---------------- events ----------------
  /** Listen to an event (frame, overlay, warning_state, settings, playlist...); returns a function that stops listening. */
  on(event, fn) {
    let set = this.listeners[event];
    if (!set) {
      set = new Set();
      this.listeners[event] = set;
    }
    set.add(fn);
    return () => set.delete(fn);
  }

  /** Call every listener of an event. */
  emit(event, value) {
    const set = this.listeners[event];
    set?.forEach((fn) => {
      try {
        fn(value);
      } catch (e) {
        console.error(`[da-client] ${event} listener failed`, e);
      }
    });
  }

  /** Change the connection state and tell the app (open, reconnecting, closed). */
  setConnection(s) {
    if (this.connection === s) return;
    this.connection = s;
    this.emit("connection", s);
  }

  // ---------------- WebSocket ----------------
  /** Connect to the server's /ws/viewer (and keep reconnecting). */
  connect() {
    this.stopped = false;
    this.open();
  }

  /** Close the WebSocket for good (no reconnect). */
  close() {
    this.stopped = true;
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    const ws = this.ws;
    this.ws = null;
    if (ws) {
      ws.onclose = null;
      ws.close();
    }
    this.setConnection("closed");
  }

  /** Which camera pictures the server sends: auto, all or none. */
  setVideoMode(video) {
    this.opts.video = video;
    this.send({ type: "subscribe", video });
  }

  /** Send a JSON message to the server if connected. */
  send(msg) {
    if (this.ws && this.ws.readyState === 1) this.ws.send(JSON.stringify(msg));
  }

  /** Open /ws/viewer; reconnect with growing delays if it drops. */
  open() {
    const WS = this.opts.WebSocketImpl ?? WebSocket;
    this.setConnection(this.attempt === 0 ? "connecting" : "reconnecting");
    const ws = new WS(wsUrl(this.baseUrl, "/ws/viewer"));
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    ws.onopen = () => {
      this.attempt = 0;
      this.setConnection("open");
      this.send({ type: "subscribe", video: this.opts.video });
    };
    ws.onmessage = (ev) => this.handle(ev.data);
    ws.onerror = () => {
      /* onclose follows */
    };
    ws.onclose = () => {
      if (this.ws !== ws) return;
      this.ws = null;
      for (const p of POSITIONS) this.cameras[p] = "offline";
      if (this.stopped) return this.setConnection("closed");
      this.setConnection("reconnecting");
      const delays = this.opts.backoffMs;
      const wait = delays[Math.min(this.attempt, delays.length - 1)];
      this.attempt++;
      this.timer = setTimeout(() => this.open(), wait);
    };
  }

  /** Exposed for tests: feed one raw WebSocket message. */
  handle(data) {
    if (typeof data !== "string") {
      if (data instanceof ArrayBuffer || data instanceof Uint8Array) {
        try {
          this.emit("frame", parseViewerFrame(data));
        } catch (e) {
          console.warn("[da-client] bad frame", e);
        }
      }
      return;
    }
    const m = parseServerMessage(data);
    if (!m) return;
    switch (m.type) {
      case "welcome":
        this.settings = m.settings;
        for (const c of m.cameras) this.cameras[c.position] = c.status;
        if (m.playlist) this.playlist = m.playlist;
        this.emit("welcome", m);
        break;
      case "playlist": // which processed video file each camera plays (sent when it changes)
        this.playlist = m.cameras ?? {};
        this.emit("playlist", m);
        break;
      case "overlay":
        this.emit("overlay", m);
        break;
      case "warning_state":
        this.warnings = { ...this.warnings, ...m.cameras };
        this.emit("warning_state", m);
        break;
      case "camera_status":
        this.cameras = { ...this.cameras, [m.position]: m.status };
        this.emit("camera_status", m);
        break;
      case "stats":
        this.stats = m;
        this.emit("stats", m);
        break;
      case "incident":
        this.emit("incident", m);
        break;
      case "incident_detected": // sent at once; "incident" follows when the videos are written
        this.emit("incident_detected", m);
        break;
      case "settings":
        this.settings = m.settings;
        this.emit("settings", m);
        break;
      case "board":
        this.emit("board", m);
        break;
    }
    this.emit("message", m);
  }

  // ---------------- REST ----------------
  /** Call a REST route and return its JSON; a server error becomes an Error with the server's message. */
  async request(method, path, body) {
    const f = this.opts.fetchImpl ?? fetch;
    const r = await f(this.baseUrl + path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const json = await r.json().catch(() => null);
    if (!r.ok) {
      const msg = json?.error?.message ?? `${method} ${path} failed (${r.status})`;
      throw new Error(msg);
    }
    return json;
  }

  /**
   * Full address of a processed video (`video_url` in the playlist), or null.
   * @param {string | null | undefined} path e.g. "/api/processed/0123456789abcdef.mp4"
   */
  videoUrl(path) {
    return path ? `${this.baseUrl}${path}` : null;
  }

  /** GET /api/health: is the server up and its detector ready (start screen, system check). */
  getHealth() {
    return this.request("GET", "/api/health");
  }
  /** GET /api/settings: every setting as one object (the app loads it when it opens). */
  getSettings() {
    return this.request("GET", "/api/settings");
  }

  /** PATCH /api/settings: change some settings; the server checks and saves them and tells every app. */
  async patchSettings(patch) {
    const s = await this.request("PATCH", "/api/settings", patch);
    this.settings = s;
    return s;
  }

  /** POST /api/settings/alerts/reset: "Reset to recommended" on the Detection and alerts screen. */
  async resetAlerts() {
    const s = await this.request("POST", "/api/settings/alerts/reset");
    this.settings = s;
    return s;
  }

  /** POST /api/settings/advanced/reset: every fine-tuning number back to its default. */
  async resetAdvanced() {
    const s = await this.request("POST", "/api/settings/advanced/reset");
    this.settings = s;
    return s;
  }

  /** GET /api/settings/advanced: the fine-tuning numbers with range, unit and description (Advanced screen). */
  getAdvancedSettings() {
    return this.request("GET", "/api/settings/advanced");
  }

  /** GET /api/incidents: saved incidents, newest first (Saved incidents screen). */
  listIncidents(limit = 100) {
    return this.request("GET", `/api/incidents?limit=${limit}`);
  }

  /** GET /api/incidents/{id}: one incident with its videos and warnings (playback screen). */
  getIncident(id) {
    return this.request("GET", `/api/incidents/${id}`);
  }

  /** DELETE /api/incidents/{id}: remove an incident with its videos. */
  async deleteIncident(id) {
    await this.request("DELETE", `/api/incidents/${id}`);
  }

  /** URL of one camera's incident video (GET /api/incidents/{id}/video/{camera}), for a <video> element. */
  incidentVideoUrl(id, camera) {
    return `${this.baseUrl}/api/incidents/${id}/video/${camera}`;
  }

  /** URL of the incident's front picture (GET /api/incidents/{id}/picture) for the list. */
  incidentPictureUrl(id) {
    return `${this.baseUrl}/api/incidents/${id}/picture`;
  }

  /** POST /api/incidents: save the last 90 s of every camera as an incident (driver held the screen). */
  saveIncident(cause = "saved_by_driver") {
    return this.request("POST", "/api/incidents", { cause });
  }
}
