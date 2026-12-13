import { processingPageUrl } from "@da/client";
import { useCallback, useState } from "react";
import { LiveView } from "./components/LiveView";
import { StartScreen } from "./components/StartScreen";
import { DEMOS } from "./demo";
import { useDrivingAssistant } from "./hooks/useDrivingAssistant";
import { AdvancedPage } from "./pages/AdvancedPage";
import { DemoPage } from "./pages/DemoPage";
import { DetectionAlertsPage } from "./pages/DetectionAlertsPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { LaneSetupPage } from "./pages/LaneSetupPage";
import { NotWhileDriving, PlaybackPage } from "./pages/PlaybackPage";
import { SettingsPage } from "./pages/SettingsPage";
import { CameraNotFoundPage, SystemCheckPage } from "./pages/SetupPages";
import { SystemStatusPage } from "./pages/SystemStatusPage";
import { SETUP_DONE_KEY, VisionTypePage } from "./pages/VisionTypePage";

const STORAGE_KEY = "da.server";

/** The server address to start with: the last one used, else this page's own server. */
function defaultServer() {
  const fromUrl = new URLSearchParams(location.search).get("server");
  if (fromUrl) return fromUrl;
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) return saved;
  } catch {
    /* storage blocked */
  }
  return `${location.hostname || "localhost"}:8000`;
}

/** Was the first-start setup (vision type, system check) done on this browser? */
function setupDone() {
  try {
    return localStorage.getItem(SETUP_DONE_KEY) === "1";
  } catch {
    return false;
  }
}

/**
 * App map (slide 4):
 *   Start -> Vision type (first time only) -> System check -> Camera not found? -> Live view
 *   Live view -> tap -> Windscreen mirror | Settings
 *   Settings -> Detection & alerts | Vision type | System status | Lane setup | Advanced | Demo screens
 *            -> Saved incidents -> Watch an incident (or "Park to watch videos" while driving)
 */
export default function App() {
  const [server, setServer] = useState(null);
  if (!server) {
    return (
      <StartScreen
        initialServer={defaultServer()}
        onStart={(s) => {
          const page = processingPageUrl(s); // "<laptop>:8000/camera": process whole videos instead
          if (page) return void (window.location.href = page);
          try {
            localStorage.setItem(STORAGE_KEY, s);
          } catch {
            /* ignore */
          }
          setServer(s);
        }}
      />
    );
  }
  return <Connected server={server} onDisconnect={() => setServer(null)} />;
}

/** The app once connected to a server: live view, settings and setup pages. */
function Connected({ server, onDisconnect }) {
  const da = useDrivingAssistant(server);
  // nav.n changes on every go(), so going to the same page again (e.g. Try again) restarts it.
  const [nav, setNav] = useState({ page: setupDone() ? "check" : "setup-vision", param: null, n: 0 });
  const [demo, setDemo] = useState(null);

  const go = useCallback(
    (page, param = null) => {
      if (page === "start") return onDisconnect();
      setNav((cur) => ({ page, param, n: cur.n + 1 }));
    },
    [onDisconnect],
  );
  const { page, param, n } = nav;

  return (
    <>
      {/* LiveView stays mounted under the other pages so the connection and canvases keep running. */}
      <div style={{ display: page === "live" ? "contents" : "none" }}>
        <LiveView
          da={da}
          onSettings={() => go("settings")}
          demo={demo}
          onDemoEnd={() => setDemo(null)}
          onOpenIncident={(id) => go("playback", id)}
        />
      </div>
      {page === "setup-vision" && <VisionTypePage da={da} go={go} setup />}
      {page === "check" && <SystemCheckPage key={n} da={da} go={go} />}
      {page === "camera-missing" && <CameraNotFoundPage key={n} da={da} go={go} missing={param} />}
      {page === "settings" && <SettingsPage da={da} go={go} onDisconnect={onDisconnect} />}
      {page === "alerts" && <DetectionAlertsPage da={da} go={go} />}
      {page === "vision" && <VisionTypePage da={da} go={go} />}
      {page === "status" && <SystemStatusPage da={da} go={go} />}
      {page === "lane" && <LaneSetupPage da={da} go={go} />}
      {page === "advanced" && <AdvancedPage da={da} go={go} />}
      {page === "incidents" && <IncidentsPage da={da} go={go} />}
      {page === "playback" && <PlaybackPage da={da} go={go} id={param} />}
      {page === "not-driving" && <NotWhileDriving go={go} />}
      {page === "demo" && (
        <DemoPage
          da={da}
          go={go}
          onDemo={(key) => {
            setDemo(DEMOS[key]);
            go("live");
          }}
        />
      )}
      {page !== "live" && da.error && (
        <div className="lp-toast" role="alert" onClick={da.clearError}>
          Not saved: {da.error}
        </div>
      )}
    </>
  );
}
