import { describe, expect, it } from "vitest";
import { DrivingAssistantClient } from "../src/client.js";

describe("processed video files (playlist, 2026-12-13)", () => {
  it("keeps each camera's processed video from welcome and playlist messages", () => {
    const c = new DrivingAssistantClient({ baseUrl: "192.168.1.2:8000" });
    const seen = [];
    c.on("playlist", (m) => seen.push(m));
    c.handle(
      JSON.stringify({
        type: "welcome",
        protocol: 1,
        cameras: [],
        settings: {},
        playlist: { front: { state: "making_video", video_url: null, progress: 0.4, name: "front.mp4" } },
      }),
    );
    expect(c.playlist.front.state).toBe("making_video");
    c.handle(
      JSON.stringify({
        type: "playlist",
        cameras: {
          front: {
            state: "ready",
            video_url: "/api/processed/0123456789abcdef.mp4",
            progress: 1,
            name: "front.mp4",
          },
        },
      }),
    );
    expect(seen).toHaveLength(1);
    expect(c.videoUrl(c.playlist.front.video_url)).toBe(
      "http://192.168.1.2:8000/api/processed/0123456789abcdef.mp4",
    );
    expect(c.videoUrl(null)).toBeNull();
  });
});
