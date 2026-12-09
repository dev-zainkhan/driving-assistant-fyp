// Render scenes.html in headless Chrome, frame by frame, and make GIFs with ffmpeg.
const http = require("http"), fs = require("fs"), path = require("path"), { spawn, execFileSync } = require("child_process");
const D = __dirname, only = process.argv[2] || "";
const names = new Set();
const finish = (code) => { try { chrome.kill(); } catch {}
  if (!code) for (const n of names) {
    const dir = path.join(D, "f", n), out = path.join(D, n + ".gif");
    execFileSync("ffmpeg", ["-y", "-v", "error", "-framerate", "100/6", "-i", path.join(dir, "%04d.png"), "-filter_complex",
      "split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", "-loop", "0", out]);
    const c = fs.readdirSync(dir).length; const pick = [.2, .4, .6, .75, .95].map((q) => Math.floor(q * c));
    execFileSync("ffmpeg", ["-y", "-v", "error", "-i", path.join(dir, "%04d.png"), "-vf", `select='${pick.map((i) => `eq(n\\,${i})`).join("+")}',scale=600:-1,tile=2x3`, "-frames:v", "1", path.join(D, n + "_sheet.png")]);
    console.log(n, c, "frames", (fs.statSync(out).size / 1e6).toFixed(1) + " MB");
  }
  process.exit(code); };
const srv = http.createServer((q, r) => {
  if (q.method === "GET") { r.setHeader("content-type", "text/html; charset=utf-8"); return r.end(fs.readFileSync(path.join(D, "scenes.html"))); }
  const ch = []; q.on("data", (c) => ch.push(c)).on("end", () => {
    const m = q.url.match(/^\/f\/(\w+)\/(\d+)$/); r.end("ok");
    if (m) { const dir = path.join(D, "f", m[1]); if (!names.has(m[1])) { fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true }); names.add(m[1]); } fs.writeFileSync(path.join(dir, m[2] + ".png"), Buffer.concat(ch)); }
    else if (q.url === "/err") { console.log("PAGE ERROR", Buffer.concat(ch).toString()); finish(1); } else finish(0);
  });
});
let chrome;
srv.listen(0, "127.0.0.1", () => {
  chrome = spawn("C:/Program Files/Google/Chrome/Application/chrome.exe", ["--headless=new", "--no-first-run", "--user-data-dir=" + path.join(D, "prof"), `http://127.0.0.1:${srv.address().port}/?only=${only}`], { stdio: "ignore" });
});
setTimeout(() => { console.log("timeout"); finish(1); }, 270000);
