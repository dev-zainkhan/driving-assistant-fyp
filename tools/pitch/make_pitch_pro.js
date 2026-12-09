// Professional pitch for drivers with peripheral vision loss and night blindness: real news, simulated views, real detections (real_demo.py).
// Run: NODE_PATH=<node_modules with pptxgenjs, react-icons, sharp> SKILL_DIR=<pptx skill> node make_pitch_pro.js <out.pptx>
// Then animate.ps1 adds the PowerPoint animations from each shape's objectName "anim:<group>:<effect>".
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require(process.env.SKILL_DIR + "/scripts/apply_theme.js");

const P = (...p) => path.join(__dirname, ...p);
const GIF = (n) => P("anim3", "gif", n + ".gif");
const OUT = process.argv[2] || P("pitch_pro.pptx");

const HEX = { bg: "0B1220", card: "1A2436", muted: "CBD5E1", amber: "F59E0B", red: "EF4444", green: "22C55E", sky: "38BDF8", slate: "8A9BB3" };
const THEME = {
  name: "Driving Assistant",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: { dk1: HEX.bg, lt1: "FFFFFF", dk2: HEX.card, lt2: HEX.muted, accent1: HEX.amber, accent2: HEX.red, accent3: HEX.green, accent4: HEX.sky, accent5: HEX.slate, accent6: "FACC15", hlink: "93C5FD", folHlink: "94A3B8" },
};

async function icon(name, color, size = 256) {
  const svg = renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: String(size) }));
  const png = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + png.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
  pres.title = "Driving Assistant";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const an = (g, e) => ({ objectName: `anim:${g}:${e}` });
  const ph = (name, type, o) => ({ placeholder: { options: { name, type, margin: 0, align: "left", ...o }, text: "" } });
  const bg = { color: C.text1 };

  pres.defineSlideMaster({ title: "COVER", background: bg, objects: [
    { text: { text: "FINAL YEAR PROJECT", options: { x: 0.8, y: 1.55, w: 6, h: 0.35, fontSize: 14, bold: true, charSpacing: 3, color: C.accent1, margin: 0 } } },
    ph("title", "title", { x: 0.8, y: 2.0, w: 7.4, h: 1.2, fontSize: 54, bold: true, color: C.background1, valign: "middle" }),
    ph("body", "body", { x: 0.8, y: 3.3, w: 6.9, h: 1.1, fontSize: 22, color: C.background2, valign: "top" }),
    ph("team", "body", { x: 0.8, y: 5.55, w: 7.0, h: 0.45, fontSize: 16, color: C.background2, valign: "middle" }),
  ] });
  const content = (title, kicker, color) => pres.defineSlideMaster({ title, background: bg, objects: [
    { text: { text: kicker, options: { x: 0.6, y: 0.35, w: 6, h: 0.3, fontSize: 13, bold: true, charSpacing: 3, color, margin: 0 } } },
    ph("title", "title", { x: 0.6, y: 0.65, w: 12.13, h: 0.7, fontSize: 34, bold: true, color: C.background1, valign: "middle" }),
  ], slideNumber: { x: 12.2, y: 7.0, w: 0.53, h: 0.3, fontSize: 10, color: C.accent5, align: "right" } });
  content("PROBLEM", "THE PROBLEM", C.accent2);
  content("SOLUTION", "OUR SOLUTION", C.accent3);
  pres.defineSlideMaster({ title: "END", background: bg, objects: [
    ph("title", "title", { x: 0.7, y: 2.6, w: 11.93, h: 1.3, fontSize: 60, bold: true, color: C.background1, valign: "middle", align: "center" }),
    ph("body", "body", { x: 0.7, y: 3.95, w: 11.93, h: 0.6, fontSize: 22, color: C.background2, valign: "middle", align: "center" }),
  ] });

  let sec;
  const section = (t) => { sec = t; pres.addSection({ title: t }); };
  const slide = (m, title) => { const s = pres.addSlide({ masterName: m, sectionTitle: sec }); s.addText(title, { placeholder: "title" }); return s; };
  const card = (s, x, y, w, h, o = {}) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: C.text2 }, line: { color: C.text2 }, ...o });
  const circleIcon = async (s, x, y, d, name, color, o) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color, transparency: 80 }, line: { color, width: 1.25 }, ...o });
    const k = d * 0.5;
    s.addImage({ data: await icon(name, HEX[color === C.accent2 ? "red" : color === C.accent3 ? "green" : color === C.accent1 ? "amber" : "sky"]), x: x + (d - k) / 2, y: y + (d - k) / 2, w: k, h: k, altText: "", ...o });
  };

  const R = (n) => P("pro", "real", n);
  const shadow = () => ({ type: "outer", color: "000000", opacity: 0.45, blur: 10, offset: 3, angle: 90 });
  const tag = (s, x, y, text, color, o, w = 1.6) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.36, rectRadius: 0.08, fill: { color, transparency: 10 }, line: { color }, ...o });
    s.addText(text, { x, y, w, h: 0.36, fontSize: 14, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, isTextBox: true, ...o });
  };
  const caption = (s, x, y, w, head, line, o) => s.addText([
    { text: head, options: { fontSize: 18, bold: true, color: C.background1, breakLine: !!line } },
    ...(line ? [{ text: line, options: { fontSize: 14, color: C.background2 } }] : []),
  ], { x, y, w, h: line ? 0.75 : 0.4, margin: 0, valign: "top", isTextBox: true, ...o });

  // 1. Cover
  section("Introduction");
  {
    const s = pres.addSlide({ masterName: "COVER", sectionTitle: sec });
    s.addText("Driving Assistant", { placeholder: "title" });
    s.addText("An AI co-driver for people with peripheral vision loss and night blindness", { placeholder: "body" });
    s.addText("Alishba  ·  Zain  ·  Bilawal  ·  Bilal", { placeholder: "team" });
    s.addImage({ path: R("car.gif"), x: 7.55, y: 2.0, w: 5.2, h: 2.925, altText: "Our app marking cars on a real street", shadow: shadow(), ...an(1, "fade") });
    s.addNotes("Good morning. Our project is a driving assistant for people who cannot see well while driving: drivers with peripheral (side) vision loss and drivers with night blindness. It watches the road and warns them in time.");
  }

  // 2. Real news
  section("The problem");
  {
    const s = slide("PROBLEM", "Real cases, real risk");
    s.addImage({ path: P("pro", "news_abc.jpg"), x: 0.6, y: 1.55, w: 3.6, h: 4.88, altText: "ABC News: cyclist killed by a driver who had lost his side vision", shadow: shadow(), ...an(1, "fade") });
    caption(s, 4.45, 1.6, 2.4, "Peripheral vision loss", "ABC News · Apr 2023", an(1, "fade"));
    s.addText("A driver who could not see the left side of the road hit and killed a cyclist.", { x: 4.45, y: 2.45, w: 2.4, h: 1.8, fontSize: 15, color: C.background2, margin: 0, valign: "top", isTextBox: true, ...an(1, "fade") });
    s.addImage({ path: P("pro", "news_lahore.jpg"), x: 7.15, y: 1.55, w: 5.58, h: 4.02, altText: "Lahore proposes night blindness tests for drivers", shadow: shadow(), ...an(2, "fade") });
    caption(s, 7.15, 5.75, 5.58, "Night blindness", "Lahore traffic police, Oct 2026: difficulty seeing at night increases accident risk", an(2, "fade"));
    s.addNotes("Two real reports. First, ABC News, April 2023: a driver who had lost the vision on his left side did not see a cyclist and killed him. Second, Lahore, October 2026: the Chief Traffic Officer proposed night blindness tests for drivers, because difficulty seeing at night increases the risk of accidents. These are exactly the drivers our app is built for.");
  }

  // 3. What they see (simulated)
  {
    const s = slide("PROBLEM", "What these drivers see");
    const views = [["sim_side.jpg", "Peripheral vision loss", "The car on the left is not seen"], ["sim_night.jpg", "Night blindness", "Cars and people fade into the dark"]];
    for (let i = 0; i < 2; i++) {
      const x = i ? 6.83 : 0.6, o = an(i + 1, "fade");
      s.addImage({ path: R(views[i][0]), x, y: 1.6, w: 5.9, h: 3.32, altText: views[i][1] + " (simulated)", ...o });
      tag(s, x + 0.15, 1.75, "Simulated view", C.accent5, o, 1.75);
      caption(s, x, 5.15, 5.9, views[i][1], views[i][2], o);
    }
    s.addNotes("This is a simulation on a real street. On the left, a driver with peripheral vision loss sees only the centre: the car on the left side is simply not there for them. On the right, a driver with night blindness: cars and people fade into the dark.");
  }

  // 4. What the app warns about
  section("Our solution");
  {
    const s = slide("SOLUTION", "Our app watches the road and warns the driver");
    const items = [["FaCar", "Approaching vehicles"], ["FaWalking", "People"], ["FaTrafficLight", "Traffic signals"], ["FaSign", "Sign boards"], ["FaExclamationTriangle", "Potholes and speed breakers"]];
    const w = 2.25, gap = 0.22;
    for (let i = 0; i < 5; i++) {
      const x = 0.6 + i * (w + gap), o = an(i + 1, "zoom");
      card(s, x, 1.85, w, 2.6, o);
      await circleIcon(s, x + (w - 1.1) / 2, 2.2, 1.1, items[i][0], C.accent3, o);
      s.addText(items[i][1], { x: x + 0.15, y: 3.5, w: w - 0.3, h: 0.75, fontSize: 17, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, isTextBox: true, ...o });
    }
    const facts = [["FaVolumeUp", "Voice warning", "Spoken, so the driver keeps eyes on the road"], ["FaMoon", "Day and night", "Night vision brightens dark video first"]];
    for (let i = 0; i < 2; i++) {
      const x = i ? 6.83 : 0.6, o = an(6 + i, "fade");
      await circleIcon(s, x, 4.95, 0.8, facts[i][0], C.accent1, o);
      caption(s, x + 1.05, 4.95, 4.8, facts[i][1], facts[i][2], o);
    }
    s.addNotes("Our app watches for five things: approaching vehicles, people, traffic signals, sign boards, and potholes and speed breakers. The warning is spoken, so the driver does not have to look away from the road, and it works at night because a night-vision step brightens the video first.");
  }

  // 5. How it works
  {
    const s = slide("SOLUTION", "How it works");
    const steps = [["FaMobileAlt", "4 phone cameras", "Front, back, left and right"], ["FaServer", "AI server", "Finds and reads every object"], ["FaBell", "Warning", "Voice and screen, in time"]];
    for (let i = 0; i < 3; i++) {
      const x = 0.6 + i * 4.3, o = an(1 + i * 2, "fade");
      card(s, x, 2.0, 3.53, 3.2, o);
      await circleIcon(s, x + (3.53 - 1.3) / 2, 2.4, 1.3, steps[i][0], C.accent3, o);
      s.addText(steps[i][1], { x: x + 0.2, y: 3.9, w: 3.13, h: 0.5, fontSize: 22, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, isTextBox: true, ...o });
      s.addText(steps[i][2], { x: x + 0.2, y: 4.45, w: 3.13, h: 0.45, fontSize: 15, color: C.background2, align: "center", valign: "middle", margin: 0, isTextBox: true, ...o });
      if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 3.68, y: 3.35, w: 0.47, h: 0.5, fill: { color: C.accent3 }, line: { color: C.accent3 }, ...an(2 + i * 2, "wipe") });
    }
    s.addText("No special hardware: ordinary phones and one laptop.", { x: 0.6, y: 5.75, w: 12.13, h: 0.45, fontSize: 16, color: C.accent5, align: "center", margin: 0, isTextBox: true, ...an(6, "fade") });
    s.addNotes("Four ordinary phones act as cameras around the car. They send live video to our AI server, which finds and reads every object. When something is dangerous, the driver gets a voice and screen warning in time. No special hardware is needed.");
  }

  // 6. Same street: driver vs app
  {
    const s = slide("SOLUTION", "What the driver misses, our app sees");
    s.addImage({ path: R("sim_side.jpg"), x: 0.6, y: 1.6, w: 5.9, h: 3.32, altText: "Simulated peripheral vision loss", ...an(1, "fade") });
    tag(s, 0.75, 1.75, "Driver", C.accent2, an(1, "fade"), 1.1);
    caption(s, 0.6, 5.15, 5.9, "Without our app", "The car on the left is outside the driver's view", an(1, "fade"));
    s.addShape(pres.shapes.RIGHT_ARROW, { x: 6.45, y: 3.05, w: 0.45, h: 0.45, fill: { color: C.accent5 }, line: { color: C.accent5 }, ...an(2, "wipe") });
    s.addImage({ path: R("car.jpg"), x: 6.83, y: 1.6, w: 5.9, h: 3.32, altText: "Our app marking cars and warning car on the left", ...an(3, "fade") });
    tag(s, 6.98, 1.75, "Our app", C.accent3, an(3, "fade"), 1.3);
    caption(s, 6.83, 5.15, 5.9, "With our app", "Every car is marked and the driver hears \"Car on the left\"", an(3, "fade"));
    s.addNotes("The same real street. On the left, what the driver with side vision loss sees. On the right, what our app sees on that video: every car is marked, and the driver hears 'Car on the left'. This is our real model running on real road video, not an animation.");
  }

  // 7. Real detections grid
  {
    const s = slide("SOLUTION", "Tested on real roads and real photos");
    const clips = [["person.gif", "Person beside the car"], ["signal.gif", "Traffic signal colour"], ["board.gif", "Sign board read aloud"], ["hazard.gif", "Potholes, speed breakers"]];
    for (let i = 0; i < 4; i++) {
      const x = i % 2 ? 6.82 : 1.92, y = i < 2 ? 1.5 : 4.25, o = an(i + 1, "fade");
      s.addImage({ path: R(clips[i][0]), x: x - (i % 2 ? 0 : 0), y, w: 4.6, h: 2.59, altText: clips[i][1], ...o });
      s.addText(clips[i][1], { x: x, y: y + 2.59 - 0.42, w: 4.6, h: 0.42, fontSize: 15, bold: true, color: C.background1, fill: { color: "000000", transparency: 35 }, margin: [0, 8, 0, 8], valign: "middle", isTextBox: true, ...o });
    }
    s.addNotes("More results from our own models on real video and real photos: a person beside the car, the colour of a traffic signal, a sign board read and spoken, and potholes and speed breakers, each with a warning.");
  }

  // 8. Prototype
  {
    const s = slide("SOLUTION", "Working prototype");
    s.addImage({ path: P("anim", "med", "image-1-1.jpg"), x: 0.6, y: 1.55, w: 8.0, h: 4.5, altText: "Live view of our app with warnings", shadow: shadow(), ...an(1, "fade") });
    const facts = [["FaVideo", "4 live cameras", "All sides on one screen"], ["FaVolumeUp", "Voice warnings", "Eyes stay on the road"], ["FaLanguage", "English and Urdu", "Sign boards read aloud"], ["FaMobileAlt", "Web and mobile", "Runs on phones and laptops"]];
    for (let i = 0; i < 4; i++) {
      const y = 1.55 + i * 1.17, o = an(2 + i, "fade");
      await circleIcon(s, 9.0, y + 0.1, 0.75, facts[i][0], C.accent3, o);
      s.addText(facts[i][1], { x: 9.95, y: y + 0.05, w: 2.8, h: 0.42, fontSize: 18, bold: true, color: C.background1, margin: 0, valign: "middle", isTextBox: true, ...o });
      s.addText(facts[i][2], { x: 9.95, y: y + 0.47, w: 2.8, h: 0.42, fontSize: 14, color: C.background2, margin: 0, valign: "top", isTextBox: true, ...o });
    }
    s.addNotes("This is our working prototype. One screen shows all four cameras; each side lights up only when there is a warning. Warnings are spoken, sign boards are read in English and Urdu, and it runs on the web and on mobile.");
  }

  // 9. End
  section("Close");
  {
    const s = pres.addSlide({ masterName: "END", sectionTitle: sec });
    s.addText("Thank you", { placeholder: "title" });
    s.addText("Helping every driver see the road", { placeholder: "body" });
    s.addNotes("Thank you. We are happy to take questions.");
  }

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
