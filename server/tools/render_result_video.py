"""Make a phone-playable MP4 of each processed video: boxes, warnings and the spoken warnings burned in.

The server makes these files itself for the videos chosen on /camera (app/core/processed_video.py,
server/data/processed/). This tool makes them for every processed video, e.g. to share results.
The sound follows the server's settings now. Needs ffmpeg on PATH (Windows for the voice).

    python server/tools/render_result_video.py                 # every processed video
    python server/tools/render_result_video.py --only front.mp4 --full
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # server/ (for app.*)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app.core.processed_video import MAX_SIDE, render  # noqa: E402
from video_job_report import REPO, get  # noqa: E402


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--out", type=Path, default=REPO / "demo_results" / "processed_videos")
    ap.add_argument("--only", help="just this video name, e.g. front.mp4")
    ap.add_argument("--full", action="store_true", help=f"keep the original size (default: long side {MAX_SIDE} px)")
    args = ap.parse_args(argv)
    if not shutil.which("ffmpeg"):
        print("ffmpeg is not on PATH")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    settings = get(args.server, "/api/settings")
    jobs = [j for j in get(args.server, "/api/videos/jobs")["jobs"] if j["status"] == "done"]
    seen: set[tuple[str, str]] = set()
    with tempfile.TemporaryDirectory() as td:
        for job in sorted(jobs, key=lambda j: (j["name"], -(j.get("finished") or 0))):  # newest result first
            cam = job.get("camera", "front")
            if (job["path"], cam) in seen or not (REPO / job["path"]).is_file() or (args.only and job["name"] != args.only):
                continue
            seen.add((job["path"], cam))
            result = get(args.server, f"/api/videos/jobs/{job['id']}/result")
            out = args.out / f"{Path(job['name']).stem}_{cam}_processed.mp4"
            spoken = render(result, REPO / job["path"], out, settings, Path(td), max_side=100000 if args.full else MAX_SIDE)
            (args.out / f"{out.stem}_report.txt").write_text("\n".join(result["summary"]["lines"]) + "\n", encoding="utf-8")
            print(f"{out.name}: {out.stat().st_size / 1e6:.1f} MB, {spoken} warnings spoken - {result['summary']['headline']}")
    if not seen:
        print("no processed videos yet: process some on /camera first")
        return 1
    (args.out / "settings_used.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
