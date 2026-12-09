// Pitch for users: light design, no technical details. For drivers with weak side vision and night blindness.
// Pictures come from tools/pitch/pro (news cutouts) and pro/real (made by real_demo.py / real_signal.py).
// Run: NODE_PATH=<node_modules with pptxgenjs> SKILL_DIR=<pptx skill> node make_pitch_vision.js <out.pptx>; then animate.ps1.
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.SKILL_DIR + "/scripts/apply_theme.js");

const P = (...p) => path.join(__dirname, ...p);
const R = (n) => P("pro", "real", n);
const OUT = process.argv[2] || P("pitch_vision.pptx");
const THEME = {
  name: "Driving Assistant Light",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: { dk1: "0F172A", lt1: "FFFFFF", dk2: "475569", lt2: "F1F5F9", accent1: "EA580C", accent2: "DC2626", accent3: "16A34A", accent4: "0EA5E9", accent5: "94A3B8", accent6: "FACC15", hlink: "2563EB", folHlink: "64748B" },
};

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.title = "Driving Assistant";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;
  const an = (g, e) => ({ objectName: `anim:${g}:${e}` });
  const ph = (name, type, o) => ({ placeholder: { options: { name, type, margin: 0, align: "left", ...o }, text: "" } });
  const white = { color: C.background1 };
  const shadow = () => ({ type: "outer", color: "0F172A", opacity: 0.18, blur: 14, offset: 4, angle: 90 });

  pres.defineSlideMaster({ title: "COVER", background: white, objects: [
    { text: { text: "Final Year Project", options: { x: 0.8, y: 1.25, w: 5.6, h: 0.35, fontSize: 16, color: C.accent1, bold: true, margin: 0 } } },
    ph("title", "title", { x: 0.8, y: 1.65, w: 5.6, h: 1.9, fontSize: 54, bold: true, color: C.text1, valign: "middle" }),
    ph("body", "body", { x: 0.8, y: 3.75, w: 5.4, h: 1.2, fontSize: 22, color: C.text2, valign: "top" }),
    ph("team", "body", { x: 0.8, y: 5.6, w: 5.6, h: 0.4, fontSize: 16, color: C.text2, valign: "middle" }),
  ] });
  pres.defineSlideMaster({ title: "CONTENT", background: white, objects: [
    ph("title", "title", { x: 0.6, y: 0.4, w: 12.13, h: 0.85, fontSize: 36, bold: true, color: C.text1, valign: "middle" }),
  ], slideNumber: { x: 12.2, y: 7.0, w: 0.53, h: 0.3, fontSize: 10, color: C.accent5, align: "right" } });
  pres.defineSlideMaster({ title: "END", background: { color: C.text1 }, objects: [
    ph("title", "title", { x: 0.7, y: 2.6, w: 11.93, h: 1.3, fontSize: 60, bold: true, color: C.background1, valign: "middle", align: "center" }),
    ph("body", "body", { x: 0.7, y: 3.95, w: 11.93, h: 0.6, fontSize: 22, color: C.accent5, valign: "middle", align: "center" }),
  ] });

  let sec;
  const section = (t) => { sec = t; pres.addSection({ title: t }); };
  const slide = (title) => { const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec }); s.addText(title, { placeholder: "title" }); return s; };
  const label = (s, x, y, w, text, o, size = 18, color = C.text1) => s.addText(text, { x, y, w, h: 0.4, fontSize: size, bold: true, color, margin: 0, valign: "middle", isTextBox: true, ...o });
  const line = (s, x, y, w, text, o, h = 0.4) => s.addText(text, { x, y, w, h, fontSize: 15, color: C.text2, margin: 0, valign: "top", isTextBox: true, ...o });

  // 1. Cover: text left, the app at work on the right half
  section("Introduction");
  {
    const s = pres.addSlide({ masterName: "COVER", sectionTitle: sec });
    s.addText("Driving\nAssistant", { placeholder: "title" });
    s.addText("Safer driving for people with weak side vision and night blindness", { placeholder: "body" });
    s.addText("Alishba  ·  Zain  ·  Bilawal  ·  Bilal", { placeholder: "team" });
    s.addImage({ path: R("car.gif"), x: 6.73, y: 2.06, w: 6.0, h: 3.375, shadow: shadow(), altText: "The app marking cars on a street", ...an(1, "fade") });
    s.addNotes("Good morning. Our project is a driving assistant for people who do not see well while driving: people with weak side vision and people with night blindness. It watches the road with them and warns them in time.");
  }

  // 2. News
  section("The problem");
  {
    const s = slide("Poor vision causes crashes");
    s.addImage({ path: P("pro", "news_abc.jpg"), x: 0.6, y: 1.5, w: 3.55, h: 4.81, altText: "News: a driver with weak side vision hit and killed a cyclist", shadow: shadow(), ...an(1, "fade") });
    label(s, 4.45, 1.55, 2.4, "Australia, 2023", an(1, "fade"), 18, C.accent1);
    line(s, 4.45, 2.0, 2.4, "A driver who could not see the left side of the road hit and killed a cyclist.", an(1, "fade"), 1.6);
    s.addImage({ path: P("pro", "news_lahore.jpg"), x: 7.15, y: 1.5, w: 5.58, h: 4.02, altText: "News: Lahore proposes night blindness tests for drivers", shadow: shadow(), ...an(2, "fade") });
    label(s, 7.15, 5.7, 5.58, "Lahore, 2026", an(2, "fade"), 18, C.accent1);
    line(s, 7.15, 6.12, 5.58, "Traffic police: difficulty seeing at night increases the risk of accidents.", an(2, "fade"));
    s.addNotes("In Australia, a driver who could not see the left side of the road hit and killed a cyclist. Here in Lahore, the traffic police have proposed night blindness tests, because drivers who cannot see well at night are more likely to crash.");
  }

  // 3. What they see
  {
    const s = slide("When the road disappears");
    const v = [["sim_side.jpg", "Weak side vision", "The car on the left is simply not there."], ["sim_night.jpg", "Night blindness", "Cars and people fade into the dark."]];
    for (let i = 0; i < 2; i++) {
      const x = i ? 6.83 : 0.6, o = an(i + 1, "fade");
      s.addImage({ path: R(v[i][0]), x, y: 1.5, w: 5.9, h: 3.32, altText: v[i][1] + " (illustration)", shadow: shadow(), ...o });
      label(s, x, 5.05, 5.9, v[i][1], o, 20);
      line(s, x, 5.48, 5.9, v[i][2], o);
    }
    s.addText("Illustration", { x: 0.6, y: 6.6, w: 3, h: 0.3, fontSize: 11, italic: true, color: C.accent5, margin: 0, isTextBox: true });
    s.addNotes("This is how the same street looks to these drivers. With weak side vision, only the centre is visible, and the car on the left is simply not there. With night blindness, cars and people fade into the dark.");
  }

  // 4. What the app warns about
  section("Our solution");
  {
    const s = slide("Our app warns you about");
    const t = [["car.gif", "Cars close to you"], ["person.gif", "People"], ["st_signal.jpg", "Traffic lights"], ["board.gif", "Sign boards"], ["st_pothole.jpg", "Potholes"], ["st_breaker.jpg", "Speed breakers"]];
    for (let i = 0; i < 6; i++) {
      const x = 0.6 + (i % 3) * 4.115, y = i < 3 ? 1.45 : 4.2, o = an(i + 1, "zoom");
      s.addImage({ path: R(t[i][0]), x, y, w: 3.9, h: 2.19, altText: t[i][1], shadow: shadow(), ...o });
      label(s, x, y + 2.25, 3.9, t[i][1], o);
    }
    s.addNotes("The app warns you about cars close to you, people, traffic lights, sign boards, potholes and speed breakers. These are pictures of our app at work.");
  }

  // 5. Before / after
  {
    const s = slide("It sees what you miss");
    s.addImage({ path: R("sim_side.jpg"), x: 0.6, y: 1.5, w: 5.9, h: 3.32, altText: "What a driver with weak side vision sees", shadow: shadow(), ...an(1, "fade") });
    label(s, 0.6, 5.0, 5.9, "What you see", an(1, "fade"), 20, C.text2);
    s.addImage({ path: R("car.jpg"), x: 6.83, y: 1.5, w: 5.9, h: 3.32, altText: "What the app sees: every car marked", shadow: shadow(), ...an(2, "fade") });
    label(s, 6.83, 5.0, 5.9, "What the app sees", an(2, "fade"), 20, C.accent3);
    s.addText("And it tells you: “Car on the left”", { x: 0.6, y: 5.8, w: 12.13, h: 0.6, fontSize: 26, bold: true, color: C.accent1, align: "center", margin: 0, isTextBox: true, ...an(3, "fade") });
    s.addNotes("Same street, same moment. On the left is what the driver sees. On the right is what our app sees: every car. And it says it out loud: 'Car on the left'.");
  }

  // 6. Benefits with the app screen
  {
    const s = slide("Made for the driver");
    s.addImage({ path: P("anim", "med", "image-1-1.jpg"), x: 0.6, y: 1.5, w: 7.6, h: 4.275, altText: "The app screen", shadow: shadow(), ...an(1, "fade") });
    const b = [["Watches all around the car", "Front, back, left and right"], ["Speaks every warning", "Your eyes stay on the road"], ["Reads sign boards aloud", "In English and Urdu"], ["Works day and night", "Even on dark roads"]];
    for (let i = 0; i < 4; i++) {
      const y = 1.5 + i * 1.1, o = an(2 + i, "fade");
      s.addShape(pres.shapes.OVAL, { x: 8.65, y: y + 0.12, w: 0.22, h: 0.22, fill: { color: C.accent1 }, line: { color: C.accent1 }, ...o });
      label(s, 9.05, y, 3.7, b[i][0], o, 19);
      line(s, 9.05, y + 0.42, 3.7, b[i][1], o);
    }
    s.addNotes("It is made for the driver. It watches all around the car, it speaks every warning so your eyes stay on the road, it reads sign boards aloud in English and Urdu, and it works day and night.");
  }

  // 7. End
  section("Close");
  {
    const s = pres.addSlide({ masterName: "END", sectionTitle: sec });
    s.addText("Thank you", { placeholder: "title" });
    s.addText("Safer roads for every driver", { placeholder: "body" });
    s.addNotes("Thank you. We are happy to take questions.");
  }

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
