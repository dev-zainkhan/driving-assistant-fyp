import { describe, expect, it } from "vitest";
import {
  LEVEL_COLORS,
  LIGHT_COLORS,
  boxColor,
  NEAR_COLOR,
  coverCrop,
  drawRoad,
  groupOf,
  labelFor,
} from "../src/index.js";

describe("traffic lights, signs and road", () => {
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

  it("draws the road through the picture's crop", () => {
    const calls = [];
    const ctx = new Proxy(
      {},
      {
        get: (_, name) => (name in ctx_props ? ctx_props[name] : (...args) => calls.push([name, ...args])),
        set: () => true,
      },
    );
    const ctx_props = {};
    const crop = coverCrop(640, 360, 320, 360); // a tall slot keeps the middle 320 px
    drawRoad(
      ctx,
      [
        [
          [0.5, 1],
          [0.75, 0.5],
          [0.25, 0.5],
        ],
      ],
      crop,
      640,
      360,
      320,
      360,
    );
    const moves = calls.filter(([n]) => n === "moveTo" || n === "lineTo");
    expect(moves[0]).toEqual(["moveTo", 160, 360]); // x 0.5 -> middle of the slot
    expect(moves[1]).toEqual(["lineTo", 320, 180]); // x 0.75 -> right edge of the crop
    expect(calls.some(([n]) => n === "fill")).toBe(true);
    drawRoad(ctx, null, crop, 640, 360, 320, 360); // nothing to draw: no error
  });
});
