const path = require("path");
const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = "MeriBaari - GHCI 27 Hackathon";

const NAVY = "0B1220", TEAL = "0F766E", AMBER = "F59E0B", BLUE = "2563EB", GREEN = "0D9488",
      INK = "0F172A", MUTE = "475569", LIGHT = "F8FAFC", WHITE = "FFFFFF", BORDER = "E2E8F0";
const HF = "Segoe UI", BF = "Segoe UI";
const GRAPHS = path.resolve(__dirname, "..", "results", "graphs");

function title(s, t, dark) {
  s.addText(t, { x: 0.65, y: 0.4, w: 12.0, h: 0.8, fontFace: HF, fontSize: 32, bold: true, color: dark ? WHITE : NAVY, margin: 0, isTextBox: true });
}
function light() { const s = pres.addSlide(); s.background = { color: LIGHT }; return s; }
function dark() { const s = pres.addSlide(); s.background = { color: NAVY }; return s; }
function card(s, x, y, w, h, head, body, accent) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, fill: { color: WHITE }, line: { color: BORDER, width: 1 }, rectRadius: 0.14 });
  s.addShape(pres.ShapeType.roundRect, { x: x + 0.25, y: y + 0.25, w: 0.14, h: 0.5, fill: { color: accent || TEAL }, rectRadius: 0.05 });
  s.addText(head, { x: x + 0.55, y: y + 0.22, w: w - 0.8, h: 0.55, fontFace: HF, fontSize: 19, bold: true, color: NAVY, margin: 0, valign: "middle", isTextBox: true });
  s.addText(body, { x: x + 0.28, y: y + 0.92, w: w - 0.56, h: h - 1.1, fontFace: BF, fontSize: 15.5, color: INK, margin: 0, valign: "top", isTextBox: true });
}
function kpi(s, x, y, w, h, val, lbl, sub, accent) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, fill: { color: WHITE }, line: { color: BORDER, width: 1 }, rectRadius: 0.12 });
  s.addText(val, { x: x + 0.2, y: y + 0.16, w: w - 0.4, h: 0.55, fontFace: HF, fontSize: 30, bold: true, color: accent || TEAL, margin: 0, isTextBox: true });
  s.addText(lbl, { x: x + 0.2, y: y + 0.72, w: w - 0.4, h: 0.3, fontFace: BF, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
  s.addText(sub, { x: x + 0.2, y: y + 1.0, w: w - 0.4, h: 0.3, fontFace: BF, fontSize: 11, color: MUTE, margin: 0, isTextBox: true });
}

// 1 Title
let s = dark();
s.addText("MeriBaari", { x: 0.8, y: 1.8, w: 11.5, h: 1.3, fontFace: HF, fontSize: 68, bold: true, color: AMBER, margin: 0, isTextBox: true });
s.addText("Give every student with speech differences the floor.", { x: 0.8, y: 3.25, w: 11.5, h: 0.85, fontFace: HF, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
s.addText("Personalised Whisper LoRA speech recognition + two-way Hold My Turn classroom coordination", { x: 0.8, y: 4.25, w: 11.5, h: 0.6, fontFace: BF, fontSize: 19, color: "CBD5E1", margin: 0, isTextBox: true });
s.addText("GHCI 27 Hackathon  |  Problem Statement 2: Accessible Learning", { x: 0.8, y: 6.5, w: 11.5, h: 0.4, fontFace: BF, fontSize: 14, color: "94A3B8", margin: 0, isTextBox: true });
s.addNotes("Open with the human story: a student knows the answer, classmates cannot understand her speech, and the lesson moves on.");

// 2 Problem
s = light(); title(s, "She knows the answer. The class moves on.");
card(s, 0.65, 1.55, 3.85, 4.9, "Not understood", "General speech recognition is trained on typical speech. For students with dysarthria (including cerebral palsy), generic Whisper averaged 97.2% WER across our 8 TORGO speakers.", AMBER);
card(s, 4.74, 1.55, 3.85, 4.9, "Hard to type", "Motor difficulties can make typing slow or exhausting, so spoken voice remains her most natural way to participate or ask a doubt.", BLUE);
card(s, 8.83, 1.55, 3.85, 4.9, "Not given time", "Even accurate recognition arrives late. By the time she speaks and checks a transcript, the teacher has already moved on.", TEAL);
s.addNotes("Difficulty being understood is not difficulty learning.");

// 3 Solution flow
s = light(); title(s, "How MeriBaari works in class");
const steps = [
  ["01  Hold My Turn", "One large tap alerts the teacher live. Teacher taps 'Hold turn' and the student sees 'Teacher is waiting!'"],
  ["02  Personal Voice", "Short recordings train a lightweight 0.40% LoRA adapter for that student on a laptop GPU."],
  ["03  Tap to Confirm", "Student sees numbered candidates plus what a general model heard. Nothing is sent until she taps."],
  ["04  Be Heard", "Her exact chosen words are read aloud to the class and logged cleanly for the teacher."]
];
steps.forEach((st, i) => {
  const x = 0.65 + i * 3.08;
  s.addShape(pres.ShapeType.roundRect, { x, y: 1.7, w: 2.9, h: 3.9, fill: { color: NAVY }, rectRadius: 0.14 });
  s.addText(st[0], { x: x + 0.22, y: 1.92, w: 2.46, h: 0.6, fontFace: HF, fontSize: 19, bold: true, color: AMBER, margin: 0, isTextBox: true });
  s.addText(st[1], { x: x + 0.22, y: 2.65, w: 2.46, h: 2.7, fontFace: BF, fontSize: 16, color: WHITE, margin: 0, valign: "top", isTextBox: true });
});
s.addText("Her words only: POST /api/confirm is the sole path storing any student answer. Zero AI completion or rewriting.", { x: 0.65, y: 6.0, w: 12.0, h: 0.6, fontFace: BF, fontSize: 16, italic: true, color: MUTE, margin: 0, isTextBox: true });

// 4 Hold My Turn
s = dark(); title(s, "Innovation: Two-Way Hold My Turn", true);
s.addText("Being understood is not enough if nobody waits.", { x: 0.65, y: 1.45, w: 12.0, h: 0.7, fontFace: HF, fontSize: 26, italic: true, color: AMBER, margin: 0, isTextBox: true });
s.addText([
  { text: "One large tap sends a live SSE alert to the teacher: \"Meera has something to say.\"", options: { bullet: true, breakLine: true } },
  { text: "Private to the teacher dashboard — never singles out the student on a public projector.", options: { bullet: true, breakLine: true } },
  { text: "Teacher clicks \"I am holding their turn\" → student screen turns emerald live via SSE so she can speak calmly.", options: { bullet: true, breakLine: true } },
  { text: "Built and verified end-to-end in Chromium (39 automated tests); classroom usefulness to be piloted with learners.", options: { bullet: true } }
], { x: 0.65, y: 2.45, w: 12.0, h: 3.5, fontFace: BF, fontSize: 20, color: WHITE, paraSpaceAfter: 14, margin: 0, valign: "top", isTextBox: true });
s.addText("Personalised ASR tools exist. MeriBaari pairs voice adaptation with real-time classroom pacing.", { x: 0.65, y: 6.2, w: 12.0, h: 0.6, fontFace: BF, fontSize: 15, color: "94A3B8", margin: 0, isTextBox: true });

// 5 Architecture
s = light(); title(s, "System architecture & school deployment");
function box(x, y, w, h, t, sub, c) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, fill: { color: c }, rectRadius: 0.12 });
  s.addText([{ text: t, options: { bold: true, fontSize: 16, breakLine: true } }, { text: sub, options: { fontSize: 12.5 } }],
    { x: x + 0.12, y: y + 0.1, w: w - 0.24, h: h - 0.2, fontFace: BF, color: c === AMBER ? NAVY : WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
box(0.65, 1.7, 3.0, 1.4, "Student Studio (/)", "Large 88px buttons, waveform,\ntwo-way SSE, High-Contrast mode", NAVY);
box(0.65, 4.1, 3.0, 1.4, "Teacher Portal (/teacher)", "Live turn alerts, KPIs, consent,\nCSV export, one-click Delete All", NAVY);
box(4.45, 2.75, 3.3, 1.9, "FastAPI + SQLite + ffmpeg", "/transcribe  /hold  /confirm\nTwo-way SSE  |  HMAC Cookies", TEAL);
box(8.55, 1.7, 4.1, 1.4, "Whisper + Per-Student LoRA", "whisper-base.en + 0.40% LoRA\nGeneral vs Personal comparison", "1E3A8A");
box(8.55, 4.1, 4.1, 1.4, "Reproducible Evaluation", "Prompt-grouped TORGO splits,\n52 adapters, 39 passing tests", "92400E");
[[3.65, 2.4, 4.45, 3.3, false], [3.65, 4.8, 4.45, 4.2, true], [7.75, 3.3, 8.55, 2.4, true], [7.75, 4.2, 8.55, 4.8, false]].forEach(a =>
  s.addShape(pres.ShapeType.line, { x: Math.min(a[0], a[2]), y: Math.min(a[1], a[3]), w: Math.abs(a[2] - a[0]), h: Math.abs(a[3] - a[1]), flipV: a[4], line: { color: MUTE, width: 2 } })
);
s.addText("Self-hostable via Docker (Render/VM ready). Student audio stays local on the school server; never sent to external LLMs.", { x: 0.65, y: 6.1, w: 12.0, h: 0.6, fontFace: BF, fontSize: 14.5, italic: true, color: MUTE, margin: 0, isTextBox: true });

// 6 Verified Benchmark Results (Main Chart Slide)
s = light(); title(s, "Verified TORGO Results: 8 Speakers, 52 LoRA Adapters");
kpi(s, 0.65, 1.32, 2.85, 1.4, "48.66%", "Macro WER (n = 75)", "Down from 97.19% (-49.9% rel.)", TEAL);
kpi(s, 3.7, 1.32, 2.85, 1.4, "32.39%", "Macro CER (n = 75)", "Down from 63.39% (-48.9% rel.)", TEAL);
kpi(s, 6.75, 1.32, 2.85, 1.4, "0.40%", "Trainable Params", "294,912 LoRA weights · 6 GB GPU", BLUE);
kpi(s, 9.8, 1.32, 2.85, 1.4, "44 / 52", "Adapters Improved", "8 / 8 improved at largest subset", AMBER);
s.addImage({ path: path.join(GRAPHS, "macro_wer_cer_curve.png"), x: 0.65, y: 2.9, w: 12.0, h: 4.15 });

// 7 Speaker Highlights & Honest Failure Analysis
s = light(); title(s, "Per-Speaker Gains & Honest Failure Cases");
const tblRows = [
  [
    { text: "Speaker", options: { bold: true, fill: { color: NAVY }, color: WHITE } },
    { text: "Test n", options: { bold: true, fill: { color: NAVY }, color: WHITE } },
    { text: "General WER", options: { bold: true, fill: { color: NAVY }, color: WHITE } },
    { text: "n=75 WER", options: { bold: true, fill: { color: NAVY }, color: WHITE } },
    { text: "Largest n WER", options: { bold: true, fill: { color: NAVY }, color: WHITE } },
    { text: "Key Observation", options: { bold: true, fill: { color: NAVY }, color: WHITE } }
  ],
  ["F01", "12", "94.74%", "47.37%", "47.37% (75)", "Cut in half in 50 clips (1.8 min audio)"],
  ["F03", "56", "55.88%", "59.80%", "49.02% (400)", "Needs >=100 clips; negative transfer <100"],
  ["F04", "25", "50.98%", "33.33%", "43.14% (150)", "31.37% at n=50; CER spike at n=100/150"],
  ["M01", "37", "271.43%", "70.00%", "67.14% (200)", "Massive gain (64.29% at n=150, -76% rel.)"],
  ["M02", "40", "89.55%", "55.22%", "47.76% (200)", "Steady gain with more recordings"],
  ["M03", "41", "8.53%", "8.53%", "7.75% (200)", "Strong baseline; n=10 degraded to 89.9%"],
  ["M04", "29", "97.14%", "74.29%", "64.29% (200)", "Consistent drop at larger sizes"],
  ["M05", "48", "109.23%", "40.77%", "33.85% (200)", "Strong gain even at 10 clips (56.2%)"]
];
s.addTable(tblRows, {
  x: 0.65, y: 1.4, w: 12.0, rowH: 0.42, fontFace: BF, fontSize: 12.5, color: INK,
  border: { type: "solid", color: BORDER, pt: 0.75 }, fill: { color: WHITE },
  colW: [1.05, 0.85, 1.5, 1.35, 1.75, 5.5]
});
s.addShape(pres.ShapeType.roundRect, { x: 0.65, y: 5.45, w: 12.0, h: 1.55, fill: { color: "FFFBEB" }, line: { color: AMBER, width: 1.2 }, rectRadius: 0.12 });
s.addText("Real Held-Out Transcripts (M05, unseen test) & Diagnosed Failure Cases:\n• \"The box contained three sweaters.\" → General: \"contains three few letters\" | Personalised: \"The box contained three sweaters.\" (0% WER)\n• \"I looked up and noticed two old men.\" → General: \"I licked up and looked at the old men.\" | Personalised: Exact match (0% WER)\n• Diagnosed F04 CER spike: 2 non-speech 'xxx' clips hit 130-token greedy repetition loops ('singsingsing...') → proves why Her Words Only confirmation is essential; M03 (n=10) proves why general-model fallback is essential.", {
  x: 0.82, y: 5.52, w: 11.66, h: 1.4, fontFace: BF, fontSize: 12.2, color: "78350F", margin: 0, valign: "middle", isTextBox: true
});

// 8 Responsible AI & Privacy
s = light(); title(s, "Responsible AI, Consent & Governance");
card(s, 0.65, 1.55, 3.85, 4.85, "Her words only", "The model never completes, corrects, or rewrites a student's answer. Only the candidate tapped by the student is ever spoken or saved.", TEAL);
card(s, 4.74, 1.55, 3.85, 4.85, "Consent & Erasure", "Guardian consent is strictly enforced before recording. One-click 'Delete all' wipes audio, DB rows, turns, and personal LoRA weights immediately.", BLUE);
card(s, 8.83, 1.55, 3.85, 4.85, "Learning aid, not therapy", "MeriBaari never diagnoses or labels speech disorders. Self-hosted Docker keeps student audio on school hardware — never sent to external LLMs.", AMBER);

// 9 Scale & Next Steps
s = light(); title(s, "Scale, Limitations & Real-World Roadmap");
s.addText([
  { text: "Methodological next steps: save per-utterance hypotheses (inspect F04 CER spike), gate adapter selection on validation WER/CER, and run multi-seed splits.", options: { bullet: true, breakLine: true } },
  { text: "Consented classroom pilot: partner with a special school or speech therapist to test Hold My Turn and real classroom noise.", options: { bullet: true, breakLine: true } },
  { text: "Indian English & Hindi dysarthric speech adaptation using multilingual Whisper + suitable consented datasets.", options: { bullet: true, breakLine: true } },
  { text: "Lightweight per-student LoRA adapters (~1.2 MB each) let one school GPU serve an entire institution.", options: { bullet: true } }
], { x: 0.65, y: 1.65, w: 12.0, h: 4.8, fontFace: BF, fontSize: 19.5, color: INK, paraSpaceAfter: 16, margin: 0, valign: "top", isTextBox: true });

// 10 Close
s = dark();
s.addText("When a student has something to say,\nthe classroom should wait, listen and understand.", { x: 0.8, y: 2.0, w: 11.7, h: 2.2, fontFace: HF, fontSize: 38, bold: true, color: WHITE, margin: 0, isTextBox: true });
s.addText("MeriBaari", { x: 0.8, y: 4.65, w: 11.7, h: 0.8, fontFace: HF, fontSize: 32, bold: true, color: AMBER, margin: 0, isTextBox: true });
s.addText("39 Passing Tests  |  8-Speaker TORGO Benchmark (-49.9% Rel. WER)  |  Docker & Render Ready", { x: 0.8, y: 5.7, w: 11.7, h: 0.5, fontFace: BF, fontSize: 16, color: "CBD5E1", margin: 0, isTextBox: true });

pres.writeFile({ fileName: path.join(__dirname, "MeriBaari_Deck.pptx") }).then(() => console.log("Written MeriBaari_Deck.pptx"));
