"""The one inference thread: owns the model and the GPU.

Every few ms it finds cameras that are due (their det_fps interval passed and their
slot holds a frame newer than the last one detected), decodes those JPEGs, runs one
batched predict call and hands results to the runtime. JPEG decoding and the model
run ONLY here, never on the event loop.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import TYPE_CHECKING

import cv2
import numpy as np

from app.core.lights import light_colour
from app.core.protocol import group_of
from app.core.road_objects import ground_distance_m
from app.core.night import enhance, is_dark

if TYPE_CHECKING:
    from app.core.runtime import Runtime

log = logging.getLogger("da.scheduler")

PRIORITY = ("front", "back", "left", "right")
PERIPHERAL_PRIORITY = ("left", "right", "front", "back")  # slide 36: side cameras get top priority
ROAD_CAMERAS = ("front", "back")  # the road model runs on these (side cameras look at the kerb)
IDLE_SLEEP_S = 0.005
TICK_EVERY_S = 0.1


def flat_horizon(settings, camera: str) -> float:
    """Horizon height for the flat-ground distance: from Lane setup, else the setting."""
    z = settings.zones.get(f"{camera}_vehicles")
    if z is not None and z.polygon and len(z.polygon) == 4:
        return float(z.polygon[3][1])
    return settings.flat_horizon


class InferenceThread(threading.Thread):
    def __init__(self, runtime: "Runtime") -> None:
        super().__init__(name="inference", daemon=True)
        self.rt = runtime
        self._halt = threading.Event()
        self._last_version = {p: 0 for p in PRIORITY}
        self._next_due = {p: 0.0 for p in PRIORITY}
        self._road_due = {p: 0.0 for p in PRIORITY}
        self._ocr_due = 0.0
        self._extra_due = 0.0
        self._extra_cache: tuple[float, list] | None = None  # (time, detections) from our own model

    def stop(self) -> None:
        self._halt.set()

    def run(self) -> None:
        try:
            det = self.rt.detector_factory(self.rt.settings)
            det.warmup()
            self.rt.detector = det
            log.info("detector ready on %s", det.device)
        except Exception:
            log.exception("detector failed to load")
            self.rt.detector_error = True
            return
        try:
            if hasattr(det, "load_extra") and det.load_extra():
                log.info("our road objects model is on (potholes, speed breakers, road signs)")
        except Exception:
            log.exception("our road objects model failed to load; continuing without it")
        self._load_road_model(det.device)
        self._start_board_reader()

        self._last_tick = 0.0
        while not self._halt.is_set():
            self.rt.infer_heartbeat = time.monotonic()
            try:
                self._step()
            except Exception:
                # Never let one bad frame or bug stop detection for the rest of the drive.
                self.rt.infer_errors += 1
                log.exception("inference step failed (%d so far); continuing", self.rt.infer_errors)
                time.sleep(0.05)

    def _load_road_model(self, device: str) -> None:
        """The road model is optional: without it the Lane setup area is used."""
        from app.core.runtime import default_detector_factory

        if self.rt.road_factory is None and self.rt.detector_factory is not default_detector_factory:
            return  # tests with a fake detector: no real road model unless they give one
        try:
            if self.rt.road_factory is not None:
                seg = self.rt.road_factory(device)
            else:
                from app.core.road import RoadSegmenter

                seg = RoadSegmenter(device)
                seg.warmup()
            self.rt.road_segmenter = seg
        except Exception:
            log.exception("road model not available; using the Lane setup area")

    def _start_board_reader(self) -> None:
        """Sign board reading (EasyOCR) is optional and runs in its own thread."""
        from app.core.ocr import OCR_DIR, BoardReader
        from app.core.runtime import default_detector_factory

        if self.rt.ocr_factory is None and (self.rt.detector_factory is not default_detector_factory or not OCR_DIR.exists()):
            return  # tests with a fake detector, or the OCR models are not downloaded
        try:
            reader = BoardReader(self.rt.settings, self.rt.set_board, self.rt.ocr_factory)
            reader.start()
            self.rt.board_reader = reader
        except Exception:
            log.exception("sign board reader not started")

    def _maybe_ocr(self, pos: str, img, dets, frame, now: float) -> None:
        """Hand the newest front picture to the sign board reader a few times per second."""
        s = self.rt.settings
        reader = self.rt.board_reader
        boards = s.alerts.get("sign_boards")
        if pos != "front" or reader is None or not reader.ready or s.ocr_fps <= 0 or now < self._ocr_due:
            return
        if boards is not None and not boards.detect:
            return
        self._ocr_due = now + 1.0 / s.ocr_fps
        vehicles = [d.box for d in dets if group_of(d.cls) == "vehicles"]
        reader.offer(img, vehicles, frame.server_ts_ms / 1000)

    def _extra_dets(self, pos: str, img, now: float) -> list:
        """Potholes, speed breakers and road signs (our own model), front camera only.

        It runs road_objects_fps times per second; in between, its last result is reused so
        the tracker sees these objects in every round (they need two rounds in a row to warn).
        """
        det = self.rt.detector
        s = self.rt.settings
        if pos != "front" or getattr(det, "extra", None) is None or s.road_objects_fps <= 0:
            return []
        if now >= self._extra_due:
            self._extra_due = now + 1.0 / s.road_objects_fps
            dets = det.predict_extra([img])[0]
            h, w = img.shape[:2]
            horizon = flat_horizon(s, pos)
            for d in dets:
                if d.cls in ("pothole", "speed breaker"):
                    d.distance_m = ground_distance_m(d.box, w, h, horizon, s.camera_height_m, s.hfov_deg)
            self._extra_cache = (now, dets)
            return list(dets)
        if self._extra_cache and now - self._extra_cache[0] <= 1.5 / s.road_objects_fps:
            return list(self._extra_cache[1])
        return []

    def _maybe_road(self, pos: str, img, frame, now: float) -> None:
        """Run the road model on this picture if this camera is due (front/back only)."""
        s = self.rt.settings
        seg = self.rt.road_segmenter
        if seg is None or not s.road_auto or pos not in ROAD_CAMERAS or s.road_fps <= 0 or now < self._road_due[pos]:
            return
        self._road_due[pos] = now + 1.0 / s.road_fps
        mask = seg.predict(img, frame.server_ts_ms / 1000, s.road_min_area)
        self.rt.pipelines[pos].set_road(mask)

    def _step(self) -> None:
        now = time.monotonic()
        if now - self._last_tick >= TICK_EVERY_S:
            self.rt.tick_warnings()
            self._last_tick = now
        rates = self.rt.settings.det_fps
        due = []
        order = PERIPHERAL_PRIORITY if self.rt.settings.vision.peripheral_vision else PRIORITY
        for pos in order:
            fps = getattr(rates, pos)
            if fps <= 0 or not self.rt.settings.camera_on.get(pos, True) or now < self._next_due[pos]:
                continue
            frame, version = self.rt.frame_store.get(pos)
            if frame is None or version == self._last_version[pos]:
                continue
            due.append((pos, frame, version))
            # Keep a fixed schedule (next = previous due + interval) so waiting for a
            # 30 fps frame does not lower the average rate; never schedule in the past.
            self._next_due[pos] = max(self._next_due[pos] + 1.0 / fps, now)
        if not due:
            time.sleep(IDLE_SLEEP_S)
            return

        batch_pos, batch_frames, images = [], [], []
        for pos, frame, version in due:
            self._last_version[pos] = version
            img = cv2.imdecode(np.frombuffer(frame.jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                log.warning("bad JPEG from %s seq %s", pos, frame.seq)
                continue
            batch_pos.append(pos)
            batch_frames.append(frame)
            images.append(img)
        # Night vision: the AI gets a brightened copy of dark pictures (the apps' video is untouched).
        s = self.rt.settings
        ai_images = [
            enhance(img, s.night_clahe_clip, s.night_gamma) if s.night_enhance and is_dark(img, s.night_dark_level) else img
            for img in images
        ]
        if not images:
            return
        try:
            results = self.rt.detector.predict(ai_images)
        except Exception:
            log.exception("predict failed")
            time.sleep(0.1)
            return
        infer_ms = getattr(self.rt.detector, "last_infer_ms", 0.0)
        for pos, frame, img, dets in zip(batch_pos, batch_frames, ai_images, results):
            h, w = img.shape[:2]
            try:
                dets = dets + self._extra_dets(pos, img, now)
            except Exception:
                log.exception("our road objects model failed on %s; skipping it this time", pos)
            for d in dets:
                if d.cls == "traffic light":
                    d.state = light_colour(img, d.box)  # red / yellow / green
            try:
                self._maybe_ocr(pos, img, dets, frame, now)
            except Exception:
                log.exception("handing a picture to the sign board reader failed")
            try:
                self._maybe_road(pos, img, frame, now)  # before the warnings, so they use it
            except Exception:
                self.rt.infer_errors += 1
                log.exception("road model failed on %s; using the Lane setup area", pos)
            try:
                self.rt.process_detections(pos, frame, dets, w, h, infer_ms)
            except Exception:
                self.rt.infer_errors += 1
                log.exception("processing %s failed; its tracks are reset, other cameras continue", pos)
                self.rt.pipelines[pos].reset()  # drop any half-updated (broken) track
