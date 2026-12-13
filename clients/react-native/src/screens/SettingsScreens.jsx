import { powerWarning } from "@da/client";
import { useCallback, useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";
import { Button, Card, LinkRow, Note, Page, Stepper, SwitchRow, Tile } from "../components/ui";

/** Slide 34 and the Settings menu. */
export function SettingsScreen({ da, go, onDisconnect }) {
  const { settings, updateSettings } = da;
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
        <LinkRow
          label="Advanced"
          hint="Cameras, screen, voice and driving help"
          onPress={() => go("advanced")}
        />
        <LinkRow
          label="Saved incidents"
          hint="Videos of the last 90 s before each incident"
          onPress={() => go("incidents")}
        />
      </Card>
      <Button label="Disconnect" kind="outline" onPress={onDisconnect} />
    </Page>
  );
}

/** Detection and alerts (slide 35): per object detect, announce and alert distance. */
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
