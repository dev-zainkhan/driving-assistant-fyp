export const LEVEL_COLORS = {
  none: "#ffffff", // far, just tracked
  caution: "#facc15", // a little near
  danger: "#fb923c", // near, warn now
  info: "#3b82f6", // signs
};

export const LEVEL_WIDTH = { none: 2, caution: 3, danger: 4, info: 3 };

/** Box colour of a traffic light: the colour it shows. */
export const LIGHT_COLORS = { red: "#ef4444", yellow: "#facc15", green: "#22c55e" };

/** Box colour of a thing closer than its show distance (server `near`, Advanced > Boxes). */
export const NEAR_COLOR = "#ef4444";

/**
 * Colour of an object's box: traffic lights by their lit colour, signs blue, things that are near
 * (`near: true`, 2026-12-13) red, everything else by level.
 */
export function boxColor(o) {
  if (o.cls === "traffic light" && o.state && LIGHT_COLORS[o.state]) return LIGHT_COLORS[o.state];
  if (o.cls === "stop sign" || o.cls === "road sign" || o.cls === "sign board") return LEVEL_COLORS.info;
  if (o.near) return NEAR_COLOR;
  return LEVEL_COLORS[o.level] ?? LEVEL_COLORS.none;
}

/**
 * Draw the road area from the road model (a light green shape with a green edge), through
 * the same cover crop as the picture so it lines up on any slot size.
 */
export function drawRoad(ctx, polygons, crop, srcW, srcH, dstW, dstH, scale = 1) {
  if (!polygons?.length) return;
  const kx = dstW / crop.sw;
  const ky = dstH / crop.sh;
  ctx.save();
  ctx.beginPath();
  for (const poly of polygons) {
    poly.forEach(([x, y], i) => {
      const px = (x * srcW - crop.sx) * kx;
      const py = (y * srcH - crop.sy) * ky;
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
    ctx.closePath();
  }
  ctx.fillStyle = "rgba(34, 197, 94, 0.22)";
  ctx.fill("evenodd");
  ctx.lineWidth = 2 * scale;
  ctx.strokeStyle = "rgba(34, 197, 94, 0.85)";
  ctx.stroke();
  ctx.restore();
}

/**
 * Source rectangle to draw so the image covers the destination (object-fit: cover).
 * focusY (0..1): which height of the picture to keep in the middle when the top and bottom
 * must be cut off, e.g. the road in a wide, short slot. Default 0.5 = the centre.
 */
export function coverCrop(srcW, srcH, dstW, dstH, focusY = 0.5) {
  const srcRatio = srcW / srcH;
  const dstRatio = dstW / dstH;
  if (srcRatio > dstRatio) {
    const sw = srcH * dstRatio;
    return { sx: (srcW - sw) / 2, sy: 0, sw, sh: srcH };
  }
  const sh = srcW / dstRatio;
  const sy = Math.min(srcH - sh, Math.max(0, focusY * srcH - sh / 2));
  return { sx: 0, sy, sw: srcW, sh };
}

/**
 * Height to keep in view for a camera: the middle of the road area, between the horizon of
 * its lane (Lane setup) and the bottom of the picture. 0.5 when there is no lane.
 */
export function roadFocus(lanePolygon) {
  if (!lanePolygon || lanePolygon.length !== 4) return 0.5;
  const horizon = lanePolygon[3][1];
  return (horizon + 1) / 2;
}

/** Map a normalised box to destination pixels through a cover crop. */
export function mapBox(box, crop, srcW, srcH, dstW, dstH) {
  const kx = dstW / crop.sw;
  const ky = dstH / crop.sh;
  return [
    (box[0] * srcW - crop.sx) * kx,
    (box[1] * srcH - crop.sy) * ky,
    (box[2] * srcW - crop.sx) * kx,
    (box[3] * srcH - crop.sy) * ky,
  ];
}

/** Draw a picture so it covers the slot (cut at the sides or top/bottom, never stretched). */
export function drawImageCover(ctx, img, dstW, dstH, focusY = 0.5) {
  const crop = coverCrop(img.width, img.height, dstW, dstH, focusY);
  ctx.drawImage(img, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, dstW, dstH);
  return crop;
}

/** Draw a zone polygon (e.g. the lane trapezoid) through a cover crop, for tuning. */
export function drawZone(
  ctx,
  polygon,
  crop,
  srcW,
  srcH,
  dstW,
  dstH,
  color = "rgba(59,130,246,0.9)",
  scale = 1,
) {
  if (polygon.length < 3) return;
  const kx = dstW / crop.sw;
  const ky = dstH / crop.sh;
  ctx.save();
  ctx.beginPath();
  polygon.forEach(([x, y], i) => {
    const px = (x * srcW - crop.sx) * kx;
    const py = (y * srcH - crop.sy) * ky;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  });
  ctx.closePath();
  ctx.fillStyle = color.replace(/[\d.]+\)$/, "0.12)");
  ctx.fill();
  ctx.setLineDash([8 * scale, 6 * scale]);
  ctx.lineWidth = 2 * scale;
  ctx.strokeStyle = color;
  ctx.stroke();
  ctx.restore();
}

/** The text on an object's box: road sign name, board text, light colour or class, and distance. */
export function labelFor(o) {
  if (o.cls === "sign board" && o.text) return o.text;
  if (o.cls === "road sign" && o.label) return o.label;
  const base = o.cls === "traffic light" && o.state ? `${o.state} light` : o.cls;
  const name = base.charAt(0).toUpperCase() + base.slice(1);
  return o.distance_m == null ? name : `${name} ${Math.round(o.distance_m)} m`;
}

/** Classes that are vehicles (rickshaw: our own model, 2026-12-09). */
export const VEHICLE_CLASSES = ["car", "bus", "truck", "motorcycle", "bicycle", "rickshaw"];

/** Which group of the Detection & alerts screen an object belongs to. */
export function groupOf(cls) {
  if (cls === "person") return "people";
  if (VEHICLE_CLASSES.includes(cls)) return "vehicles";
  if (cls === "traffic light") return "traffic_lights";
  if (cls === "stop sign" || cls === "road sign") return "traffic_signs";
  if (cls === "pothole") return "potholes";
  if (cls === "speed breaker") return "speed_breakers";
  return cls;
}

/**
 * Draw the boxes of one overlay.
 * opts.labels: "all" | "warnings" (default) | "none" | a function (object) => true/false
 * opts.thick: night vision style (slide 30): thicker boxes
 */
export function drawObjects(ctx, objects, crop, srcW, srcH, dstW, dstH, opts = {}) {
  const scale = (opts.scale ?? 1) * (opts.thick ? 1.6 : 1);
  const labels = opts.labels ?? "warnings";
  // draw white first, danger last (on top)
  const order = { none: 0, info: 1, caution: 2, danger: 3 };
  const sorted = [...objects].sort((a, b) => order[a.level] - order[b.level]);
  for (const o of sorted) {
    const [x1, y1, x2, y2] = mapBox(o.box, crop, srcW, srcH, dstW, dstH);
    if (x2 < 0 || y2 < 0 || x1 > dstW || y1 > dstH) continue;
    const color = boxColor(o);
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = LEVEL_WIDTH[o.level] * scale;
    if (o.level === "danger") {
      ctx.shadowColor = color;
      ctx.shadowBlur = 12 * scale;
    }
    const r = 6 * scale;
    ctx.beginPath();
    if ("roundRect" in ctx) ctx.roundRect(x1, y1, x2 - x1, y2 - y1, r);
    else ctx.rect(x1, y1, x2 - x1, y2 - y1);
    ctx.stroke();
    ctx.restore();
    const isWarning = o.level === "danger" || o.level === "caution";
    const show =
      o.cls === "sign board" ||
      (typeof labels === "function" ? labels(o) : labels === "all" || (labels === "warnings" && isWarning));
    if (show) {
      const text = labelFor(o);
      ctx.save();
      ctx.font = `600 ${13 * scale}px system-ui, sans-serif`;
      const w = ctx.measureText(text).width + 10 * scale;
      const h = 18 * scale;
      const ty = Math.max(0, y1 - h - 2 * scale);
      ctx.fillStyle = color;
      ctx.fillRect(x1, ty, w, h);
      ctx.fillStyle = o.level === "none" ? "#111" : "#1a1206";
      ctx.fillText(text, x1 + 5 * scale, ty + 13 * scale);
      ctx.restore();
    }
  }
}
