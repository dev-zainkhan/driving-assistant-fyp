import { useEffect, useRef, useState } from "react";

/** url -> Promise of a local blob URL: each processed video is downloaded once per page. */
const cache = new Map();

/**
 * Download the WHOLE processed video once (progress 0..1), then play it from the phone's memory,
 * so a slow Wi-Fi does not make it stutter (no picture-by-picture streaming).
 * @param {string} url
 * @param {(p: number) => void} [onProgress]
 * @returns {Promise<string>}
 */
function download(url, onProgress) {
  if (!cache.has(url)) {
    const p = (async () => {
      const r = await fetch(url);
      if (!r.ok) throw new Error(`server said ${r.status}`);
      const total = Number(r.headers.get("content-length")) || 0;
      if (!r.body?.getReader) return URL.createObjectURL(await r.blob());
      const reader = r.body.getReader();
      const parts = [];
      let got = 0;
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        parts.push(value);
        got += value.length;
        if (total) onProgress?.(got / total);
      }
      return URL.createObjectURL(new Blob(parts, { type: "video/mp4" }));
    })();
    p.catch(() => cache.delete(url)); // try again next time
    cache.set(url, p);
  }
  return cache.get(url);
}

/**
 * A camera slot's processed video (boxes, warnings and sound made on the laptop), looping.
 * @param {{ url: string }} props
 */
export function ProcessedVideo({ url }) {
  const ref = useRef(null);
  const [src, setSrc] = useState(null);
  const [pct, setPct] = useState(0);
  const [error, setError] = useState(null);
  useEffect(() => {
    let alive = true;
    setSrc(null);
    setError(null);
    setPct(0);
    download(url, (p) => alive && setPct(Math.round(p * 100)))
      .then((s) => alive && setSrc(s))
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [url]);
  useEffect(() => {
    const v = ref.current;
    if (!v || !src) return;
    // With sound if the browser allows it (the Start tap counts); else muted rather than not at all.
    v.play().catch(() => {
      v.muted = true;
      v.play().catch(() => {});
    });
  }, [src]);
  return (
    <>
      {src && <video ref={ref} className="processed-video" src={src} autoPlay loop playsInline />}
      {!src && (
        <div className="video-tag">{error ? `Video not loaded: ${error}` : `Getting the video… ${pct}%`}</div>
      )}
    </>
  );
}
