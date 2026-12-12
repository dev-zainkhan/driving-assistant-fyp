import { useCallback, useEffect, useState } from "react";
import { Image, StyleSheet, Text, View } from "react-native";
import Svg, { Line, Polygon } from "react-native-svg";
import { Button, Card, Note, Page, Stepper, SwitchRow, s as ui } from "../components/ui";
import { jpegDataUri } from "../frames";
import { laneFromSliders, slidersFromLane } from "../logic";
import { C } from "../theme";

/** Group the rows from GET /api/settings/advanced, keeping the server's order (as the React app). */
export function groupRows(rows) {
  const groups = [];
  for (const r of rows) {
    let g = groups.find((x) => x.name === r.group);
    if (!g) groups.push((g = { name: r.group, rows: [] }));
    g.rows.push(r);
  }
  return groups;
}

/** Advanced settings: every tuning number, grouped as the server lists them. */
export function AdvancedScreen({ da, go }) {
  const { client, settings, updateSettings } = da;
  const [rows, setRows] = useState(null);
  const [msg, setMsg] = useState(null);
  const load = useCallback(() => {
    client
      .getAdvancedSettings()
      .then(setRows)
      .catch((e) => setMsg(e.message));
  }, [client]);
  useEffect(load, [load, settings]);
  const save = async (name, value) => {
    setRows((cur) => cur?.map((r) => (r.name === name ? { ...r, value } : r)));
    await updateSettings({ [name]: value });
  };
  const reset = async () => {
    try {
      await client.resetAdvanced();
      load();
    } catch (e) {
      setMsg(e.message);
    }
  };
  return (
    <Page
      title="Advanced"
      onBack={() => go("settings")}
      right={<Button label="Reset all" kind="outline" onPress={reset} />}
    >
      <Note>For the team: changes are used at once by the laptop. Grey text = what it does.</Note>
      {msg ? <Note bad>{msg}</Note> : null}
      {settings ? (
        <Card title="Cameras">
          {["front", "left", "right", "back"].map((p) => (
            <View key={p}>
              <SwitchRow
                label={`${p[0].toUpperCase()}${p.slice(1)} camera checked`}
                value={settings.camera_on?.[p]}
                onChange={(v) => updateSettings({ camera_on: { [p]: v } })}
              />
              <Stepper
                label="Detections per second"
                value={settings.det_fps?.[p] ?? 0}
                min={0}
                max={30}
                onChange={(v) => updateSettings({ det_fps: { [p]: v } })}
              />
            </View>
          ))}
        </Card>
      ) : null}
      {(rows ? groupRows(rows) : []).map((g) => (
        <Card key={g.name} title={g.name}>
          {g.rows.map((r) =>
            r.unit === "yes/no" ? (
              <SwitchRow
                key={r.name}
                label={r.title}
                hint={r.description}
                value={!!r.value}
                onChange={(v) => save(r.name, v)}
              />
            ) : (
              <Stepper
                key={r.name}
                label={`${r.title}${r.value !== r.default ? "  · changed" : ""}`}
                hint={r.description}
                value={r.value}
                step={r.step}
                min={r.min}
                max={r.max}
                format={(v) => `${v}${r.unit ? ` ${r.unit}` : ""}`}
                onChange={(v) => save(r.name, v)}
              />
            ),
          )}
        </Card>
      ))}
    </Page>
  );
}

const CAMERAS = ["front", "back", "left", "right"];
const LANE_CAMERAS = ["front", "back"]; // the side cameras have no lane, only a distance horizon

/**
 * Lane setup: the own lane (front and back) and the distance horizon and phone height (all cameras),
 * on the camera's live picture. While this screen is open the server sends every camera's video.
 */
export function LaneSetupScreen({ da, go }) {
  const { client, settings, updateSettings } = da;
  const [camera, setCamera] = useState("front");
  const [uri, setUri] = useState(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [vals, setVals] = useState(slidersFromLane(null));
  const [dist, setDist] = useState({ horizonY: 0.45, cameraH: 1.3 });
  const [saved, setSaved] = useState(true);
  const hasLane = LANE_CAMERAS.includes(camera);

  useEffect(() => {
    client.setVideoMode("all");
    return () => client.setVideoMode("auto");
  }, [client]);
  useEffect(() => {
    setUri(null);
    let last = 0;
    return client.on("frame", (f) => {
      const now = Date.now();
      if (f.camera !== camera || now - last < 200) return; // 5 pictures a second are enough here
      last = now;
      setUri(jpegDataUri(f.jpeg));
    });
  }, [client, camera]);
  useEffect(() => {
    if (!settings) return;
    setVals(slidersFromLane(settings.zones?.[`${camera}_vehicles`]?.polygon));
    setDist({ horizonY: settings.horizon_y?.[camera] ?? 0.45, cameraH: settings.camera_height_m ?? 1.3 });
    setSaved(true);
  }, [camera, settings]);

  const set = (k) => (v) => {
    setVals({ ...vals, [k]: v });
    setSaved(false);
  };
  const setD = (k) => (v) => {
    setDist({ ...dist, [k]: v });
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
  const pct = (v) => `${Math.round(v * 100)}%`;
  const lane = laneFromSliders(vals);
  const pts = lane.map(([x, y]) => `${x * size.w},${y * size.h}`).join(" ");

  return (
    <Page
      title="Lane setup"
      onBack={() => go("settings")}
      right={<Button label={saved ? "Saved" : "Save"} disabled={saved} onPress={save} />}
    >
      <View style={st.tabs}>
        {CAMERAS.map((c) => (
          <Button
            key={c}
            label={c[0].toUpperCase() + c.slice(1)}
            kind={c === camera ? "primary" : "outline"}
            onPress={() => setCamera(c)}
            style={ui.grow}
          />
        ))}
      </View>
      <View
        style={st.view}
        onLayout={(e) => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}
      >
        {uri ? (
          <Image source={{ uri }} style={StyleSheet.absoluteFill} resizeMode="stretch" fadeDuration={0} />
        ) : (
          <Text style={st.wait}>Waiting for the {camera} camera…</Text>
        )}
        <Svg style={StyleSheet.absoluteFill} width={size.w} height={size.h}>
          {hasLane ? (
            <Polygon points={pts} fill="rgba(59,130,246,0.18)" stroke={C.blue} strokeWidth={3} />
          ) : null}
          <Line
            x1={0}
            x2={size.w}
            y1={dist.horizonY * size.h}
            y2={dist.horizonY * size.h}
            stroke={C.orange}
            strokeWidth={2}
            strokeDasharray="8,6"
          />
        </Svg>
      </View>
      {hasLane ? (
        <Card title="Own lane (blue)">
          <Stepper
            label="Horizon"
            hint="Where the road ends"
            value={vals.horizon}
            step={0.01}
            min={0.1}
            max={0.9}
            format={pct}
            onChange={set("horizon")}
          />
          <Stepper
            label="Lane width"
            hint="At the bottom of the picture"
            value={vals.width}
            step={0.02}
            min={0.1}
            max={1.2}
            format={pct}
            onChange={set("width")}
          />
          <Stepper
            label="Lane centre"
            hint="50% = phone in the middle of the car"
            value={vals.centre}
            step={0.01}
            min={0.2}
            max={0.8}
            format={pct}
            onChange={set("centre")}
          />
        </Card>
      ) : (
        <Note>Side cameras have no lane, only the distance horizon.</Note>
      )}
      <Card title="Distance (orange line)">
        <Stepper
          label="Distance horizon"
          hint="Where a flat road meets the sky, far away"
          value={dist.horizonY}
          step={0.01}
          min={0.05}
          max={0.95}
          format={pct}
          onChange={setD("horizonY")}
        />
        <Stepper
          label="Camera height"
          hint="Phone height above the road"
          value={dist.cameraH}
          step={0.1}
          min={0.3}
          max={3}
          format={(v) => `${v.toFixed(1)} m`}
          onChange={setD("cameraH")}
        />
      </Card>
    </Page>
  );
}

const st = StyleSheet.create({
  tabs: { flexDirection: "row", gap: 8 },
  view: {
    aspectRatio: 16 / 9,
    backgroundColor: "#000",
    borderRadius: 12,
    overflow: "hidden",
    justifyContent: "center",
    alignItems: "center",
    maxHeight: 360,
  },
  wait: { color: C.muted },
});
