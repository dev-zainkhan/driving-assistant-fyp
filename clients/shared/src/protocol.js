// Binary header pack/unpack. Little-endian. Mirrors server/app/core/protocol.py.
import { POSITIONS, PROTOCOL_VERSION } from "./types";

export const MSG_FRAME = 1;

export const CAMERA_HEADER_SIZE = 16;

export const VIEWER_HEADER_SIZE = 24;

export class ProtocolError extends Error {}

/** Camera node -> server frame (used by JS camera nodes and tests). */
export function packCameraFrame(seq, captureTsMs, jpeg) {
  const out = new Uint8Array(CAMERA_HEADER_SIZE + jpeg.length);
  const dv = new DataView(out.buffer);
  dv.setUint8(0, PROTOCOL_VERSION);
  dv.setUint8(1, MSG_FRAME);
  dv.setUint32(2, seq >>> 0, true);
  dv.setFloat64(6, captureTsMs, true);
  dv.setUint16(14, 0, true);
  out.set(jpeg, CAMERA_HEADER_SIZE);
  return out;
}

/** Read a phone picture message (16-byte header + JPEG); used by tests. */
export function unpackCameraFrame(data) {
  const u8 = data instanceof Uint8Array ? data : new Uint8Array(data);
  if (u8.length < CAMERA_HEADER_SIZE) throw new ProtocolError("frame shorter than header");
  const dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  if (dv.getUint8(0) !== PROTOCOL_VERSION) throw new ProtocolError(`unsupported version ${dv.getUint8(0)}`);
  if (dv.getUint8(1) !== MSG_FRAME) throw new ProtocolError(`unknown msg_type ${dv.getUint8(1)}`);
  return {
    seq: dv.getUint32(2, true),
    captureTsMs: dv.getFloat64(6, true),
    jpeg: u8.subarray(CAMERA_HEADER_SIZE),
  };
}

/** Server -> viewer frame (used by tests and fake servers). */
export function packViewerFrame(camera, seq, captureTsMs, serverTsMs, jpeg) {
  const out = new Uint8Array(VIEWER_HEADER_SIZE + jpeg.length);
  const dv = new DataView(out.buffer);
  dv.setUint8(0, PROTOCOL_VERSION);
  dv.setUint8(1, MSG_FRAME);
  dv.setUint8(2, POSITIONS.indexOf(camera));
  dv.setUint8(3, 0);
  dv.setUint32(4, seq >>> 0, true);
  dv.setFloat64(8, captureTsMs, true);
  dv.setFloat64(16, serverTsMs, true);
  out.set(jpeg, VIEWER_HEADER_SIZE);
  return out;
}

/** Read a picture message from the server: camera, numbers, times and the JPEG. */
export function parseViewerFrame(data) {
  const u8 = data instanceof Uint8Array ? data : new Uint8Array(data);
  if (u8.length < VIEWER_HEADER_SIZE) throw new ProtocolError("frame shorter than header");
  const dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  if (dv.getUint8(0) !== PROTOCOL_VERSION || dv.getUint8(1) !== MSG_FRAME)
    throw new ProtocolError("bad viewer frame header");
  const cam = POSITIONS[dv.getUint8(2)];
  if (!cam) throw new ProtocolError(`bad camera index ${dv.getUint8(2)}`);
  return {
    camera: cam,
    seq: dv.getUint32(4, true),
    captureTsMs: dv.getFloat64(8, true),
    serverTsMs: dv.getFloat64(16, true),
    jpeg: u8.subarray(VIEWER_HEADER_SIZE),
  };
}

/** A JSON message from the server, or null if it is not one. */
export function parseServerMessage(text) {
  try {
    const m = JSON.parse(text);
    return m && typeof m.type === "string" ? m : null;
  } catch {
    return null;
  }
}

/** Bytes as hex text (protocol tests). */
export function toHex(u8) {
  return Array.from(u8, (b) => b.toString(16).padStart(2, "0")).join("");
}

/** Hex text as bytes (protocol tests). */
export function fromHex(hex) {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  return out;
}

/**
 * Short text for what the server measured (`peak` of `incident` / `incident_detected`), or "".
 * @param {string} cause
 * @param {Record<string, number> | undefined | null} peak
 */
export function peakText(cause, peak) {
  if (!peak) return "";
  if (cause === "sudden_brake" && peak.decel_mps2 != null) {
    const from = peak.speed_before_kmh != null ? ` from ${Math.round(peak.speed_before_kmh)} km/h` : "";
    return `Slowed ${Number(peak.decel_mps2).toFixed(1)} m/s²${from}`;
  }
  if (cause === "hard_jolt" && peak.shift != null) return `Picture jumped ${Math.round(peak.shift * 100)}%`;
  if (peak.accel_g != null) return `${Number(peak.accel_g).toFixed(1)} g`;
  return "";
}

/**
 * Warning text when the laptop runs on battery (`power` of /api/health and `stats`), else "".
 * On battery the GPU is held to its power limit and detection is 3-5x slower (measured 2026-12-10).
 * @param {{on_battery?: boolean | null, battery_percent?: number | null} | undefined | null} power
 */
export function powerWarning(power) {
  if (!power || power.on_battery !== true) return "";
  const pct = power.battery_percent != null ? ` (${power.battery_percent}%)` : "";
  return `Laptop on battery${pct}: detection is 3-5x slower. Plug in the charger.`;
}
