import { useEffect, useRef, useState } from "react";
import { drawZone } from "@da/client";
import { Icon } from "../components/Icon";
import { laneFromSliders, slidersFromLane } from "../logic";
import { PageHeader } from "./common";

const DEFAULT = { horizon: 0.45, width: 0.64, centre: 0.5 };
const CAMERAS = [
  ["front", "Front"],
  ["back", "Back"],
  ["left", "Left"],
  ["right", "Right"],
];
const LANE_CAMERAS = ["front", "back"]; // the side cameras have no lane, only a distance horizon
const DEFAULT_HORIZON_Y = 0.45; // server default until it is measured on the mounted phone
const DEFAULT_CAMERA_H = 1.3;

/** A labelled slider for one lane corner or the horizon. */
function Slider({ label, hint, value, min, max, onChange, step = 0.005, unit = "%" }) {
  return (
    <label className="lp-slider">
      <span className="lp-slider-top">
        <b>{label}</b>
        <span className="lp-mono">
          {unit === "%" ? `${Math.round(value * 100)}%` : `${value.toFixed(1)} ${unit}`}
        </span>
      </span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <small>{hint}</small>
    </label>
  );
}

/**
 * Settings > Lane setup. Every phone is mounted a bit differently, so the "own lane" area
 * (only cars inside it can warn; parked cars and oncoming traffic stay white) is set per
 * camera on its live picture: move Horizon to where the road ends, then fit the width.
 *
 * Distance (2026-12-09): the orange line is the camera's real horizon (`horizon_y`, where a flat
 * road would meet the sky) and the phone's height above the road (`camera_height_m`). The server
 * uses both for the distance to potholes and speed breakers. Drag the orange line on the picture
 * or use its slider; until it is set the server uses 0.45.
 */
export function LaneSetupPage({ da, go }) {
  const { client, settings, updateSettings, cameras } = da;
  const [camera, setCamera] = useState("front");
  const [vals, setVals] = useState(null);
  const [dist, setDist] = useState(null); // { horizonY, cameraH }
  const hasLane = LANE_CAMERAS.includes(camera);
  const distRef = useRef(dist);
  distRef.current = dist;
  const [saved, setSaved] = useState(false);
  const canvasRef = useRef(null);
  const bitmapRef = useRef(null);
  const valsRef = useRef(vals);
  valsRef.current = vals;

  // load the saved lane of the chosen camera
  useEffect(() => {
    if (!settings) return;
    setVals(slidersFromLane(settings.zones?.[`${camera}_vehicles`]?.polygon));
    setDist({
      horizonY: settings.horizon_y?.[camera] ?? DEFAULT_HORIZON_Y,
      cameraH: settings.camera_height_m ?? DEFAULT_CAMERA_H,
    });
    setSaved(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [camera, settings === null]);

  // live picture of that camera (ask the server for every camera while this page is open)
  useEffect(() => {
    client.setVideoMode("all");
    let busy = false;
    const off = client.on("frame", (f) => {
      if (f.camera !== camera || busy) return;
      busy = true;
      createImageBitmap(new Blob([f.jpeg], { type: "image/jpeg" }))
        .then((bmp) => {
          bitmapRef.current?.close();
          bitmapRef.current = bmp;
        })
        .catch(() => {})
        .finally(() => (busy = false));
    });
    let raf = 0;
    const draw = () => {
      raf = requestAnimationFrame(draw);
      const canvas = canvasRef.current;
      const v = valsRef.current;
      if (!canvas || !v) return;
      const ctx = canvas.getContext("2d");
      const W = canvas.width,
        H = canvas.height;
      ctx.fillStyle = "#111";
      ctx.fillRect(0, 0, W, H);
      if (bitmapRef.current) ctx.drawImage(bitmapRef.current, 0, 0, W, H);
      const crop = { sx: 0, sy: 0, sw: W, sh: H };
      if (LANE_CAMERAS.includes(camera)) {
        drawZone(ctx, laneFromSliders(v, "people"), crop, W, H, W, H, "rgba(34,197,94,0.95)", 1.5);
        drawZone(ctx, laneFromSliders(v), crop, W, H, W, H, "rgba(59,130,246,0.95)", 1.5);
        // horizon guide of the lane
        ctx.save();
        ctx.strokeStyle = "rgba(250,204,21,0.9)";
        ctx.setLineDash([10, 8]);
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(0, v.horizon * H);
        ctx.lineTo(W, v.horizon * H);
        ctx.stroke();
        ctx.restore();
      }
      // the camera's real horizon, for distances (drag it)
      const d = distRef.current;
      if (d) {
        ctx.save();
        ctx.strokeStyle = "rgba(249,115,22,0.95)";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(0, d.horizonY * H);
        ctx.lineTo(W, d.horizonY * H);
        ctx.stroke();
        ctx.fillStyle = "rgba(249,115,22,0.95)";
        ctx.font = "bold 20px system-ui, sans-serif";
        ctx.fillText("Distance horizon", 12, d.horizonY * H - 8);
        ctx.restore();
      }
    };
    raf = requestAnimationFrame(draw);
    return () => {
      off();
      cancelAnimationFrame(raf);
      bitmapRef.current?.close();
      bitmapRef.current = null;
      client.setVideoMode("auto");
    };
  }, [client, camera]);

  if (!vals || !dist) return null;
  const setD = (k) => (v) => {
    setDist({ ...dist, [k]: v });
    setSaved(false);
  };
  // drag on the picture = move the orange distance horizon
  const dragHorizon = (e) => {
    if (e.type === "pointermove" && e.buttons !== 1) return;
    const r = e.currentTarget.getBoundingClientRect();
    const y = Math.min(0.95, Math.max(0.05, (e.clientY - r.top) / r.height));
    setD("horizonY")(Math.round(y * 200) / 200);
  };
  const set = (k) => (v) => {
    setVals({ ...vals, [k]: v });
    setSaved(false);
  };
  const save = async () => {
    const change = { horizon_y: { [camera]: dist.horizonY }, camera_height_m: dist.cameraH };
    if (hasLane) {
      change.zones = {
        [`${camera}_vehicles`]: { polygon: laneFromSliders(vals) },
        [`${camera}_people`]: { polygon: laneFromSliders(vals, "people") },
      };
    }
    await updateSettings(change);
    setSaved(true);
  };

  return (
    <div className="lp">
      <PageHeader
        title="Lane setup"
        onBack={() => go("settings")}
        right={
          <span className="lane-tabs">
            {CAMERAS.map(([key, label]) => (
              <button
                key={key}
                className={`lp-btn ${camera === key ? "lane-tab-on" : ""}`}
                onClick={() => setCamera(key)}
              >
                {label}
              </button>
            ))}
          </span>
        }
      />
      <div className="lane-split">
        <div className="lp-card lane-view">
          <canvas
            ref={canvasRef}
            width={960}
            height={540}
            onPointerDown={dragHorizon}
            onPointerMove={dragHorizon}
            style={{ touchAction: "none", cursor: "ns-resize" }}
          />
          {cameras[camera] !== "online" && (
            <p className="lp-note">The {camera} camera is not connected: start it to see its picture.</p>
          )}
          <p className="lp-note">
            {hasLane && (
              <>
                <b style={{ color: "#2563eb" }}>Blue</b>: a car must be inside to warn.{" "}
                <b style={{ color: "#16a34a" }}>Green</b>: the same for people.{" "}
                <b style={{ color: "#ca8a04" }}>Yellow line</b>: top of the lane.{" "}
              </>
            )}
            <b style={{ color: "#ea580c" }}>Orange line</b>: the real horizon, for distances (drag it).
          </p>
        </div>
        <div className="lp-card">
          {hasLane && (
            <>
              <h2>
                <Icon name="eye" /> Fit the lane
              </h2>
              <Slider
                label="Horizon"
                hint="Move the yellow line to where the road ends."
                value={vals.horizon}
                min={0.3}
                max={0.95}
                onChange={set("horizon")}
              />
              <Slider
                label="Lane width"
                hint="Our own lane at the bottom of the picture."
                value={vals.width}
                min={0.25}
                max={1}
                onChange={set("width")}
              />
              <Slider
                label="Lane centre"
                hint="Move left or right if the phone is not in the middle."
                value={vals.centre}
                min={0.3}
                max={0.7}
                onChange={set("centre")}
              />
            </>
          )}
          <h2>
            <Icon name="eye" /> Distance
          </h2>
          <Slider
            label="Distance horizon"
            hint="Where a flat road would meet the sky (the orange line). Used for the distance to potholes and speed breakers."
            value={dist.horizonY}
            min={0.05}
            max={0.95}
            onChange={setD("horizonY")}
          />
          <Slider
            label="Camera height"
            hint="Phone height above the road (all cameras). Measure it on the car."
            value={dist.cameraH}
            min={0.5}
            max={3}
            step={0.1}
            unit="m"
            onChange={setD("cameraH")}
          />
          <div className="lp-spacer" />
          <div className="lp-btnrow">
            <button className="lp-primary lp-small" onClick={save}>
              <Icon name="check" /> Save
            </button>
            <button
              className="lp-btn"
              onClick={() => {
                setVals(DEFAULT);
                setDist({ horizonY: DEFAULT_HORIZON_Y, cameraH: DEFAULT_CAMERA_H });
                setSaved(false);
              }}
            >
              <Icon name="reset" /> Default
            </button>
          </div>
          {saved && (
            <p className="lp-note lp-okay">
              Saved. {hasLane ? "Warnings use the new lane now." : "Distances use the new horizon now."}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
