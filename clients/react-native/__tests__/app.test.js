/**
 * React Native app: frames, boxes, the start screen and the live view, with a fake server client.
 */
import { act, create } from "react-test-renderer";
import { Text } from "react-native";
import App, { BACK, ErrorBoundary } from "../App";
import { LiveView } from "../src/components/LiveView";
import { jpegDataUri, slotBoxes, slotRoad } from "../src/frames";
import { autoPick } from "../src/screens/SettingsScreens";
import { StartScreen, VisionTypeScreen, cleanServerAddress } from "../src/screens/SetupScreens";
import { groupRows } from "../src/screens/TuningScreens";

const texts = (root) =>
  root
    .findAllByType(Text)
    .map((t) => [].concat(t.props.children).join(""))
    .join(" | ");

describe("frames", () => {
  it("turns JPEG bytes into a data URI", () => {
    const uri = jpegDataUri(new Uint8Array([0xff, 0xd8, 0xff, 0xe0]));
    expect(uri).toBe("data:image/jpeg;base64,/9j/4A==");
  });

  it("maps boxes through the same cover crop as the picture", () => {
    // 640x360 picture in a 320x180 slot: no crop, half size
    const [b] = slotBoxes([{ box: [0.25, 0.5, 0.75, 1], level: "danger", cls: "car" }], 640, 360, 320, 180);
    expect([b.x, b.y, b.w, b.h]).toEqual([80, 90, 160, 90]);
    expect(b.color).toBe("#fb923c");
    // a square slot cuts off the left and right: x = 0.5 stays in the middle
    const [c] = slotBoxes([{ box: [0.5, 0, 0.5, 1], level: "none", cls: "car" }], 640, 360, 200, 200);
    expect(c.x).toBeCloseTo(100);
    expect(slotBoxes([], 640, 360, 100, 100)).toEqual([]);
  });

  it("draws danger boxes last and makes road polygons", () => {
    const boxes = slotBoxes(
      [
        { box: [0, 0, 1, 1], level: "danger", cls: "car" },
        { box: [0, 0, 1, 1], level: "none", cls: "car" },
      ],
      640,
      360,
      640,
      360,
    );
    expect(boxes.map((b) => b.o.level)).toEqual(["none", "danger"]);
    expect(
      slotRoad(
        [
          [
            [0, 1],
            [1, 1],
            [0.5, 0.5],
          ],
        ],
        640,
        360,
        640,
        360,
      ),
    ).toEqual(["0.0,360.0 640.0,360.0 320.0,180.0"]);
  });
});

describe("screens' helpers", () => {
  it("picks backup videos by name and groups advanced rows", () => {
    expect(
      autoPick([
        { name: "front.webm", path: "a/front.webm" },
        { name: "x.mp4", path: "x" },
      ]),
    ).toEqual({ front: "a/front.webm" });
    expect(
      groupRows([
        { group: "A", name: "a" },
        { group: "B", name: "b" },
        { group: "A", name: "c" },
      ]).map((g) => g.rows.length),
    ).toEqual([2, 1]);
    expect(BACK.playback).toBe("incidents");
  });
});

describe("start screen", () => {
  it("asks for the laptop address first", async () => {
    let root;
    await act(async () => {
      root = create(<App />);
    });
    expect(texts(root.root)).toContain("Start Driving Assistant");
    await act(async () => root.unmount());
  });
});

describe("server address", () => {
  it("fixes spaces and commas, and refuses what Android can't connect to", () => {
    expect(cleanServerAddress(" 192.168.31.212:8000 ")).toBe("192.168.31.212:8000");
    expect(cleanServerAddress("192,168.31.212 : 8000")).toBe("192.168.31.212:8000");
    expect(cleanServerAddress("http://192.168.1.10:8000/")).toBe("http://192.168.1.10:8000");
    expect(cleanServerAddress("laptop.local")).toBe("laptop.local");
    expect(cleanServerAddress("192.168.1.10:99999")).toBeNull();
    expect(cleanServerAddress("http//192.168.1.10")).toBeNull();
    expect(cleanServerAddress("192.168.1.10:80a")).toBeNull();
    expect(cleanServerAddress("")).toBeNull();
  });

  it("shows an error screen instead of closing when a screen throws", async () => {
    const Boom = () => {
      throw new Error("bad screen");
    };
    const onReset = jest.fn();
    const spy = jest.spyOn(console, "error").mockImplementation(() => {});
    let root;
    await act(async () => {
      root = create(
        <ErrorBoundary onReset={onReset}>
          <Boom />
        </ErrorBoundary>,
      );
    });
    spy.mockRestore();
    expect(texts(root.root)).toContain("bad screen");
    await act(async () => root.unmount());
  });
});

describe("start screen with /camera", () => {
  it("opens the video processing page in the browser instead of connecting", async () => {
    const { Linking } = require("react-native");
    const open = jest.spyOn(Linking, "openURL").mockResolvedValue(true);
    const onStart = jest.fn();
    let root;
    await act(async () => {
      root = create(<StartScreen initialServer="192.168.1.2:8000/camera/" onStart={onStart} />);
    });
    const button = root.root.findAll(
      (n) => n.props.label === "Start Driving Assistant" && n.props.onPress,
    )[0];
    await act(async () => button.props.onPress());
    expect(open).toHaveBeenCalledWith("http://192.168.1.2:8000/camera/");
    expect(onStart).not.toHaveBeenCalled();
    expect(texts(root.root)).toContain("Opened the video processing page");
    open.mockRestore();
    await act(async () => root.unmount());
  });
});

describe("vision type (first setup)", () => {
  it("lets Continue work when the server can't be reached, and says why", async () => {
    const go = jest.fn();
    const onSetupDone = jest.fn();
    const updateSettings = jest.fn();
    const da = {
      client: { baseUrl: "http://192.168.1.10:8000" },
      connection: "reconnecting",
      settings: null,
      updateSettings,
    };
    let root;
    await act(async () => {
      root = create(<VisionTypeScreen da={da} go={go} setup onSetupDone={onSetupDone} />);
    });
    expect(texts(root.root)).toContain("Can't reach the server at http://192.168.1.10:8000");
    const cont = root.root.findAll((n) => n.props.label === "Continue" && n.props.onPress)[0];
    expect(cont.props.disabled).toBe(false);
    await act(async () => cont.props.onPress());
    expect(go).toHaveBeenCalledWith("check");
    expect(updateSettings).not.toHaveBeenCalled();
    expect(onSetupDone).not.toHaveBeenCalled(); // asked again next time, when the server is up
    await act(async () => root.unmount());
  });
});

/** A stand-in for DrivingAssistantClient: events only. */
function fakeClient() {
  const listeners = {};
  return {
    settings: null,
    on(ev, fn) {
      (listeners[ev] ??= new Set()).add(fn);
      return () => listeners[ev].delete(fn);
    },
    emit(ev, v) {
      listeners[ev]?.forEach((fn) => fn(v));
    },
    saveIncident: jest.fn(() => Promise.resolve()),
  };
}

const none = { level: "none", codes: [], text: "", since: 0 };

describe("live view", () => {
  it("shows the warning pill and the lane change banner on the front slot", async () => {
    const client = fakeClient();
    const da = {
      client,
      connection: "open",
      cameras: { front: "online", left: "online", right: "online", back: "offline" },
      warnings: {
        front: { level: "danger", codes: ["LANE_LEFT"], text: "Car on left, stay in lane", since: 1 },
        left: { level: "caution", codes: ["VEHICLE_LEFT"], text: "Car on left", since: 1 },
        right: none,
        back: none,
      },
      settings: { voice: false, stream_width: 640, stream_height: 360 },
    };
    let root;
    await act(async () => {
      root = create(<LiveView da={da} onSettings={() => {}} />);
    });
    const t = texts(root.root);
    expect(t).toContain("Car on left, stay in lane"); // pill and red banner
    expect(t).toContain("← Moving into the left lane");
    expect(t).toContain("Car on left"); // left slot warns
    expect(t).toContain("offline"); // back camera
    await act(async () => {
      client.emit("incident_detected", { cause: "hard_jolt", status: "saving" });
    });
    expect(texts(root.root)).toContain("Hard jolt detected, saving");
    await act(async () => root.unmount());
  });

  it("says when the server connection is lost", async () => {
    const da = {
      client: fakeClient(),
      connection: "reconnecting",
      cameras: { front: "offline", left: "offline", right: "offline", back: "offline" },
      warnings: { front: none, left: none, right: none, back: none },
      settings: null,
    };
    let root;
    await act(async () => {
      root = create(<LiveView da={da} onSettings={() => {}} />);
    });
    expect(texts(root.root)).toContain("Server connection lost, reconnecting");
    await act(async () => root.unmount());
  });
});
