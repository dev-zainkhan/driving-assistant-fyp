/* global globalThis */
// The server forwards each phone's JPEG unchanged (binary WebSocket frame). React Native's <Image>
// cannot take bytes, so a frame becomes a data URI. At most one per FRAME_MS per slot is shown;
// the newest frame wins (never a queue).
import { boxColor, coverCrop, LEVEL_WIDTH, mapBox } from "@da/client";

export const FRAME_MS = 33; // display up to 30 fps

const CHUNK = 0x8000;

/** JPEG bytes (Uint8Array) -> "data:image/jpeg;base64,..." */
export function jpegDataUri(bytes) {
  let bin = "";
  for (let i = 0; i < bytes.length; i += CHUNK) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
  }
  return "data:image/jpeg;base64," + globalThis.btoa(bin);
}

/**
 * Boxes of one overlay in slot pixels, through the same cover crop as <Image resizeMode="cover">
 * (centred), white first and orange last (on top). srcW/srcH: the phone's frame size.
 * @returns {{key: string, x: number, y: number, w: number, h: number, color: string, width: number, o: object}[]}
 */
export function slotBoxes(objects, srcW, srcH, dstW, dstH, thick = false) {
  if (!objects?.length || !dstW || !dstH) return [];
  const crop = coverCrop(srcW, srcH, dstW, dstH, 0.5);
  const order = { none: 0, info: 1, caution: 2, danger: 3 };
  const out = [];
  [...objects]
    .sort((a, b) => (order[a.level] ?? 0) - (order[b.level] ?? 0))
    .forEach((o, i) => {
      const [x1, y1, x2, y2] = mapBox(o.box, crop, srcW, srcH, dstW, dstH);
      if (x2 < 0 || y2 < 0 || x1 > dstW || y1 > dstH) return;
      out.push({
        key: `${o.track_id ?? "n"}-${i}`,
        x: x1,
        y: y1,
        w: x2 - x1,
        h: y2 - y1,
        color: boxColor(o),
        width: (LEVEL_WIDTH[o.level] ?? 2) * (thick ? 1.6 : 1),
        o,
      });
    });
  return out;
}

/** Road polygons (0..1) as SVG "x,y x,y ..." strings in slot pixels. */
export function slotRoad(polygons, srcW, srcH, dstW, dstH) {
  if (!polygons?.length || !dstW || !dstH) return [];
  const crop = coverCrop(srcW, srcH, dstW, dstH, 0.5);
  const kx = dstW / crop.sw;
  const ky = dstH / crop.sh;
  return polygons.map((poly) =>
    poly
      .map(([x, y]) => `${((x * srcW - crop.sx) * kx).toFixed(1)},${((y * srcH - crop.sy) * ky).toFixed(1)}`)
      .join(" "),
  );
}
