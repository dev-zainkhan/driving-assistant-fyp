"""Processed video files: the boxes, warnings and spoken warnings burned into one MP4 per video.

Live, every picture travels to the phone as a JPEG (frame by frame). On a slow Wi-Fi with four
cameras that lags. For the videos chosen on /camera the server instead makes ONE finished video
file per camera (after the video was checked, app/core/video_jobs.py): the original pictures with
the boxes, the warning banner and the time drawn in, and the beep and spoken warnings as sound,
all by the settings of that moment (the settings key is part of the job key). The phone downloads
the whole file once and plays it itself, smoothly. Needs ffmpeg (H.264 + AAC); without it the
server falls back to sending pictures (app/core/replay.py).

This is an export made once per video in its own thread at low priority; live phone cameras are
still never re-encoded for viewers.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import deque
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

log = logging.getLogger("da.processed_video")

COLORS = {"none": (255, 255, 255), "caution": (21, 204, 250), "danger": (60, 146, 251), "info": (246, 130, 59)}  # BGR
LIGHTS = {"red": (68, 68, 239), "yellow": (21, 204, 250), "green": (94, 197, 34)}
NEAR = (68, 68, 239)  # red: within its alert distance
INFO_CLASSES = {"stop sign", "road sign", "sign board"}
MAX_SIDE = 640  # the long side of the file: small enough for a slow Wi-Fi, sharp enough for a phone slot
CRF = 27  # H.264 quality (higher = smaller); about 3-5 MB per minute at 640 px


def clock(t: float) -> str:
    """Seconds as m:ss for the time shown in the video."""
    t = max(0, int(round(t)))
    return f"{t // 60}:{t % 60:02d}"


def draw(img: np.ndarray, frame: dict | None, t: float) -> np.ndarray:
    """Boxes (red when near), the road area, the warning banner and the time, on one picture."""
    h, w = img.shape[:2]
    if frame is None:
        return img
    if frame.get("road"):
        layer = img.copy()
        for poly in frame["road"]:
            pts = np.array([[x * w, y * h] for x, y in poly], np.int32)
            cv2.fillPoly(layer, [pts], (246, 130, 59))
        img = cv2.addWeighted(layer, 0.2, img, 0.8, 0)
    rank = {"none": 0, "info": 1, "caution": 2, "danger": 3}
    scale = max(0.45, min(w, h) / 600)
    for o in sorted(frame["objects"], key=lambda o: rank.get(o["level"], 0)):
        x1, y1, x2, y2 = o["box"]
        p1, p2 = (int(x1 * w), int(y1 * h)), (int(x2 * w), int(y2 * h))
        color = LIGHTS.get(o.get("state")) or (
            COLORS["info"] if o["cls"] in INFO_CLASSES else NEAR if o.get("near") else COLORS.get(o["level"], COLORS["none"]))
        cv2.rectangle(img, p1, p2, color, 3 if o["level"] == "danger" else 2)
        label = (o.get("label") or o["cls"]) + (f" ({o['state']})" if o.get("state") else "")  # Urdu cannot be drawn here
        if o.get("distance_m") is not None:
            label += f" {round(o['distance_m'])} m"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        ty = max(th + 6, p1[1])
        cv2.rectangle(img, (p1[0], ty - th - 6), (p1[0] + tw + 6, ty), color, -1)
        cv2.putText(img, label, (p1[0] + 3, ty - 4), cv2.FONT_HERSHEY_SIMPLEX, scale, (17, 17, 17), 1, cv2.LINE_AA)
    warning = frame.get("warning") or {}
    if warning.get("level", "none") != "none" and warning.get("text"):
        text = warning["text"]
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale * 1.3, 2)
        x = max(4, (w - tw) // 2 - 8)
        bg = COLORS["danger"] if warning["level"] == "danger" else COLORS["caution"] if warning["level"] == "caution" else (253, 197, 147)
        cv2.rectangle(img, (x, 8), (x + tw + 16, 8 + th + 16), bg, -1)
        cv2.putText(img, text, (x + 8, 8 + th + 7), cv2.FONT_HERSHEY_SIMPLEX, scale * 1.3, (17, 17, 17), 2, cv2.LINE_AA)
    board = frame.get("board")
    if board and board.get("say"):  # blue banner: the board as English words (its phrase), wrapped to fit
        fs = scale * 1.1
        lines = _wrap(f"Board: {board['say']}", fs, w - 32)
        (_, th), _ = cv2.getTextSize("Ag", cv2.FONT_HERSHEY_SIMPLEX, fs, 2)
        y0 = 8 + (int(scale * 1.3 * 40) if warning.get("level", "none") != "none" and warning.get("text") else 0)
        widest = max(cv2.getTextSize(line, cv2.FONT_HERSHEY_SIMPLEX, fs, 2)[0][0] for line in lines)
        x = max(4, (w - widest) // 2 - 8)
        cv2.rectangle(img, (x, y0), (x + widest + 16, y0 + (th + 10) * len(lines) + 8), (235, 99, 37), -1)
        for i, line in enumerate(lines):
            cv2.putText(img, line, (x + 8, y0 + (th + 10) * (i + 1)), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(img, clock(t), (8, h - 10), cv2.FONT_HERSHEY_SIMPLEX, scale * 1.2, (255, 255, 255), 2, cv2.LINE_AA)
    return img


def _wrap(text: str, fs: float, max_w: int) -> list[str]:
    """Split a banner text into lines no wider than max_w pixels."""
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and cv2.getTextSize(trial, cv2.FONT_HERSHEY_SIMPLEX, fs, 2)[0][0] > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])


def objects_at(frames: list[dict], i: int, t: float) -> dict | None:
    """The checked picture at or before t, with boxes moved smoothly towards the next one (same id)."""
    if i < 0:
        return None
    a = frames[i]
    b = frames[i + 1] if i + 1 < len(frames) else None
    step = (b["t"] - a["t"]) if b else 0.1
    if t - a["t"] > step * 2.5:
        return {**a, "objects": []}
    k = min(1.0, max(0.0, (t - a["t"]) / step)) if b else 0.0
    nxt = {o["id"]: o for o in (b["objects"] if b else [])}
    objs = []
    for o in a["objects"]:
        n = nxt.get(o["id"])
        objs.append({**o, "box": [v + (n["box"][j] - v) * k for j, v in enumerate(o["box"])]} if n else o)
    return {**a, "objects": objs}


def announcements(events: list[dict], s: dict) -> list[tuple[float, str]]:
    """When each urgent warning is said, with the same calm rules as the apps. Sign boards are
    said (their phrase) when Detection and alerts > Sign boards > announce is on."""
    out: list[tuple[float, str]] = []
    last = -1e9
    said: dict[str, float] = {}
    boards_on = bool(((s.get("alerts") or {}).get("sign_boards") or {}).get("announce"))
    for e in sorted(events, key=lambda e: e["t"]):
        if e.get("kind") == "board":
            if not boards_on or not e.get("say"):
                continue
            t, text = e["t"], e["say"]
        elif e["level"] != "danger":
            continue
        else:
            t, text = e["t"], e["text"]
        if t - last < s.get("voice_gap_s", 4) or t - said.get(text, -1e9) < s.get("voice_repeat_s", 15):
            continue
        out.append((t, text))
        last = said[text] = t
    return out


def speak_to_wav(text: str, wav: Path, speed: float, volume: float) -> bool:
    """Windows text-to-speech into a WAV file (False elsewhere or on failure)."""
    if sys.platform != "win32":
        return False
    rate = max(-10, min(10, round((speed - 1) * 10)))
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.Rate = {rate}; $s.Volume = {round(volume * 100)};"
        f"$s.SetOutputToWaveFile('{wav}');"
        f"$s.Speak('{text.replace(chr(39), chr(39) * 2)}'); $s.Dispose()"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode == 0 and wav.is_file() and wav.stat().st_size > 1000


def has_audio(video: Path) -> bool:
    """Does the original video have sound (kept quietly under the spoken warnings)?"""
    if not shutil.which("ffprobe"):
        return False
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
                        str(video)], capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return bool(r.stdout.strip())


def render(result: dict, video: Path, out: Path, s: dict, tmp: Path, max_side: int = MAX_SIDE,
           progress: Callable[[float], None] | None = None, keep_road_sound: bool = True) -> int:
    """Write the processed video `out` (H.264 + AAC). The sound follows the settings `s` (voice,
    beep, volume, speech_speed, voice_gap_s, voice_repeat_s). Returns how many warnings are spoken."""
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f"cannot open {video.name}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    fps = fps if 1 <= fps <= 240 else 30
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w0, h0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    k = min(1.0, max_side / max(w0, h0))
    w, h = int(round(w0 * k / 2)) * 2, int(round(h0 * k / 2)) * 2  # even sizes for H.264
    said = announcements(result["events"], s) if (s.get("voice", True) or s.get("beep", True)) else []
    volume = float(s.get("volume", 0.85))
    sounds: list[tuple[float, Path]] = []
    beep = tmp / "beep.wav"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if said and s.get("beep", True):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=880:duration=0.15", "-af",
                        f"volume={volume:.2f}", str(beep)], check=True, creationflags=flags)
    voices: dict[str, Path] = {}
    for t, text in said:
        if s.get("beep", True):
            sounds.append((t, beep))
        if s.get("voice", True):
            if text not in voices:
                wav = tmp / f"say_{len(voices)}.wav"
                if speak_to_wav(text, wav, float(s.get("speech_speed", 1.0)), volume):
                    voices[text] = wav
            if text in voices:
                sounds.append((t + (0.2 if s.get("beep", True) else 0), voices[text]))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", f"{fps:.3f}", "-i", "-"]
    road_sound = keep_road_sound and has_audio(video)
    if road_sound:
        cmd += ["-i", str(video)]
    for _, wav in sounds:
        cmd += ["-i", str(wav)]
    first = 2 if road_sound else 1
    parts, labels = [], []
    if road_sound:
        parts.append("[1:a]volume=0.35[road]")
        labels.append("[road]")
    for n, (t, _) in enumerate(sounds):
        ms = max(0, int(t * 1000))
        parts.append(f"[{first + n}:a]adelay={ms}|{ms}[s{n}]")
        labels.append(f"[s{n}]")
    if labels:
        parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest[a]")
        cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "64k", "-ac", "1"]
    else:
        cmd += ["-map", "0:v"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(CRF), "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", f"{n_frames / fps:.3f}" if n_frames else "3600", str(out)]
    # below-normal priority (Windows) so detection and the live cameras keep their speed
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, creationflags=flags | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
    frames = result["frames"]
    i, n = -1, 0
    try:
        while True:
            ok, img = cap.read()
            if not ok:
                break
            t = n / fps
            while i + 1 < len(frames) and frames[i + 1]["t"] <= t + 1e-6:
                i += 1
            if k < 1:
                img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
            elif img.shape[1] != w or img.shape[0] != h:
                img = cv2.resize(img, (w, h))
            img = draw(img, objects_at(frames, i, t), t)
            proc.stdin.write(np.ascontiguousarray(img).tobytes())
            n += 1
            if progress is not None and n_frames and n % 30 == 0:
                progress(min(0.99, n / n_frames))
    finally:
        cap.release()
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg could not make the video of {video.name}")
    return len(said)


class ProcessedVideos:
    """Makes processed video files one at a time in its own thread (low priority)."""

    def __init__(self, out_dir: Path, settings_getter: Callable[[], object],
                 on_done: Callable[[str, bool], None] | None = None) -> None:
        """Where files go, the settings to use, and whom to tell when one is ready."""
        self.out_dir = out_dir
        self._settings = settings_getter
        self.on_done = on_done  # (key, ok) from the worker thread
        self.lock = threading.Lock()
        self.queue: deque[tuple[str, Callable[[], tuple[dict, Path]]]] = deque()
        self.states: dict[str, str] = {}  # key -> queued | making | failed
        self.progress: dict[str, float] = {}
        self.errors: dict[str, str] = {}
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    @staticmethod
    def available() -> bool:
        """Is ffmpeg there to make the files (or does the server send pictures instead)?"""
        return shutil.which("ffmpeg") is not None

    def path_for(self, key: str) -> Path:
        """The file of a processed video, named by its job key."""
        return self.out_dir / f"{key}.mp4"

    def state(self, key: str) -> str | None:
        """ready | queued | making | failed | unavailable | None (never asked)."""
        if self.path_for(key).is_file():
            return "ready"
        if not self.available():
            return "unavailable"
        with self.lock:
            return self.states.get(key)

    def request(self, key: str, load: Callable[[], tuple[dict, Path]]) -> str:
        """Ask for the file of a processed video; `load` gives (result, original video file)."""
        st = self.state(key)
        if st in ("ready", "unavailable", "queued", "making"):
            return st
        with self.lock:
            self.states[key] = "queued"
            self.progress[key] = 0.0
            self.queue.append((key, load))
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, name="processed-video", daemon=True)
            self._thread.start()
        self._wake.set()
        return "queued"

    def _run(self) -> None:
        """Make the waiting files one by one; stop when idle for a minute."""
        _lower_priority()
        while True:
            with self.lock:
                item = self.queue.popleft() if self.queue else None
                if item is not None:
                    self.states[item[0]] = "making"
            if item is None:
                self._wake.clear()
                if not self._wake.wait(timeout=60):
                    return  # idle: the thread ends, request() starts a new one
                continue
            key, load = item
            ok = False
            try:
                result, video = load()
                s = self._settings()
                s = s.model_dump() if hasattr(s, "model_dump") else dict(s)
                self.out_dir.mkdir(parents=True, exist_ok=True)
                part = self.out_dir / f"{key}.part.mp4"
                with tempfile.TemporaryDirectory() as td:
                    spoken = render(result, video, part, s, Path(td),
                                    progress=lambda p, k=key: self.progress.__setitem__(k, p))
                os.replace(part, self.path_for(key))
                ok = True
                log.info("processed video file ready: %s (%s, %.1f MB, %d warnings spoken)", result.get("name"),
                         result.get("camera"), self.path_for(key).stat().st_size / 1e6, spoken)
            except Exception as e:
                log.exception("making the processed video %s failed", key)
                with self.lock:
                    self.errors[key] = str(e) or type(e).__name__
            with self.lock:
                if ok:
                    self.states.pop(key, None)
                else:
                    self.states[key] = "failed"
            if self.on_done is not None:
                try:
                    self.on_done(key, ok)
                except Exception:
                    log.exception("after the processed video %s", key)


def _lower_priority() -> None:
    """Below-normal priority for this thread's process work (Windows), so detection keeps its speed."""
    try:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -1)
    except Exception:
        pass
