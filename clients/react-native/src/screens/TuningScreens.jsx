import { useCallback, useEffect, useState } from "react";
import { Button, Card, Note, Page, Stepper, SwitchRow } from "../components/ui";

/** Group the rows from GET /api/settings/advanced, keeping the server's order (as the React app). */
export function groupRows(rows) {
  const groups = [];
  for (const r of rows) {
    let g = groups.find((x) => x.name === r.group);
    if (!g) groups.push((g = { name: r.group, rows: [] }));
    g.rows.push(r);
  }
  return groups;
}

/** Advanced settings: a few plain options (cameras on/off and the simple list from GET
 * /api/settings/advanced), kept simple for drivers who are not technical. */
export function AdvancedScreen({ da, go }) {
  const { client, settings, updateSettings } = da;
  const [rows, setRows] = useState(null);
  const [msg, setMsg] = useState(null);
  const load = useCallback(() => {
    client
      .getAdvancedSettings()
      .then(setRows)
      .catch((e) => setMsg(e.message));
  }, [client]);
  useEffect(load, [load, settings]);
  const save = async (name, value) => {
    setRows((cur) => cur?.map((r) => (r.name === name ? { ...r, value } : r)));
    await updateSettings({ [name]: value });
  };
  const reset = async () => {
    try {
      await client.resetAdvanced();
      load();
    } catch (e) {
      setMsg(e.message);
    }
  };
  return (
    <Page
      title="Advanced"
      onBack={() => go("settings")}
      right={<Button label="Reset all" kind="outline" onPress={reset} />}
    >
      <Note>A few more choices. Changes are used at once.</Note>
      {msg ? <Note bad>{msg}</Note> : null}
      {settings ? (
        <Card title="Cameras">
          {["front", "left", "right", "back"].map((p) => (
            <SwitchRow
              key={p}
              label={`Use the ${p} camera`}
              hint="Off: this camera is not checked and gives no warnings"
              value={settings.camera_on?.[p]}
              onChange={(v) => updateSettings({ camera_on: { [p]: v } })}
            />
          ))}
        </Card>
      ) : null}
      {(rows ? groupRows(rows) : []).map((g) => (
        <Card key={g.name} title={g.name}>
          {g.rows.map((r) =>
            r.unit === "yes/no" ? (
              <SwitchRow
                key={r.name}
                label={r.title}
                hint={r.description}
                value={!!r.value}
                onChange={(v) => save(r.name, v)}
              />
            ) : (
              <Stepper
                key={r.name}
                label={`${r.title}${r.value !== r.default ? "  · changed" : ""}`}
                hint={r.description}
                value={r.value}
                step={r.step}
                min={r.min}
                max={r.max}
                format={(v) => `${v}${r.unit ? ` ${r.unit}` : ""}`}
                onChange={(v) => save(r.name, v)}
              />
            ),
          )}
        </Card>
      ))}
    </Page>
  );
}
