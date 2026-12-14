import { peakText } from "@da/client";
import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, Vibration, View } from "react-native";
import { roadInfoBanner } from "../logic";
import { C } from "../theme";
import { say, useVoice } from "../voice";
import { CameraSlot } from "./CameraSlot";
import { Banner, IncidentNotice } from "./WarningPill";

const MENU_HIDE_MS = 3000;
const NOTICE_MS = 6000;
const LONG_PRESS_MS = 1000; // hold the screen this long = save an incident ("Saved by driver")
const CAUSE_TEXT = { sudden_brake: "Sudden brake", hard_jolt: "Hard jolt", saved_by_driver: "Incident" };

/**
 * Constant layout (DESIGN.md 4.1): left strip | front (top) + back (bottom) | right strip.
 * Slots never move or resize; only their content switches between black and video.
 * Tap: only two buttons, Windscreen (AR mirror) and Settings. Hold 1 s: save an incident.
 */
export function LiveView({ da, onSettings, onOpenIncident }) {
  const { client, cameras, warnings, settings, connection, playlist } = da;
  const [menu, setMenu] = useState(false);
  const [mirrored, setMirrored] = useState(false);
  const [board, setBoard] = useState(null);
  const [notice, setNotice] = useState(null);
  const [toast, setToast] = useState(null);
  const menuTimer = useRef(null);
  const toastTimer = useRef(null);
  useVoice(warnings, settings);

  useEffect(() => {
    if (settings) setMirrored(!!settings.ar_mirror);
  }, [settings?.ar_mirror]); // eslint-disable-line react-hooks/exhaustive-deps

  const showToast = (text) => {
    setToast(text);
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 2500);
  };

  const saveIncident = async () => {
    Vibration.vibrate(60);
    showToast("Saving the last 90 seconds…");
    try {
      await client.saveIncident("saved_by_driver");
    } catch (e) {
      showToast(
        e.message.includes("moment ago")
          ? "Already saved a moment ago"
          : e.message.includes("in progress")
            ? "Not saved: another save is still running"
            : `Not saved: ${e.message}`,
      );
    }
  };

  // Sign boards (slide 27), "Incident saved" (slide 45) and "detected, saving..." messages.
  useEffect(() => {
    let hideBoard;
    let hideNotice;
    const offs = [
      client.on("board", (m) => {
        setBoard(m);
        const s = client.settings;
        if (s?.alerts?.sign_boards?.announce) say(m.say || m.text.replaceAll(" · ", ", "), s);
        clearTimeout(hideBoard);
        hideBoard = setTimeout(() => setBoard(null), (s?.board_show_s ?? 5) * 1000);
      }),
      client.on("incident", (m) => {
        setNotice(m);
        say("Incident saved", client.settings);
        clearTimeout(hideNotice);
        hideNotice = setTimeout(() => setNotice(null), NOTICE_MS);
      }),
      client.on("incident_detected", (m) => {
        const what = CAUSE_TEXT[m.cause] ?? "Incident";
        showToast(
          m.status === "dropped"
            ? `${what} not saved: another save is still running`
            : m.status === "queued"
              ? `${what} detected, will be saved after the current one`
              : `${what} detected, saving…`,
        );
      }),
    ];
    return () => {
      offs.forEach((off) => off());
      clearTimeout(hideBoard);
      clearTimeout(hideNotice);
    };
  }, [client]);

  useEffect(
    () => () => {
      clearTimeout(menuTimer.current);
      clearTimeout(toastTimer.current);
    },
    [],
  );
  const tap = () => {
    setMenu(true);
    clearTimeout(menuTimer.current);
    menuTimer.current = setTimeout(() => setMenu(false), MENU_HIDE_MS);
  };

  // Vision type (slides 36-43): night vision = thick labelled boxes (always, or with night blindness).
  const night = !!(settings?.vision?.night_vision || settings?.vision?.night_blindness);
  const banner =
    roadInfoBanner(warnings.front) ??
    (board
      ? { kind: "blue", title: board.text, text: board.lang === "ur" ? "Sign board · Urdu" : "Sign board" }
      : null);
  const slot = (p, style) => (
    <CameraSlot
      key={p}
      client={client}
      position={p}
      status={cameras[p]}
      warning={warnings[p]}
      settings={settings}
      video={playlist?.[p] ? { ...playlist[p], url: client.videoUrl(playlist[p].video_url) } : null}
      night={night}
      style={style}
    >
      {p === "front" && banner ? <Banner {...banner} /> : null}
    </CameraSlot>
  );

  return (
    <Pressable style={st.root} onPress={tap} onLongPress={saveIncident} delayLongPress={LONG_PRESS_MS}>
      <View style={[st.grid, mirrored && st.mirrored]}>
        {slot("left", st.side)}
        <View style={st.middle}>
          {slot("front", st.front)}
          {slot("back", st.back)}
        </View>
        {slot("right", st.side)}
      </View>
      {menu ? (
        <View style={st.menu}>
          <Pressable
            style={st.menuBtn}
            onPress={() => {
              setMirrored((m) => !m);
              tap();
            }}
          >
            <Text style={st.menuText}>{mirrored ? "Normal view" : "Windscreen"}</Text>
          </Pressable>
          <Pressable style={st.menuBtn} onPress={onSettings}>
            <Text style={st.menuText}>Settings</Text>
          </Pressable>
        </View>
      ) : null}
      {notice ? (
        <IncidentNotice
          title="Incident saved"
          text={`${
            peakText(notice.cause, notice.peak) ? peakText(notice.cause, notice.peak) + " · " : ""
          }Last 90 s from all 4 cameras · tap to open`}
          onOpen={onOpenIncident ? () => onOpenIncident(notice.id) : undefined}
        />
      ) : null}
      {toast ? <Text style={st.toast}>{toast}</Text> : null}
      {connection !== "open" ? (
        <Text style={st.conn}>
          {connection === "connecting" ? "Connecting to server…" : "Server connection lost, reconnecting…"}
        </Text>
      ) : null}
    </Pressable>
  );
}

const GAP = 6;
const st = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.bg, padding: GAP },
  grid: { flex: 1, flexDirection: "row", gap: GAP },
  mirrored: { transform: [{ scaleX: -1 }] },
  side: { flex: 18 },
  middle: { flex: 64, gap: GAP },
  front: { flex: 66 },
  back: { flex: 34 },
  menu: { position: "absolute", right: 24, bottom: 24, flexDirection: "row", gap: 12 },
  menuBtn: {
    backgroundColor: "rgba(23,26,31,0.92)",
    borderColor: C.line,
    borderWidth: 1,
    borderRadius: 14,
    paddingHorizontal: 22,
    paddingVertical: 16,
  },
  menuText: { color: C.text, fontSize: 18, fontWeight: "700" },
  toast: {
    position: "absolute",
    top: 16,
    alignSelf: "center",
    color: C.text,
    backgroundColor: "rgba(23,26,31,0.95)",
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 12,
    overflow: "hidden",
  },
  conn: {
    position: "absolute",
    bottom: 12,
    alignSelf: "center",
    color: "#fca5a5",
    backgroundColor: "#2a1214",
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 10,
    overflow: "hidden",
    fontWeight: "600",
  },
});
