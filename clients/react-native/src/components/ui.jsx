// Small building blocks shared by the settings screens (the React app's lp-* classes).
import { Pressable, ScrollView, StyleSheet, Switch, Text, View } from "react-native";
import { C } from "../theme";

/** A full screen with a header (back button, title, optional right part) and scrolling content. */
export function Page({ title, onBack, right, children, scroll = true }) {
  const Body = scroll ? ScrollView : View;
  return (
    <View style={s.page}>
      <View style={s.header}>
        {onBack ? (
          <Pressable onPress={onBack} style={s.iconBtn} accessibilityLabel="Back">
            <Text style={s.iconText}>{"←"}</Text>
          </Pressable>
        ) : null}
        <Text style={s.title}>{title}</Text>
        <View style={s.spacer} />
        {right}
      </View>
      <Body style={s.body} contentContainerStyle={scroll ? s.bodyContent : undefined}>
        {children}
      </Body>
    </View>
  );
}

/** A white card with an optional title (settings screens). */
export function Card({ title, children, style }) {
  return (
    <View style={[s.card, style]}>
      {title ? <Text style={s.cardTitle}>{title}</Text> : null}
      {children}
    </View>
  );
}

/** A row that opens another screen. */
export function LinkRow({ label, hint, onPress }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [s.row, pressed && s.pressed]}>
      <View style={s.grow}>
        <Text style={s.rowLabel}>{label}</Text>
        {hint ? <Text style={s.small}>{hint}</Text> : null}
      </View>
      <Text style={s.chev}>{"›"}</Text>
    </Pressable>
  );
}

/** A label with an on/off switch. */
export function SwitchRow({ label, hint, value, onChange }) {
  return (
    <View style={s.row}>
      <View style={s.grow}>
        <Text style={s.rowLabel}>{label}</Text>
        {hint ? <Text style={s.small}>{hint}</Text> : null}
      </View>
      <Switch value={!!value} onValueChange={onChange} trackColor={{ true: C.blue, false: C.line }} />
    </View>
  );
}

/** - value + buttons. format(value) gives the text in the middle. */
export function Stepper({ label, hint, value, onChange, step = 1, min = -Infinity, max = Infinity, format }) {
  const round = (v) => Math.round(v * 1000) / 1000;
  const set = (v) => onChange(round(Math.min(max, Math.max(min, v))));
  return (
    <View style={s.row}>
      <View style={s.grow}>
        <Text style={s.rowLabel}>{label}</Text>
        {hint ? <Text style={s.small}>{hint}</Text> : null}
      </View>
      <Pressable style={s.round} disabled={value <= min} onPress={() => set(value - step)}>
        <Text style={[s.roundText, value <= min && s.disabled]}>{"−"}</Text>
      </Pressable>
      <Text style={s.value}>{format ? format(value) : String(value)}</Text>
      <Pressable style={s.round} disabled={value >= max} onPress={() => set(value + step)}>
        <Text style={[s.roundText, value >= max && s.disabled]}>+</Text>
      </Pressable>
    </View>
  );
}

/** A big button (primary or outline). */
export function Button({ label, onPress, kind = "primary", disabled, style }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }) => [
        s.btn,
        kind === "outline" && s.btnOutline,
        kind === "danger" && s.btnDanger,
        (pressed || disabled) && s.pressed,
        style,
      ]}
    >
      <Text style={[s.btnText, kind === "outline" && s.btnOutlineText]}>{label}</Text>
    </Pressable>
  );
}

/** A short note, red when something is wrong. */
export function Note({ children, bad }) {
  return <Text style={[s.note, bad && s.badText]}>{children}</Text>;
}

/** A status tile: title, small text and a dot (ok = true / false / null = waiting). */
export function Tile({ title, text, ok }) {
  return (
    <View style={[s.tile, ok === false && s.tileBad]}>
      <View style={s.grow}>
        <Text style={s.rowLabel}>{title}</Text>
        {text ? <Text style={[s.small, ok === false && s.badText]}>{text}</Text> : null}
      </View>
      <View style={[s.dot, ok === true ? s.dotOk : ok === false ? s.dotBad : s.dotWait]}>
        <Text style={s.dotText}>{ok === true ? "✓" : ok === false ? "!" : "…"}</Text>
      </View>
    </View>
  );
}

export const s = StyleSheet.create({
  page: { flex: 1, backgroundColor: C.bg },
  header: { flexDirection: "row", alignItems: "center", paddingHorizontal: 16, paddingVertical: 10, gap: 12 },
  title: { color: C.text, fontSize: 24, fontWeight: "700" },
  spacer: { flex: 1 },
  grow: { flex: 1 },
  iconBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: C.panel,
    alignItems: "center",
    justifyContent: "center",
  },
  iconText: { color: C.text, fontSize: 22 },
  body: { flex: 1 },
  bodyContent: { padding: 16, gap: 14 },
  card: {
    backgroundColor: C.panel,
    borderRadius: 14,
    padding: 16,
    gap: 10,
    borderWidth: 1,
    borderColor: C.line,
  },
  cardTitle: { color: C.text, fontSize: 18, fontWeight: "700" },
  row: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingVertical: 8,
    borderBottomWidth: 1,
    borderBottomColor: C.line,
  },
  pressed: { opacity: 0.6 },
  rowLabel: { color: C.text, fontSize: 16, fontWeight: "600" },
  small: { color: C.muted, fontSize: 13 },
  chev: { color: C.muted, fontSize: 26 },
  round: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: C.line,
    alignItems: "center",
    justifyContent: "center",
  },
  roundText: { color: C.text, fontSize: 22, fontWeight: "700" },
  disabled: { opacity: 0.3 },
  value: { color: C.text, fontSize: 16, minWidth: 70, textAlign: "center", fontVariant: ["tabular-nums"] },
  btn: {
    backgroundColor: C.blue,
    borderRadius: 12,
    paddingVertical: 14,
    paddingHorizontal: 20,
    alignItems: "center",
  },
  btnOutline: { backgroundColor: "transparent", borderWidth: 2, borderColor: C.blue },
  btnDanger: { backgroundColor: C.bad },
  btnText: { color: "#fff", fontSize: 16, fontWeight: "700" },
  btnOutlineText: { color: C.blue },
  note: { color: C.muted, fontSize: 13 },
  badText: { color: "#fca5a5" },
  tile: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: C.panel,
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: C.line,
    minWidth: 220,
    flexGrow: 1,
    flexBasis: "45%",
  },
  tileBad: { borderColor: C.orange, backgroundColor: "#2a1a10" },
  dot: { width: 30, height: 30, borderRadius: 15, alignItems: "center", justifyContent: "center" },
  dotOk: { backgroundColor: C.blue },
  dotBad: { backgroundColor: C.orange },
  dotWait: { backgroundColor: C.line },
  dotText: { color: "#fff", fontWeight: "700" },
});
