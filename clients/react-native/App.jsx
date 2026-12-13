import AsyncStorage from "@react-native-async-storage/async-storage";
import { Component, useCallback, useEffect, useState } from "react";
import { BackHandler, StatusBar, StyleSheet, Text, View } from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { LiveView } from "./src/components/LiveView";
import { IncidentsScreen, PlaybackScreen } from "./src/screens/IncidentScreens";
import { AlertsScreen, SettingsScreen, StatusScreen } from "./src/screens/SettingsScreens";
import {
  CameraNotFoundScreen,
  StartScreen,
  SystemCheckScreen,
  VisionTypeScreen,
} from "./src/screens/SetupScreens";
import { AdvancedScreen, LaneSetupScreen } from "./src/screens/TuningScreens";
import { C } from "./src/theme";
import { useDrivingAssistant } from "./src/useDrivingAssistant";

const SERVER_KEY = "da.server";
const SETUP_DONE_KEY = "da.setupDone";

/** Where Android's back button goes from each screen. */
export const BACK = {
  settings: "live",
  alerts: "settings",
  vision: "settings",
  status: "settings",
  lane: "settings",
  advanced: "settings",
  incidents: "settings",
  playback: "incidents",
  check: "start",
  "camera-missing": "check",
};

/**
 * App map (slide 4), the same as the React app:
 *   Start -> Vision type (first time only) -> System check -> Camera not found? -> Live view
 *   Live view -> tap -> Windscreen mirror | Settings
 *   Settings -> Detection & alerts | Vision type | System status | Lane setup | Advanced | Saved incidents
 */
export default function App() {
  const [stored, setStored] = useState(null); // { server, setupDone } once read from storage
  const [server, setServer] = useState(null);
  useEffect(() => {
    Promise.all([AsyncStorage.getItem(SERVER_KEY), AsyncStorage.getItem(SETUP_DONE_KEY)])
      .then(([s, d]) => setStored({ server: s ?? "", setupDone: d === "1" }))
      .catch(() => setStored({ server: "", setupDone: false }));
  }, []);
  return (
    <SafeAreaProvider>
      <StatusBar hidden />
      <SafeAreaView style={st.root} edges={["left", "right"]}>
        {!stored ? (
          <View style={st.root}>
            <Text style={st.loading}>Driving Assistant</Text>
          </View>
        ) : !server ? (
          <StartScreen
            initialServer={stored.server}
            onStart={(s) => {
              AsyncStorage.setItem(SERVER_KEY, s).catch(() => {});
              setStored({ ...stored, server: s });
              setServer(s);
            }}
          />
        ) : (
          <ErrorBoundary onReset={() => setServer(null)}>
            <Connected
              server={server}
              setupDone={stored.setupDone}
              onSetupDone={() => {
                AsyncStorage.setItem(SETUP_DONE_KEY, "1").catch(() => {});
                setStored({ ...stored, setupDone: true });
              }}
              onDisconnect={() => setServer(null)}
            />
          </ErrorBoundary>
        )}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

/** A screen that throws shows the error and a way back, instead of closing the app. */
export class ErrorBoundary extends Component {
  state = { error: null };
  static getDerivedStateFromError(error) {
    return { error };
  }
  /** Show the crash screen instead of a blank app. */
  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    return (
      <View style={st.crash}>
        <Text style={st.crashTitle}>Something went wrong</Text>
        <Text style={st.crashText}>{String(error?.message ?? error)}</Text>
        <Text
          style={st.crashButton}
          onPress={() => {
            this.setState({ error: null });
            this.props.onReset?.();
          }}
        >
          Back to start
        </Text>
      </View>
    );
  }
}

/** The app once connected to a server: live view, settings and setup screens. */
function Connected({ server, setupDone, onSetupDone, onDisconnect }) {
  const da = useDrivingAssistant(server);
  // nav.n changes on every go(), so going to the same screen again (Try again) restarts it.
  const [nav, setNav] = useState({ page: setupDone ? "check" : "setup-vision", param: null, n: 0 });
  const go = useCallback(
    (page, param = null) => {
      if (page === "start") return onDisconnect();
      setNav((cur) => ({ page, param, n: cur.n + 1 }));
    },
    [onDisconnect],
  );
  const { page, param, n } = nav;

  useEffect(() => {
    const sub = BackHandler.addEventListener("hardwareBackPress", () => {
      const to = BACK[page];
      if (!to) return false; // live view / first setup: let Android close the app
      go(to);
      return true;
    });
    return () => sub.remove();
  }, [page, go]);

  return (
    <View style={st.root}>
      {/* The live view stays mounted under the other screens so its slots keep their pictures. */}
      <View style={[st.root, page !== "live" && st.hidden]}>
        <LiveView da={da} onSettings={() => go("settings")} onOpenIncident={(id) => go("playback", id)} />
      </View>
      {page !== "live" ? (
        <View style={StyleSheet.absoluteFill}>
          {page === "setup-vision" && <VisionTypeScreen da={da} go={go} setup onSetupDone={onSetupDone} />}
          {page === "check" && <SystemCheckScreen key={n} da={da} go={go} />}
          {page === "camera-missing" && <CameraNotFoundScreen key={n} da={da} go={go} missing={param} />}
          {page === "settings" && <SettingsScreen da={da} go={go} onDisconnect={onDisconnect} />}
          {page === "alerts" && <AlertsScreen da={da} go={go} />}
          {page === "vision" && <VisionTypeScreen da={da} go={go} />}
          {page === "status" && <StatusScreen da={da} go={go} />}
          {page === "lane" && <LaneSetupScreen da={da} go={go} />}
          {page === "advanced" && <AdvancedScreen da={da} go={go} />}
          {page === "incidents" && <IncidentsScreen da={da} go={go} />}
          {page === "playback" && <PlaybackScreen da={da} go={go} id={param} />}
          {da.error ? (
            <Text style={st.toast} onPress={da.clearError}>
              Not saved: {da.error}
            </Text>
          ) : null}
        </View>
      ) : null}
    </View>
  );
}

const st = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.bg },
  hidden: { display: "none" },
  crash: { flex: 1, backgroundColor: C.bg, padding: 24, gap: 12, justifyContent: "center" },
  crashTitle: { color: C.text, fontSize: 24, fontWeight: "800" },
  crashText: { color: "#fca5a5", fontSize: 14 },
  crashButton: {
    color: "#fff",
    backgroundColor: C.blue,
    alignSelf: "flex-start",
    paddingVertical: 12,
    paddingHorizontal: 20,
    borderRadius: 12,
    overflow: "hidden",
    fontWeight: "700",
  },
  loading: { color: C.text, fontSize: 28, fontWeight: "800", margin: 32 },
  toast: {
    position: "absolute",
    bottom: 16,
    alignSelf: "center",
    color: "#fca5a5",
    backgroundColor: "#2a1214",
    padding: 12,
    borderRadius: 10,
    overflow: "hidden",
  },
});
