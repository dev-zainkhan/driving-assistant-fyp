import { powerWarning, processingPageUrl } from "@da/client";
import { useEffect, useRef, useState } from "react";
import {
  Linking,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  useWindowDimensions,
} from "react-native";
import { Button, Card, Note, Page, Tile, s as ui } from "../components/ui";
import { missingCameras, missingText } from "../logic";
import { C } from "../theme";
import { say } from "../voice";

/**
 * Start screen: the laptop's address (same Wi-Fi), then Start.
 * The app runs in landscape, so on a wide screen the title sits on the left and the form on the
 * right: everything fits without scrolling. It only scrolls when the keyboard covers part of it.
 */
export function StartScreen({ initialServer, onStart }) {
  const [server, setServer] = useState(initialServer);
  const [bad, setBad] = useState(false);
  const [opened, setOpened] = useState(null); // the video processing page we opened
  const { width, height } = useWindowDimensions();
  const wide = width > height;
  const start = () => {
    // "<laptop>:8000/camera": give whole videos to the server (checked fully, then shown) in
    // the phone's browser, where choosing video files works.
    const typed = (server ?? "").trim().replace(/\/+$/, "");
    if (/\/camera$/i.test(typed)) {
      const host = cleanServerAddress(typed.replace(/\/camera$/i, ""));
      if (!host) return setBad(true);
      const page = processingPageUrl(`${host}/camera`);
      setOpened(page);
      Linking.openURL(page).catch(() => setBad(true));
      return;
    }
    const address = cleanServerAddress(server);
    // Android's WebSocket throws (and closes the app) on an address it can't read, so check first.
    if (!address) return setBad(true);
    setServer(address);
    onStart(address);
  };
  return (
    <ScrollView
      style={ui.page}
      contentContainerStyle={[st.start, wide && st.startWide]}
      keyboardShouldPersistTaps="handled"
      showsVerticalScrollIndicator={false}
    >
      <View style={wide ? st.half : null}>
        <Text style={[st.brand, wide && st.brandWide]}>Driving Assistant</Text>
        <Text style={st.lead}>Four phone cameras, one laptop, warnings you can hear.</Text>
      </View>
      <Card title="Laptop server" style={wide ? st.half : null}>
        <TextInput
          value={server}
          onChangeText={(t) => {
            setServer(t);
            setBad(false);
            setOpened(null);
          }}
          onSubmitEditing={start}
          returnKeyType="go"
          placeholder="192.168.1.10:8000"
          placeholderTextColor={C.muted}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          style={st.input}
        />
        {bad ? (
          <Note bad>Type the address like 192.168.1.10:8000 (numbers, dots and the port).</Note>
        ) : opened ? (
          <Note>Opened the video processing page in the browser: {opened}</Note>
        ) : (
          <Note>
            The laptop's address on the same Wi-Fi, shown when the server starts. Add /camera to give whole
            videos to process.
          </Note>
        )}
        <Button label="Start Driving Assistant" disabled={!server.trim()} onPress={start} />
      </Card>
    </ScrollView>
  );
}

/**
 * The typed server address made safe to connect to, or null when it can't be one.
 * Spaces are removed and a comma typed for a dot is fixed: "192,168.1.10 : 8000" -> "192.168.1.10:8000".
 */
export function cleanServerAddress(text) {
  const t = (text ?? "").replace(/\s+/g, "").replace(/,/g, ".").replace(/\/+$/, "");
  const m = /^(https?:\/\/)?([A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*)(:(\d{1,5}))?$/.exec(t);
  if (!m || (m[5] && Number(m[5]) > 65535)) return null;
  return t;
}

export const VISION = [
  {
    key: "peripheral_vision",
    title: "Peripheral vision",
    text: "Hard to see things at the sides",
    changes: [
      "Give the side cameras top priority",
      "Warn earlier about things at your sides",
      "Always say left, right or behind",
    ],
  },
  {
    key: "night_blindness",
    title: "Night blindness",
    text: "Hard to see in low light or at night",
    changes: [
      "Turn night vision on when it gets dark",
      "Use thick, labelled boxes with distances",
      "Speak every orange warning",
    ],
  },
  {
    key: "night_vision",
    title: "Night vision",
    text: "Use the night camera view all the time",
    changes: ["Brighten every camera picture", "Use thick, labelled boxes with distances"],
  },
];

/** Slides 6-13 (setup) and 36-43 (from Settings): pick any vision types, then Save / Continue. */
export function VisionTypeScreen({ da, go, setup = false, onSetupDone }) {
  const { settings, updateSettings } = da;
  const [chosen, setChosen] = useState(settings?.vision ?? null);
  useEffect(() => {
    if (settings && !chosen) setChosen(settings.vision);
  }, [settings]); // eslint-disable-line react-hooks/exhaustive-deps
  // The settings come from the server. During setup Continue never waits for them: when the
  // server can't be reached, the System check says so next, and this screen comes back next time.
  const save = async () => {
    if (chosen && settings) await updateSettings({ vision: chosen });
    if (setup) {
      if (settings) onSetupDone?.();
      go("check");
    } else go("settings");
  };
  const picked = VISION.filter((v) => chosen?.[v.key]);
  const waiting = ["idle", "connecting", "open"].includes(da.connection);
  return (
    <Page
      title={setup ? "Your vision" : "Vision type"}
      onBack={setup ? undefined : () => go("settings")}
      right={<Button label={setup ? "Continue" : "Save"} disabled={!setup && !settings} onPress={save} />}
    >
      <Note>Choose any that fit you. The warnings change to help.</Note>
      {!settings ? (
        <View style={st.offline}>
          <Note bad={!waiting}>
            {waiting
              ? `Connecting to ${da.client.baseUrl}…`
              : `Can't reach the server at ${da.client.baseUrl}. Is it running, and is this phone on the same Wi-Fi as the laptop?`}
          </Note>
          {setup ? <Button label="Change server" kind="outline" onPress={() => go("start")} /> : null}
        </View>
      ) : null}
      <View style={st.visionRow}>
        {VISION.map((v) => {
          const on = !!chosen?.[v.key];
          return (
            <Pressable
              key={v.key}
              onPress={() => setChosen({ ...(chosen ?? {}), [v.key]: !on })}
              style={[ui.card, st.visionCard, on && st.chosen]}
            >
              <Text style={ui.cardTitle}>
                {on ? "☑ " : "☐ "}
                {v.title}
              </Text>
              <Text style={ui.small}>{v.text}</Text>
            </Pressable>
          );
        })}
      </View>
      <Card title="What changes">
        {picked.length ? (
          picked
            .flatMap((v) => v.changes)
            .map((c, i) => (
              <Text key={i} style={st.change}>
                {"• "}
                {c}
              </Text>
            ))
        ) : (
          <Note>No vision type chosen: the app uses the normal settings.</Note>
        )}
      </Card>
    </Page>
  );
}

const ITEMS = [
  { key: "front", title: "Front camera" },
  { key: "back", title: "Rear camera" },
  { key: "left", title: "Left camera" },
  { key: "right", title: "Right camera" },
  { key: "server", title: "Server" },
  { key: "audio", title: "Audio" },
];
const STEP_MS = 350;

/** The six system check tiles (cameras, server, audio). */
function Tiles({ results, detail = {} }) {
  return (
    <View style={st.tiles}>
      {ITEMS.map((it) => {
        const r = results[it.key];
        return (
          <Tile
            key={it.key}
            title={it.title}
            text={detail[it.key]}
            ok={r === "ok" ? true : r === "missing" ? false : null}
          />
        );
      })}
    </View>
  );
}

/** Slide 14: checks the four cameras, the server and the speaker before driving. */
export function SystemCheckScreen({ da, go }) {
  const { client, cameras } = da;
  const [results, setResults] = useState({});
  const [done, setDone] = useState(false);
  const [power, setPower] = useState(null);
  const camerasRef = useRef(cameras);
  camerasRef.current = cameras;
  const goRef = useRef(go);
  goRef.current = go;

  useEffect(() => {
    let stop = false;
    (async () => {
      const wait = () => new Promise((r) => setTimeout(r, STEP_MS));
      await wait(); // phones that are reconnecting get a moment
      for (const it of ITEMS) {
        if (stop) return;
        setResults((r) => ({ ...r, [it.key]: "checking" }));
        await wait();
        let ok;
        if (it.key === "server")
          ok = await client
            .getHealth()
            .then((h) => {
              setPower(h.power ?? null);
              return h.detector === "ready";
            })
            .catch(() => false);
        else if (it.key === "audio")
          ok = true; // react-native-tts uses the phone's speech engine
        else ok = camerasRef.current[it.key] === "online";
        setResults((r) => ({ ...r, [it.key]: ok ? "ok" : "missing" }));
      }
      if (stop) return;
      setDone(true);
      const missing = missingCameras(camerasRef.current);
      if (missing.length) goRef.current("camera-missing", missing);
    })();
    return () => {
      stop = true;
    };
  }, [client]);

  const count = Object.values(results).filter((r) => r === "ok" || r === "missing").length;
  const allOk = done && ITEMS.every((it) => results[it.key] === "ok");
  const serverBad = results.server === "missing";
  return (
    <Page title="System check" onBack={() => go("start")}>
      <Note>Checking the four cameras, the server and the speaker.</Note>
      <View style={st.progress}>
        <View style={[st.progressFill, { width: `${(count / ITEMS.length) * 100}%` }]} />
      </View>
      <Text style={ui.small}>
        {done ? "Complete" : "Checking…"} {count} / {ITEMS.length}
      </Text>
      <Tiles results={results} />
      {allOk ? <Text style={st.ready}>{"✓"} All systems ready</Text> : null}
      {serverBad ? <Note bad>The server is not ready. Is it running on the laptop?</Note> : null}
      {powerWarning(power) ? <Note bad>{powerWarning(power)}</Note> : null}
      <Button
        label={serverBad ? "Try again" : "Continue"}
        disabled={!done}
        onPress={() => (serverBad ? go("check") : go("live"))}
      />
    </Page>
  );
}

/** Slide 15: a camera is missing. Said out loud too, with Try again. */
export function CameraNotFoundScreen({ da, go, missing }) {
  const { client, cameras, settings } = da;
  const [help, setHelp] = useState(false);
  const [power, setPower] = useState(null);
  const stillMissing = (missing ?? missingCameras(cameras)).filter((p) => cameras[p] !== "online");
  const title = missingText(stillMissing.length ? stillMissing : (missing ?? []));
  useEffect(() => {
    say(`${title}. Please check the connection, then try again.`, settings);
    client
      .getHealth()
      .then((h) => setPower(h.power ?? null))
      .catch(() => {});
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const results = {};
  const detail = {};
  for (const p of ["front", "back", "left", "right"]) {
    results[p] = cameras[p] === "online" ? "ok" : "missing";
    detail[p] = cameras[p] === "online" ? "Connected" : "Not found";
  }
  results.server = "ok";
  detail.server = power?.on_battery ? "Model loaded · on battery" : "Model loaded · Wi-Fi";
  results.audio = "ok";
  detail.audio = "Speaker ready";
  return (
    <Page title={stillMissing.length ? title : "All cameras found"}>
      <Note>
        {stillMissing.length ? "Please check the connection, then try again." : "You can continue now."}
      </Note>
      <Text style={ui.small}>{"🔊"} This message is also spoken</Text>
      {powerWarning(power) ? <Note bad>{powerWarning(power)}</Note> : null}
      {help ? (
        <Card>
          <Note>
            On each phone: same Wi-Fi as the laptop, open http://&lt;laptop-ip&gt;:8000/camera/live.html in
            the browser, choose the position and a video, press Play. Or choose videos for the cameras on{" "}
            {"<laptop>"}:8000/camera.
          </Note>
        </Card>
      ) : null}
      <Tiles results={results} detail={detail} />
      <View style={st.buttons}>
        <Button label="Try again" onPress={() => go("check")} style={ui.grow} />
        <Button label="Help" kind="outline" onPress={() => setHelp((h) => !h)} style={ui.grow} />
      </View>
      <Button label="Continue without it" kind="outline" onPress={() => go("live")} />
    </Page>
  );
}

const st = StyleSheet.create({
  start: {
    padding: 24,
    gap: 16,
    flexGrow: 1,
    justifyContent: "center",
    maxWidth: 640,
    width: "100%",
    alignSelf: "center",
  },
  startWide: {
    flexDirection: "row",
    alignItems: "center",
    maxWidth: 960,
    paddingVertical: 16,
    gap: 24,
  },
  half: { flex: 1 },
  brand: { color: C.text, fontSize: 34, fontWeight: "800" },
  brandWide: { fontSize: 30, marginBottom: 6 },
  lead: { color: C.muted, fontSize: 16 },
  offline: { gap: 8 },
  visionRow: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  visionCard: { flexGrow: 1, flexBasis: 200 },
  input: {
    color: C.text,
    borderColor: C.line,
    borderWidth: 1,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 18,
  },
  chosen: { borderColor: C.blue, borderWidth: 2 },
  change: { color: C.text, fontSize: 15 },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  progress: { height: 8, borderRadius: 4, backgroundColor: C.line, overflow: "hidden" },
  progressFill: { height: 8, backgroundColor: C.blue },
  ready: { color: C.ok, fontSize: 18, fontWeight: "700" },
  buttons: { flexDirection: "row", gap: 10 },
});
