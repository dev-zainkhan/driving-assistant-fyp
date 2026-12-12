// Colours of the React app (react-web/src/styles.css), so all apps look the same.
export const C = {
  bg: "#0d0f12",
  panel: "#171a1f",
  line: "#2a2f37",
  text: "#eef1f5",
  muted: "#8b94a3",
  orange: "#fb923c",
  yellow: "#facc15",
  blue: "#3b82f6",
  ok: "#22c55e",
  bad: "#ef4444",
};

/** Pill / outline colour of a warning level. */
export function levelColor(level) {
  if (level === "danger") return C.orange;
  if (level === "caution") return C.yellow;
  if (level === "info") return C.blue;
  return C.muted;
}
