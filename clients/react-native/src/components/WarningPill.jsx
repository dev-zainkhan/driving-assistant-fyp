import { Pressable, StyleSheet, Text, View } from "react-native";
import { C } from "../theme";

/** Orange (danger) or yellow (caution) pill with the warning text, e.g. "Car ahead, 7 m". */
export function WarningPill({ level, text, compact }) {
  return (
    <View style={[st.pill, level === "caution" && st.caution, compact && st.compact]}>
      <Text style={[st.text, compact && st.compactText]} numberOfLines={2}>
        {text}
      </Text>
    </View>
  );
}

/** Red or blue banner under the pill (red light, stop sign, road sign, lane change, sign board). */
export function Banner({ kind, title, text }) {
  return (
    <View style={[st.banner, kind === "red" ? st.red : st.blue]}>
      <Text style={st.bannerTitle} numberOfLines={2}>
        {title}
      </Text>
      {text ? <Text style={st.bannerText}>{text}</Text> : null}
    </View>
  );
}

/** "Incident saved" notice (slide 45). */
export function IncidentNotice({ title, text, onOpen }) {
  return (
    <Pressable style={st.notice} onPress={onOpen}>
      <Text style={st.bannerTitle}>{title}</Text>
      <Text style={st.bannerText}>{text}</Text>
    </Pressable>
  );
}

const st = StyleSheet.create({
  pill: {
    backgroundColor: C.orange,
    borderRadius: 999,
    paddingHorizontal: 16,
    paddingVertical: 8,
    maxWidth: "100%",
  },
  caution: { backgroundColor: C.yellow },
  compact: { paddingHorizontal: 10, paddingVertical: 6 },
  text: { color: "#1a1206", fontWeight: "800", fontSize: 20 },
  compactText: { fontSize: 14 },
  banner: { borderRadius: 12, paddingHorizontal: 14, paddingVertical: 10, maxWidth: 420 },
  red: { backgroundColor: "#b91c1c" },
  blue: { backgroundColor: C.blue },
  bannerTitle: { color: "#fff", fontWeight: "800", fontSize: 18 },
  bannerText: { color: "#e5ecff", fontSize: 14 },
  notice: {
    position: "absolute",
    bottom: 16,
    alignSelf: "center",
    backgroundColor: "rgba(23,26,31,0.95)",
    borderColor: C.blue,
    borderWidth: 2,
    borderRadius: 14,
    padding: 14,
  },
});
