import { describe, expect, it } from "vitest";
import { DrivingAssistantClient, labelFor } from "../src/index.js";

describe("sign boards", () => {
  it("passes a board message on as a 'board' event", () => {
    const c = new DrivingAssistantClient({ baseUrl: "localhost:8000" });
    const got = [];
    c.on("board", (m) => got.push(m));
    c.handle(
      JSON.stringify({ type: "board", camera: "front", text: "Model Town", lang: "en", box: [0, 0, 1, 1] }),
    );
    expect(got.map((m) => m.text)).toEqual(["Model Town"]);
  });

  it("labels a sign board box with the words read", () => {
    expect(labelFor({ cls: "sign board", text: "Model Town · Lahore 12 km" })).toBe(
      "Model Town · Lahore 12 km",
    );
  });
});
