// Pitch v3: the problem, four animated examples, the proposed solution, the same four moments solved.
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.SKILL_DIR + "/scripts/apply_theme.js");
const A = (n) => path.join(__dirname, "anim", n);
const THEME = {
  name: "Driving Assistant Pitch", headFontFace: "Arial", bodyFontFace: "Calibri",
  colors: { dk1: "15191E", lt1: "FFFFFF", dk2: "2F3742", lt2: "D1D5DB", accent1: "F97316", accent2: "FACC15", accent3: "3B82F6", accent4: "F87171", accent5: "94A3B8", accent6: "34D399", hlink: "93C5FD", folHlink: "94A3B8" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "Driving Assistant";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const ph = (name, type, o) => ({ placeholder: { options: { name, type, margin: 0, align: "left", ...o }, text: "" } });
const bg = { color: C.text1 };
pres.defineSlideMaster({ title: "COVER", background: bg, objects: [
  { text: { text: "Final Year Project", options: { x: 0.8, y: 1.2, w: 6, h: 0.4, fontSize: 16, bold: true, color: C.accent6, margin: 0 } } },
  ph("title", "title", { x: 0.8, y: 1.7, w: 7.4, h: 1.3, fontSize: 60, bold: true, color: C.background1, valign: "middle" }),
  ph("body", "body", { x: 0.8, y: 3.1, w: 7.0, h: 1.2, fontSize: 24, color: C.background2, valign: "top" }),
  ph("team", "body", { x: 0.8, y: 5.6, w: 7.0, h: 0.5, fontSize: 18, bold: true, color: C.background1, valign: "middle" }),
] });
pres.defineSlideMaster({ title: "TITLE", background: bg, objects: [
  ph("title", "title", { x: 0.6, y: 0.45, w: 12.13, h: 0.95, fontSize: 48, bold: true, color: C.background1, valign: "middle" }),
  ph("body", "body", { x: 0.6, y: 6.5, w: 12.13, h: 0.5, fontSize: 18, color: C.background2, valign: "middle" }),
] });
const scene = (title, label, color) => pres.defineSlideMaster({ title, background: bg, objects: [
  { text: { text: label, options: { x: 0.6, y: 0.3, w: 6, h: 0.3, fontSize: 14, bold: true, color, margin: 0 } } },
  ph("title", "title", { x: 0.6, y: 0.6, w: 12.13, h: 0.7, fontSize: 32, bold: true, color: C.background1, valign: "middle" }),
  ph("body", "body", { x: 0.6, y: 6.62, w: 11.4, h: 0.5, fontSize: 20, color: C.background2, valign: "middle" }),
], slideNumber: { x: 12.2, y: 6.95, w: 0.53, h: 0.3, fontSize: 10, color: C.accent5, align: "right" } });
scene("PROBLEM", "The problem", C.accent4);
scene("SOLUTION", "Our solution", C.accent6);
scene("REFERENCE", "For reference", C.accent5);
pres.defineSlideMaster({ title: "END", background: bg, objects: [ph("title", "title", { x: 0.7, y: 2.75, w: 11.93, h: 2, fontSize: 60, bold: true, color: C.background1, valign: "middle", align: "center" })] });

let sec;
const section = (t) => { sec = t; pres.addSection({ title: t }); };
function add(m, title, body, notes) {
  const s = pres.addSlide({ masterName: m, sectionTitle: sec });
  s.addText(title, { placeholder: "title" });
  if (body) s.addText(body, { placeholder: "body" });
  s.addNotes(notes);
  return s;
}
const video = (s, n, alt) => s.addImage({ path: path.join(__dirname, "anim3", n + "_poster.jpg"), x: 0.6, y: 1.46, w: 12.13, h: 5.05, altText: alt, objectName: "VID:" + n });

section("Problem");
// objectName "anim:<group>:<effect>" is read by animate.ps1, which adds PowerPoint animations in group order.
const an = (g, e) => ({ objectName: `anim:${g}:${e}` });
const GW = 5.7, GH = (5.7 * 316) / 760, GX = [0.79, 0.79 + 5.7 + 0.35];
function grid(s, items, prefix, col) {
  items.forEach(([n, title], i) => {
    const x = GX[i % 2], ly = i < 2 ? 1.38 : 4.25, gy = ly + 0.38;
    s.addShape(pres.shapes.OVAL, { x, y: ly + 0.02, w: 0.3, h: 0.3, fill: { color: col }, line: { type: "none" }, ...an(i + 1, "fade") });
    s.addText(String(i + 1), { x, y: ly + 0.02, w: 0.3, h: 0.3, fontSize: 13, bold: true, color: C.text1, align: "center", valign: "middle", margin: 0, ...an(i + 1, "fade") });
    s.addText(title, { x: x + 0.42, y: ly, w: GW - 0.42, h: 0.34, fontSize: 17, bold: true, color: C.background1, margin: 0, valign: "middle", isTextBox: true, ...an(i + 1, "fade") });
    s.addImage({ path: path.join(__dirname, "anim3", "gif", `${n}_${prefix}.gif`), x, y: gy, w: GW, h: GH, altText: title, ...an(i + 1, "zoom") });
  });
}
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: sec });
  s.addText("Driving Assistant", { placeholder: "title" });
  s.addText("An AI co-driver that sees what the driver misses on Pakistan's roads", { placeholder: "body" });
  s.addText("Alishba  ·  Zain  ·  Bilawal  ·  Bilal", { placeholder: "team" });
  s.addImage({ path: path.join(__dirname, "anim3", "title_car.png"), x: 8.55, y: 1.0, w: 3.9, h: 5.2, altText: "A car with four camera views around it", sizing: { type: "contain", w: 3.9, h: 5.2 }, ...an(1, "zoom") });
  s.addNotes("Assalam o alaikum. We are building a driving assistant for Pakistan's roads. It watches the road on all four sides and tells the driver in time.");
}
{
  const s = add("PROBLEM", "Real news: drivers who cannot see, and nobody checks", null,
    "These are real news reports. ProPakistani, July 2025: eye tests of 5,000 truck drivers in Sindh found that 4 in 10 had vision problems. Daily Pakistan, December 2024: a TV sting showed a blind man in Islamabad getting a driving licence for a Rs 30,000 bribe, without any medical test. ProPakistani, October 2026: after a crash in Garhi Shahu killed three members of a family, Lahore ordered new medical tests for commercial drivers, with eyesight and colour blindness checks. Dawn, July 2026: a fast-moving truck ran over and killed three men on a motorbike on the Karachi outskirts. So many drivers cannot see well, they still get licences, and people on motorcycles pay the price. That is the problem our project solves.");
  const R = (n) => path.join(__dirname, "realnews2", n + ".jpg");
  const shots = [
    ["m1", 3.445, 1.42, 3.427, "ProPakistani · 8 Jul 2025 · Sindh"],
    ["m2", 7.372, 1.42, 2.516, "Daily Pakistan · 12 Dec 2024 · Islamabad"],
    ["m5", 3.442, 4.3, 3.373, "ProPakistani · 16 Oct 2026 · Lahore"],
    ["m4", 7.316, 4.3, 2.575, "Dawn · 27 Jul 2026 · Karachi"],
  ];
  shots.forEach(([n, x, y, w, cap], i) => {
    const o = an(i + 1, "zoom");
    s.addImage({ path: R(n), x, y, w, h: 2.55, altText: cap, shadow: { type: "outer", color: "000000", opacity: 0.5, blur: 12, offset: 4, angle: 90 }, ...o });
    s.addText(cap, { x, y: y + 2.55 + 0.05, w: w + 1, h: 0.28, fontSize: 12, color: C.background2, margin: 0, isTextBox: true, ...o });
  });
}
{
  const s = add("PROBLEM", "On our roads, drivers often cannot see in time", "Real numbers from Pakistan, 2024 and 2025.",
    "These numbers are real and recent. Rescue 1122 counted 4,791 road deaths in Punjab in 2025, and in more than 75 percent of the deadly crashes a motorcycle was involved. In Sindh, 5,000 truck drivers had their eyes checked in 2025 and 40 percent had poor eyesight, unfit to drive. And in December 2024 a TV sting in Islamabad showed a blind man getting a driving licence for a Rs 30,000 bribe. So weak eyesight on our roads is real, and nobody checks it well.");
  const stats = [
    ["4,791", "people died on Punjab's roads in 2025", "Rescue 1122, 2025", C.accent4],
    ["75%+", "of the deadly crashes in Punjab involved a motorcycle", "Rescue 1122, 2025", C.accent2],
    ["40%", "of 5,000 truck drivers checked in Sindh had poor eyesight", "Sindh, 2025", C.accent1],
    ["Rs 30,000", "bribe, and a blind man got a driving licence", "Islamabad TV sting, Dec 2024", C.accent3],
  ];
  stats.forEach(([n, t, src, c], i) => {
    const x = 0.6 + (i % 2) * 6.17, y = 1.5 + Math.floor(i / 2) * 2.5, w = 5.96, o = an(i + 1, "zoom");
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 2.25, rectRadius: 0.1, fill: { color: C.text2 }, line: { type: "none" }, ...o });
    s.addText(n, { x: x + 0.3, y: y + 0.2, w: w - 0.6, h: 0.95, fontSize: 48, bold: true, color: c, margin: 0, isTextBox: true, ...o });
    s.addText(t, { x: x + 0.3, y: y + 1.15, w: w - 0.6, h: 0.6, fontSize: 18, color: C.background1, margin: 0, isTextBox: true, valign: "top", ...o });
    s.addText(src, { x: x + 0.3, y: y + 1.78, w: w - 0.6, h: 0.32, fontSize: 13, color: C.background2, margin: 0, isTextBox: true, ...o });
  });
}
const FOUR = [["side", "Weak side vision: the motorcycle on the right"], ["night", "Night blindness: a man crossing a dark road"], ["light", "Colour blindness: red looks like green"], ["board", "Blurred far vision: the board says speed breaker"]];
{
  const s = add("PROBLEM", "What the driver misses", null,
    "Four everyday moments on a Pakistani road, all playing at once. One: weak side vision, the driver changes lane into a motorcycle with two riders. Two: night blindness, the man crossing is seen when it is too late. Three: colour blindness, on the left normal eyes stop at the red light, on the right the colour-blind driver goes on into a truck. Four: blurred far vision, the green board says speed breaker ahead in Urdu, but the driver cannot read it.");
  grid(s, FOUR, "bad", C.accent4);
}
section("Solution");
{
  const s = add("SOLUTION", "Our solution: Driving Assistant", "Four phone cameras watch all sides. Our AI server finds the danger. The driver sees and hears one clear warning.",
    "Phone cameras on all four sides send live video to our AI server. The server finds motorcycles, people, lights, boards and speed breakers, and the driver gets one big warning on the screen and also hears it.");
  s.addImage({ path: path.join(__dirname, "anim3", "gif", "flow.gif"), x: 1.67, y: 1.5, w: 10, h: 4.17, altText: "Cameras send video to the AI server, which warns the driver", ...an(1, "fade") });
  [["4 cameras watch", 1.67, 3.3], ["AI server finds danger", 5.0, 3.3], ["Driver is told", 8.37, 3.3]].forEach(([t, x, w], i) =>
    s.addText(t, { x, y: 5.75, w, h: 0.5, fontSize: 20, bold: true, color: C.background1, align: "center", margin: 0, isTextBox: true, ...an(i + 2, "wipe") }));
}
{
  const s = add("SOLUTION", "The same four moments, warned in time", null,
    "The same four moments with our assistant. Motorcycle on right: the driver waits. Person ahead, with the distance: the car stops. Red light, stop: colour does not matter any more. The Urdu board is read out, then speed breaker with the distance. Reading Urdu boards is built; we still have to test it on a real road.");
  grid(s, [["side", "“Motorcycle on right”"], ["night", "“Person ahead, 21 m”"], ["light", "“Red light, stop”"], ["board", "Board read out, then “Speed breaker”"]], "ok", C.accent6);
}
{
  const s = add("SOLUTION", "Already working on real road video", "Our prototype: the AI marks every car, and the side screens light up only when something is near.",
    "This is not an animation. It is our own app running on a real road video. Next we test it in a real car on Pakistani roads.");
  s.addImage({ path: A("med/image-1-1.jpg"), x: 2.17, y: 1.46, w: 8.99, h: 5.056, altText: "Live view of our app with warnings", ...an(1, "fade") });
}
add("END", "Thank you", null, "Thank you. We are happy to show it live.");
section("Reference");
{
  const s = add("REFERENCE", "Sources", "This slide is hidden in the slide show.", "For questions about the numbers.");
  const src = [
    ["Sindh truck drivers' eyesight: ", "ProPakistani, 8 Jul 2025", "https://propakistani.pk/2025/07/08/4-in-10-sindh-truck-drivers-suffer-from-vision-problems/"],
    ["Blind man gets a licence: ", "Daily Pakistan, 12 Dec 2024", "https://en.dailypakistan.com.pk/12-Dec-2024/blind-man-in-islamabad-gets-driving-license-after-paying-rs30000-to-traffic-police"],
    ["Lahore medical tests: ", "ProPakistani, 16 Oct 2026", "https://propakistani.pk/?p=1100306"],
    ["Truck kills three bikers: ", "Dawn, 27 Jul 2026", "https://www.dawn.com/news/2018620"],
    ["Punjab 2025 deaths and motorcycles: ", "Express Tribune, 25 Dec 2025 (Rescue 1122 figures)", "https://tribune.com.pk/story/2583847/punjab-road-fatalities-up-19"],
        ["Colour-blind view: ", "Machado et al. 2009 colour model", null],
    ["Road photos for textures: ", "Speed Breaker and Rumbler Detection Dataset, CC BY 4.0", null],
  ];
  s.addText(src.flatMap(([a, b, u], i) => [{ text: a, options: { bold: true, color: C.background1 } }, { text: b, options: { color: C.background2, ...(u ? { hyperlink: { url: u } } : {}), breakLine: i < src.length - 1 } }]), { x: 0.6, y: 1.6, w: 12.13, h: 5.0, fontSize: 15, margin: 0, isTextBox: true, valign: "top", paraSpaceAfter: 6 });
}

(async () => { const out = process.argv[2]; await pres.writeFile({ fileName: out }); await applyTheme(out, THEME); console.log("written", out); })();
