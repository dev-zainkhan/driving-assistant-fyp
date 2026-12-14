import { peakText } from "@da/client";
import { useCallback, useEffect, useState } from "react";
import { Alert, Image, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { Button, Card, Note, Page, s as ui } from "../components/ui";
import { isDriving } from "../logic";
import { C } from "../theme";

export const CAUSE_TEXT = {
  sudden_brake: "Sudden brake",
  hard_jolt: "Hard jolt",
  saved_by_driver: "Saved by driver",
};
const CAMERAS = [
  ["front", "Front"],
  ["back", "Back"],
  ["left", "Left"],
  ["right", "Right"],
];

/** An incident's date and time in words for the list. */
export function formatWhen(iso) {
  const d = new Date(iso);
  const two = (n) => String(n).padStart(2, "0");
  return `${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()} · ${two(d.getHours())}:${two(
    d.getMinutes(),
  )}`;
}

/** Seconds as m:ss. */
function clock(seconds) {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** Slide 46: every saved incident with its front picture, date, time and cause. */
export function IncidentsScreen({ da, go }) {
  const { client } = da;
  const [list, setList] = useState(null);
  const [msg, setMsg] = useState(null);
  const load = useCallback(() => {
    client
      .listIncidents()
      .then((r) => setList(r.incidents ?? r))
      .catch((e) => setMsg(e.message));
  }, [client]);
  useEffect(() => {
    load();
    return client.on("incident", load); // a new one appears at once
  }, [client, load]);
  return (
    <Page title="Saved incidents" onBack={() => go("settings")}>
      {msg ? <Note bad>{msg}</Note> : null}
      {list && !list.length ? (
        <Note>No incidents yet. Hold the live view for 1 second to save the last 90 seconds.</Note>
      ) : null}
      {(list ?? []).map((i) => (
        <Pressable key={i.id} style={[ui.card, st.item]} onPress={() => go("playback", i.id)}>
          <Image source={{ uri: client.incidentPictureUrl(i.id) }} style={st.thumb} />
          <View style={ui.grow}>
            <Text style={ui.cardTitle}>{CAUSE_TEXT[i.cause] ?? i.cause}</Text>
            <Text style={ui.small}>{formatWhen(i.happened_at)}</Text>
            <Text style={ui.small}>
              {Object.keys(i.videos ?? {}).length} cameras · {i.length_s} s before
            </Text>
          </View>
        </Pressable>
      ))}
      <Note>
        The last 90 seconds from all four cameras is always kept. Incidents stay saved until you delete them.
      </Note>
    </Page>
  );
}

/**
 * Slide 47: one incident: picture, what was measured, the warnings before it, and its videos.
 * Videos (WebM) open in the phone's browser or video player; only when parked (slide 48).
 */
export function PlaybackScreen({ da, go, id }) {
  const { client, stats } = da;
  const [inc, setInc] = useState(null);
  const [msg, setMsg] = useState(null);
  useEffect(() => {
    client
      .getIncident(id)
      .then(setInc)
      .catch((e) => setMsg(e.message));
  }, [client, id]);
  const driving = isDriving(stats);
  const remove = () =>
    Alert.alert("Delete this incident?", "Its videos are deleted too. This cannot be undone.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: async () => {
          try {
            await client.deleteIncident(id);
            go("incidents");
          } catch (e) {
            setMsg(e.message);
          }
        },
      },
    ]);
  if (!inc) {
    return (
      <Page title="Incident" onBack={() => go("incidents")}>
        <Note bad={!!msg}>{msg ?? "Loading…"}</Note>
      </Page>
    );
  }
  const measured = peakText(inc.cause, inc.peak);
  return (
    <Page
      title={CAUSE_TEXT[inc.cause] ?? "Incident"}
      onBack={() => go("incidents")}
      right={<Button label="Delete" kind="danger" onPress={remove} />}
    >
      <Text style={ui.small}>
        {formatWhen(inc.happened_at)} · {inc.length_s} s before{measured ? ` · ${measured}` : ""}
      </Text>
      <Image source={{ uri: client.incidentPictureUrl(inc.id) }} style={st.picture} resizeMode="contain" />
      <Card title="Videos">
        {driving ? (
          <Note bad>Park to watch videos: the cameras are streaming, so the car counts as driving.</Note>
        ) : (
          <View style={st.buttons}>
            {CAMERAS.filter(([c]) => inc.videos?.[c]).map(([c, name]) => (
              <Button
                key={c}
                label={name}
                kind="outline"
                onPress={() => Linking.openURL(client.incidentVideoUrl(inc.id, c))}
                style={ui.grow}
              />
            ))}
          </View>
        )}
      </Card>
      <Card title="Warnings before it">
        {(inc.warnings ?? []).length ? (
          inc.warnings.map((w, i) => (
            <View key={i} style={ui.row}>
              <Text style={st.time}>{clock(w.time_in_video_s)}</Text>
              <View style={ui.grow}>
                <Text style={[ui.rowLabel, w.colour === "orange" && { color: C.orange }]}>{w.message}</Text>
                <Text style={ui.small}>
                  {w.camera[0].toUpperCase() + w.camera.slice(1)}
                  {w.distance_m != null ? ` · ${w.distance_m} m` : ""}
                  {w.was_spoken ? " · spoken" : ""}
                </Text>
              </View>
            </View>
          ))
        ) : (
          <Note>No warnings in the saved time.</Note>
        )}
      </Card>
    </Page>
  );
}

const st = StyleSheet.create({
  item: { flexDirection: "row", alignItems: "center", gap: 14 },
  thumb: { width: 160, height: 90, borderRadius: 8, backgroundColor: "#000" },
  picture: { width: "100%", aspectRatio: 16 / 9, maxHeight: 360, backgroundColor: "#000", borderRadius: 12 },
  buttons: { flexDirection: "row", gap: 10, flexWrap: "wrap" },
  time: { color: C.muted, width: 48, fontVariant: ["tabular-nums"] },
});
