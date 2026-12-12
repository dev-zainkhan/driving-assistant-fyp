import { POSITIONS, powerWarning } from "@da/client";
import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Button, Card, LinkRow, Note, Page, Stepper, SwitchRow, Tile, s as ui } from "../components/ui";

/** Slide 34 and the Settings menu. */
export function SettingsScreen({ da, go, onDisconnect }) {
  const { settings, updateSettings, client } = da;
  if (!settings) {
    return (
      <Page title="Settings" onBack={() => go("live")}>
        <Note>Waiting for the server…</Note>
      </Page>
    );
  }
  const alerts = Object.values(settings.alerts);
  const on = alerts.filter((a) => a.detect).length;
  return (
    <Page title="Settings" onBack={() => go("live")}>
      <Card title="Voice and audio">
        <SwitchRow
          label="Voice assistance"
          hint="Speak orange warnings"
          value={settings.voice}
          onChange={(v) => updateSettings({ voice: v })}
        />
        <Stepper
          label="Voice volume"
          value={settings.volume}
          step={0.05}
          min={0}
          max={1}
          format={(v) => `${Math.round(v * 100)}%`}
          onChange={(v) => updateSettings({ volume: v })}
        />
        <Stepper
          label="Speech speed"
          value={settings.speech_speed}
          step={0.1}
          min={0.5}
          max={2}
          format={(v) => `${v.toFixed(1)}x`}
          onChange={(v) => updateSettings({ speech_speed: v })}
        />
      </Card>
      <Card title="Detection & alerts">
        <LinkRow
          label="Detection & alerts"
          hint={`${on} of ${alerts.length} objects detected`}
          onPress={() => go("alerts")}
        />
        <LinkRow
          label="Vision type"
          hint="Peripheral vision, night blindness, night vision"
          onPress={() => go("vision")}
        />
        <LinkRow label="System status" hint="Cameras, server and audio" onPress={() => go("status")} />
        <LinkRow label="Lane setup" hint="Own lane and distance for each camera" onPress={() => go("lane")} />
        <LinkRow label="Advanced" hint="Fine-tuning numbers (for the team)" onPress={() => go("advanced")} />
        <LinkRow
          label="Saved incidents"
          hint="Videos of the last 90 s before each incident"
          onPress={() => go("incidents")}
        />
      </Card>
      <BackupMode client={client} />
      <Button label="Disconnect" kind="outline" onPress={onDisconnect} />
    </Page>
  );
}

/** Pick a video for each position by name: "front.mp4", "road_left.mov", ... (same as the React app). */
export function autoPick(videos) {
  const out = {};
  for (const p of POSITIONS) {
    const hit = videos.find((v) => v.name.toLowerCase().includes(p));
    if (hit) out[p] = hit.path;
  }
  return out;
}

/** Backup mode (FR-S9): the laptop plays video files as the four cameras. */
function BackupMode({ client }) {
  const [videos, setVideos] = useState([]);
  const [folder, setFolder] = useState("videos");
  const [pick, setPick] = useState({});
  const [running, setRunning] = useState({});
  const [msg, setMsg] = useState(null);
  const refresh = useCallback(async () => {
    try {
      const [v, r] = await Promise.all([client.listVideos(), client.getFileSources()]);
      setVideos(v.videos);
      setFolder(v.folder);
      setRunning(r.running);
      setPick((cur) => (Object.keys(cur).length ? cur : autoPick(v.videos)));
    } catch (e) {
      setMsg(e.message);
    }
  }, [client]);
  useEffect(() => {
    refresh();
  }, [refresh]);
  const next = (p) => {
    // tap a position to go through the videos (no dropdown in React Native core)
    const i = videos.findIndex((v) => v.path === pick[p]);
    const n = videos[(i + 1) % (videos.length + 1)];
    setPick({ ...pick, [p]: n?.path });
  };
  const start = async () => {
    const files = Object.fromEntries(Object.entries(pick).filter(([, v]) => v));
    if (!Object.keys(files).length) return setMsg("Choose at least one video.");
    try {
      const r = await client.startFileSources(files);
      setMsg(`Started: ${r.started.join(", ")}`);
    } catch (e) {
      setMsg(e.message);
    }
    refresh();
  };
  const stop = async () => {
    await client.stopFileSources().catch(() => {});
    setMsg("Backup mode stopped.");
    refresh();
  };
  const isRunning = Object.keys(running).length > 0;
  return (
    <Card title="Backup mode (no phones)">
      <Note>
        The laptop plays videos from the {folder} folder as the four cameras. Tap a camera to change its
        video.
      </Note>
      {POSITIONS.map((p) => (
        <Pressable key={p} style={ui.row} onPress={() => next(p)}>
          <Text style={[ui.rowLabel, st.pos]}>{p}</Text>
          <Text style={[ui.small, ui.grow]} numberOfLines={1}>
            {videos.find((v) => v.path === pick[p])?.name ?? "none"}
            {running[p] ? "  · playing" : ""}
          </Text>
        </Pressable>
      ))}
      <View style={st.buttons}>
        <Button label="Start" onPress={start} style={ui.grow} />
        <Button label="Stop" kind="outline" disabled={!isRunning} onPress={stop} style={ui.grow} />
      </View>
      {msg ? <Note>{msg}</Note> : null}
    </Card>
  );
}

/** Slide 35: for each object, detect it, announce it, at what distance, and whether to show text. */
export function AlertsScreen({ da, go }) {
  const { settings, updateSettings, resetAlerts } = da;
  if (!settings) return null;
  const set = (name, change) => updateSettings({ alerts: { [name]: change } });
  return (
    <Page
      title="Detection & alerts"
      onBack={() => go("settings")}
      right={<Button label="Reset to recommended" kind="outline" onPress={resetAlerts} />}
    >
      {Object.entries(settings.alerts).map(([name, a]) => (
        <Card key={name} title={`${a.title}${a.is_safety ? "  · Safety" : ""}`} style={!a.detect && st.off}>
          <SwitchRow label="Detect" value={a.detect} onChange={(v) => set(name, { detect: v })} />
          <SwitchRow label="Announce" value={a.announce} onChange={(v) => set(name, { announce: v })} />
          <Stepper
            label="Alert distance"
            hint={`Recommended ${a.recommended_m} m`}
            value={Math.round(a.alert_at_m)}
            min={a.min_m}
            max={a.max_m}
            format={(v) => `${v} m`}
            onChange={(v) => set(name, { alert_at_m: v })}
          />
          <SwitchRow label="Show text" value={a.show_text} onChange={(v) => set(name, { show_text: v })} />
        </Card>
      ))}
      <Note>Changes are saved at once on the laptop and used by every screen connected to it.</Note>
    </Page>
  );
}

const CAMERA_TITLE = {
  front: "Front camera",
  back: "Rear camera",
  left: "Left camera",
  right: "Right camera",
};

/** Slide 44: cameras, server and audio at a glance, with Check again. */
export function StatusScreen({ da, go }) {
  const { client, cameras } = da;
  const [health, setHealth] = useState(null);
  const [serverOk, setServerOk] = useState(null);
  const check = useCallback(() => {
    setServerOk(null);
    client
      .getHealth()
      .then((h) => {
        setHealth(h);
        setServerOk(true);
      })
      .catch(() => setServerOk(false));
  }, [client]);
  useEffect(check, [check]);
  const ready = serverOk && health?.detector === "ready";
  const serverText =
    serverOk === null
      ? "Checking…"
      : !serverOk
        ? "Not reachable"
        : health?.detector !== "ready"
          ? `Model ${health?.detector}`
          : health?.power?.on_battery
            ? "Model loaded · on battery, plug in the charger"
            : "Model loaded";
  return (
    <Page
      title="System status"
      onBack={() => go("settings")}
      right={<Button label="Check again" kind="outline" onPress={check} />}
    >
      {powerWarning(health?.power) ? <Note bad>{powerWarning(health?.power)}</Note> : null}
      <View style={st.tiles}>
        {["front", "back", "left", "right"].map((p) => (
          <Tile
            key={p}
            title={CAMERA_TITLE[p]}
            text={cameras[p] === "online" ? "Connected" : "Not connected"}
            ok={cameras[p] === "online"}
          />
        ))}
        <Tile
          title="Server"
          text={serverText}
          ok={serverOk === null ? null : ready && !health?.power?.on_battery}
        />
        <Tile title="Audio" text="Speaker ready" ok />
      </View>
    </Page>
  );
}

const st = StyleSheet.create({
  pos: { width: 60, textTransform: "capitalize" },
  buttons: { flexDirection: "row", gap: 10 },
  off: { opacity: 0.6 },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
});
