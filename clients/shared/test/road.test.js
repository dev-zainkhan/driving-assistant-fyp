import { describe, expect, it } from "vitest";
import { LEVEL_COLORS, LIGHT_COLORS, boxColor, NEAR_COLOR, groupOf, labelFor } from "../src/index.js";

describe("traffic lights and signs", () => {
  it("colours a traffic light box by its lit colour", () => {
    expect(boxColor({ cls: "traffic light", state: "red", level: "danger" })).toBe(LIGHT_COLORS.red);
    expect(boxColor({ cls: "traffic light", state: "green", level: "none" })).toBe(LIGHT_COLORS.green);
    expect(boxColor({ cls: "traffic light", state: null, level: "none" })).toBe(LEVEL_COLORS.none);
    expect(boxColor({ cls: "car", level: "caution" })).toBe(LEVEL_COLORS.caution);
    expect(boxColor({ cls: "car", level: "none", near: true })).toBe(NEAR_COLOR);
    expect(boxColor({ cls: "traffic light", state: "green", level: "none", near: true })).toBe(
      LIGHT_COLORS.green,
    );
  });

  it("puts new classes in their Detection & alerts group", () => {
    expect(groupOf("traffic light")).toBe("traffic_lights");
    expect(groupOf("stop sign")).toBe("traffic_signs");
    expect(groupOf("truck")).toBe("vehicles");
  });

  it("labels a traffic light with its colour", () => {
    expect(labelFor({ cls: "traffic light", state: "red", distance_m: 12.2 })).toBe("Red light 12 m");
  });
});
