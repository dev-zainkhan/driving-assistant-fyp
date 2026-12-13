import { describe, expect, it } from "vitest";
import { processingPageUrl } from "../src/index";

describe("processingPageUrl", () => {
  it("turns an address ending in /camera into the video processing page", () => {
    expect(processingPageUrl("192.168.1.2:8000/camera")).toBe("http://192.168.1.2:8000/camera/");
    expect(processingPageUrl(" http://192.168.1.2:8000/Camera/ ")).toBe("http://192.168.1.2:8000/camera/");
    expect(processingPageUrl("https://laptop.test/camera")).toBe("https://laptop.test/camera/");
  });

  it("leaves normal server addresses alone", () => {
    expect(processingPageUrl("192.168.1.2:8000")).toBeNull();
    expect(processingPageUrl("192.168.1.2:8000/cameras")).toBeNull();
    expect(processingPageUrl("/camera")).toBeNull();
    expect(processingPageUrl("")).toBeNull();
    expect(processingPageUrl(undefined)).toBeNull();
  });
});
