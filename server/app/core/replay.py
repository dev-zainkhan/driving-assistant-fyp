"""Chosen videos play in the apps as their camera, with the boxes saved when they were processed.

Each camera's video is chosen on /camera (app/core/playlist.py; the four backup videos by default).
When it is processed, the server plays it as that camera (a file source) and,
instead of running the models again, sends the saved boxes and warnings for each picture (by its
time in the video). So the apps show the full processed result at 30 fps and the GPU stays free.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass

from app.core.runtime import zone_name


def fit_transform(src_w: int, src_h: int, dst_w: int, dst_h: int) -> tuple[float, float, float, float]:
    """(ox, oy, sx, sy): a 0..1 point of the source picture lands at (ox + x*sx, oy + y*sy) of the
    stream picture, which holds the source fitted inside with black bars (file_source.fit)."""
    if src_w <= 0 or src_h <= 0:
        return 0.0, 0.0, 1.0, 1.0
    k = min(dst_w / src_w, dst_h / src_h)
    nw, nh = src_w * k, src_h * k
    return (dst_w - nw) / 2 / dst_w, (dst_h - nh) / 2 / dst_h, nw / dst_w, nh / dst_h


@dataclass
class Replay:
    """The saved result of one processed video, ready to give overlays by video time."""

    camera: str
    job_id: str
    name: str
    frames: list[dict]
    transform: tuple[float, float, float, float]

    @classmethod
    def from_result(cls, camera: str, job_id: str, result: dict, stream_w: int, stream_h: int) -> "Replay":
        """Get a processed result ready to play inside the stream picture size."""
        tf = fit_transform(result.get("width") or stream_w, result.get("height") or stream_h, stream_w, stream_h)
        return cls(camera=camera, job_id=job_id, name=result.get("name", ""), frames=result.get("frames", []), transform=tf)

    def _box(self, box) -> list[float]:
        """Move a saved box into the stream picture (which may have black bars)."""
        ox, oy, sx, sy = self.transform
        x1, y1, x2, y2 = box
        return [round(ox + x1 * sx, 4), round(oy + y1 * sy, 4), round(ox + x2 * sx, 4), round(oy + y2 * sy, 4)]

    def at(self, t: float) -> tuple[list[dict], dict, list | None]:
        """Objects (protocol `overlay` format), warning and road at video time t. Boxes move
        smoothly between two checked pictures when the same object is in both."""
        times = [f["t"] for f in self.frames]  # small lists (10 per second of video): fine
        i = bisect.bisect_right(times, t + 1e-6) - 1
        if i < 0:
            return [], {"level": "none", "codes": [], "text": ""}, None
        a = self.frames[i]
        b = self.frames[i + 1] if i + 1 < len(self.frames) else None
        step = (b["t"] - a["t"]) if b else 0.1
        warning = a.get("warning") or {}
        warning = {"level": warning.get("level", "none"), "codes": list(warning.get("codes", [])), "text": warning.get("text", "")}
        if t - a["t"] > step * 2.5:  # past the checked part
            return [], warning, None
        k = min(1.0, max(0.0, (t - a["t"]) / step)) if b else 0.0
        nxt = {o["id"]: o for o in (b["objects"] if b else [])}
        objects = []
        for o in a["objects"]:
            n = nxt.get(o["id"])
            box = [v + (n["box"][j] - v) * k for j, v in enumerate(o["box"])] if n else o["box"]
            box = self._box(box)
            objects.append({
                "track_id": o["id"],
                "cls": o["cls"],
                "conf": o.get("conf", 1.0),
                "box": box,
                "predicted": k > 0,
                "zone": zone_name(box),
                "distance_m": o.get("distance_m"),
                "level": o.get("level", "none"),
                "state": o.get("state"),
                "label": o.get("label"),
                "text": o.get("text"),  # sign boards: what was read
                "near": o.get("near"),
            })
        road = a.get("road")
        if road:
            ox, oy, sx, sy = self.transform
            road = [[[round(ox + x * sx, 4), round(oy + y * sy, 4)] for x, y in poly] for poly in road]
        return objects, warning, road
