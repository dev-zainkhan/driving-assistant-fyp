"""Make a phone-playable MP4 of each processed video: boxes, warnings and the spoken warnings burned in.

For sharing results (e.g. on WhatsApp) where the /camera page cannot be opened. This is an
offline export tool: the live server never re-encodes video for viewers; the /camera page still
plays the original file and draws the boxes itself.

The sound follows the server's settings at the time you run it (GET /api/settings): Voice on/off,
Beep, Volume, Speech speed, and the calm rules voice_gap_s / voice_repeat_s. Like the apps, only
urgent (orange) warnings are spoken. Voices come from Windows (System.Speech), so this runs on
Windows. Needs ffmpeg on PATH.

    python server/tools/render_result_video.py                 # every processed video
    python server/tools/render_result_video.py --only road_1.mp4
    python server/tools/render_result_video.py --out demo_results/processed_videos
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video_job_report import REPO, draw, get  # noqa: E402  (same drawing as the picture sheets)


def objects_at(frames: list[dict], i: int, t: float) -> dict | None:
    """The checked picture at or before t, with boxes moved smoothly towards the next one (same id)."""
    if i < 0:
        return None
    a = frames[i]
    b = frames[i + 1] if i + 1 < len(frames) else None
    step = (b["t"] - a["t"]) if b else 0.1
    if t - a["t"] > step * 2.5:
        return {**a, "objects": []}  # past the end of the checked part
    k = min(1.0, max(0.0, (t - a["t"]) / step)) if b else 0.0
    nxt = {o["id"]: o for o in (b["objects"] if b else [])}
    objs = []
    for o in a["objects"]:
        n = nxt.get(o["id"])
        objs.append({**o, "box": [v + (n["box"][j] - v) * k for j, v in enumerate(o["box"])]} if n else o)
    return {**a, "objects": objs}


def announcements(events: list[dict], s: dict) -> list[tuple[float, str]]:
    """When each urgent warning is said, with the same calm rules as the apps."""
    out: list[tuple[float, str]] = []
    last = -1e9
    said: dict[str, float] = {}
    for e in sorted(events, key=lambda e: e["t"]):
        if e["level"] != "danger":
            continue
        t, text = e["t"], e["text"]
        if t - last < s.get("voice_gap_s", 4) or t - said.get(text, -1e9) < s.get("voice_repeat_s", 15):
            continue
        out.append((t, text))
        last = said[text] = t
    return out


def speak_to_wav(text: str, wav: Path, speed: float, volume: float) -> bool:
    """Windows text-to-speech into a WAV file."""
    rate = max(-10, min(10, round((speed - 1) * 10)))
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.Rate = {rate}; $s.Volume = {round(volume * 100)};"
        f"$s.SetOutputToWaveFile('{wav}');"
        f"$s.Speak('{text.replace(chr(39), chr(39) * 2)}'); $s.Dispose()"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return r.returncode == 0 and wav.is_file() and wav.stat().st_size > 1000


def has_audio(video: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


def render(result: dict, video: Path, out: Path, s: dict, tmp: Path) -> int:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    said = announcements(result["events"], s) if (s.get("voice", True) or s.get("beep", True)) else []
    volume = float(s.get("volume", 0.85))
    sounds: list[tuple[float, Path]] = []
    beep = tmp / "beep.wav"
    if said and s.get("beep", True):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=880:duration=0.15", str(beep)], check=True)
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
    keep_road_sound = has_audio(video)
    if keep_road_sound:
        cmd += ["-i", str(video)]
    for _, wav in sounds:
        cmd += ["-i", str(wav)]
    first = 2 if keep_road_sound else 1
    parts, labels = [], []
    if keep_road_sound:
        parts.append("[1:a]volume=0.35[road]")
        labels.append("[road]")
    for n, (t, _) in enumerate(sounds):
        ms = max(0, int(t * 1000))
        parts.append(f"[{first + n}:a]adelay={ms}|{ms}[s{n}]")
        labels.append(f"[s{n}]")
    if labels:
        parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest[a]")
        cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    else:
        cmd += ["-map", "0:v"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = result["frames"]
    i, n = -1, 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        t = n / fps
        while i + 1 < len(frames) and frames[i + 1]["t"] <= t + 1e-6:
            i += 1
        img = draw(img, objects_at(frames, i, t), t)
        proc.stdin.write(np.ascontiguousarray(img).tobytes())
        n += 1
    cap.release()
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {video.name}")
    return len(said)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--out", type=Path, default=REPO / "demo_results" / "processed_videos")
    ap.add_argument("--only", help="just this video name, e.g. road_1.mp4")
    args = ap.parse_args(argv)
    if not shutil.which("ffmpeg"):
        print("ffmpeg is not on PATH")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    settings = get(args.server, "/api/settings")
    jobs = [j for j in get(args.server, "/api/videos/jobs")["jobs"] if j["status"] == "done"]
    seen: set[str] = set()
    with tempfile.TemporaryDirectory() as td:
        for job in sorted(jobs, key=lambda j: (j["name"], -(j.get("finished") or 0))):  # newest result first
            if job["path"] in seen or not (REPO / job["path"]).is_file() or (args.only and job["name"] != args.only):
                continue
            seen.add(job["path"])
            result = get(args.server, f"/api/videos/jobs/{job['id']}/result")
            out = args.out / f"{Path(job['name']).stem}_processed.mp4"
            spoken = render(result, REPO / job["path"], out, settings, Path(td))
            (args.out / f"{Path(job['name']).stem}_report.txt").write_text("\n".join(result["summary"]["lines"]) + "\n", encoding="utf-8")
            print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB, {spoken} warnings spoken - {result['summary']['headline']}")
    if not seen:
        print("no processed videos yet: process some on /camera first")
        return 1
    (args.out / "settings_used.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
