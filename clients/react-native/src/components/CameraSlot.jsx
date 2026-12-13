import { labelFor } from "@da/client";
import { useEffect, useRef, useState } from "react";
import { Image, StyleSheet, Text, View } from "react-native";
import Svg, { Polygon, Rect, Text as SvgText } from "react-native-svg";
import { FRAME_MS, jpegDataUri, slotBoxes, slotRoad } from "../frames";
import { BADGE, slotShowsVideo } from "../logic";
import { C, levelColor } from "../theme";
import { WarningPill } from "./WarningPill";

/**
 * One fixed slot (DESIGN.md 4.1). The front always shows video; left, right and back stay fully
 * black unless their camera warns. The server sends the phone's JPEG (shown as an <Image>) and the
 * boxes as JSON (drawn here with react-native-svg).
 *
 * night: thick boxes with labels (slide 30). React Native has no picture filter, so the picture
 * itself is not brightened here; the server's night vision still helps detection.
 */
export function CameraSlot({ client, position, status, warning, settings, night, children, style }) {
  const showVideo =
    status === "online" && slotShowsVideo(position, warning, settings?.show_all_cameras === true);
  const [uri, setUri] = useState(null);
  const [overlay, setOverlay] = useState(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const showRef = useRef(showVideo);
  showRef.current = showVideo;

  useEffect(() => {
    let last = 0;
    let pending = null;
    let timer = null;
    const offFrame = client.on("frame", (f) => {
      if (f.camera !== position || !showRef.current) return;
      pending = f; // newest wins
      if (timer) return;
      timer = setTimeout(
        () => {
          timer = null;
          last = Date.now();
          const p = pending;
          pending = null;
          if (p) setUri(jpegDataUri(p.jpeg));
        },
        Math.max(0, FRAME_MS - (Date.now() - last)),
      );
    });
    const offOverlay = client.on("overlay", (o) => {
      if (o.camera === position) setOverlay(o);
    });
    const offStatus = client.on("camera_status", (m) => {
      if (m.position === position && m.status === "offline") {
        setUri(null);
        setOverlay(null);
      }
    });
    return () => {
      offFrame();
      offOverlay();
      offStatus();
      clearTimeout(timer);
    };
  }, [client, position]);

  const live = status === "online";
  const srcW = settings?.stream_width ?? 640;
  const srcH = settings?.stream_height ?? 360;
  const visible = showVideo && uri;
  const boxes = visible ? slotBoxes(overlay?.objects, srcW, srcH, size.w, size.h, night) : [];
  const road =
    visible && settings?.show_road !== false ? slotRoad(overlay?.road, srcW, srcH, size.w, size.h) : [];
  const pill =
    live && showVideo && (warning.level === "danger" || warning.level === "caution") ? warning : null;
  const side = position === "left" || position === "right";
  const outline =
    showVideo && position !== "front" && pill
      ? { borderColor: levelColor(warning.level), borderWidth: 4 }
      : null;

  return (
    <View
      style={[st.slot, outline, style]}
      onLayout={(e) => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}
    >
      {visible ? (
        <Image source={{ uri }} style={StyleSheet.absoluteFill} resizeMode="cover" fadeDuration={0} />
      ) : null}
      {visible ? (
        <Svg style={StyleSheet.absoluteFill} width={size.w} height={size.h}>
          {road.map((pts, i) => (
            <Polygon
              key={`r${i}`}
              points={pts}
              fill="rgba(34,197,94,0.22)"
              stroke="rgba(34,197,94,0.85)"
              strokeWidth={2}
            />
          ))}
          {boxes.map((b) => (
            <Rect
              key={b.key}
              x={b.x}
              y={b.y}
              width={b.w}
              height={b.h}
              rx={6}
              stroke={b.color}
              strokeWidth={b.width}
              fill="none"
            />
          ))}
          {night || boxes.some((b) => b.o.cls === "sign board")
            ? boxes
                .filter((b) => night || b.o.cls === "sign board")
                .map((b) => (
                  <SvgText
                    key={`t${b.key}`}
                    x={b.x + 4}
                    y={Math.max(14, b.y - 4)}
                    fill={b.color}
                    fontSize={14}
                    fontWeight="bold"
                  >
                    {labelFor(b.o)}
                  </SvgText>
                ))
            : null}
        </Svg>
      ) : null}
      <View style={st.badge}>
        <Text style={st.badgeText}>{BADGE[position]}</Text>
        {position === "front" && live ? <View style={st.badgeDot} /> : null}
      </View>
      {!live ? <Text style={st.offline}>offline</Text> : null}
      {night && visible ? <Text style={st.night}>Night vision</Text> : null}
      <View style={[st.top, side && st.topSide]}>
        {pill ? <WarningPill level={pill.level} text={pill.text} compact={side} /> : null}
        {children}
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  slot: {
    backgroundColor: "#000",
    borderRadius: 12,
    overflow: "hidden",
    borderColor: "transparent",
    borderWidth: 0,
  },
  badge: {
    position: "absolute",
    left: 8,
    bottom: 8,
    minWidth: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: "rgba(23,26,31,0.85)",
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    paddingHorizontal: 6,
    gap: 4,
  },
  badgeText: { color: "#cfd5de", fontWeight: "700" },
  badgeDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: C.ok },
  offline: {
    position: "absolute",
    right: 8,
    bottom: 8,
    color: "#9aa3b1",
    backgroundColor: "rgba(60,64,72,0.7)",
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 8,
    fontSize: 12,
  },
  night: {
    position: "absolute",
    right: 8,
    top: 8,
    color: "#fff",
    backgroundColor: C.blue,
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 8,
    fontSize: 12,
  },
  top: { position: "absolute", top: 8, left: 8, right: 8, gap: 6, alignItems: "flex-start" },
  topSide: { alignItems: "center" },
});
