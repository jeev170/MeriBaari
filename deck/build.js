const path = require("path");
const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = "MeriBaari - GHCI 27 Hackathon (Round 2)";

const NAVY = "0B1220", TEAL = "0F766E", AMBER = "F59E0B", BLUE = "2563EB",
      INK = "0F172A", MUTE = "475569", LIGHT = "F8FAFC", WHITE = "FFFFFF", BORDER = "E2E8F0";
const HF = "Segoe UI", BF = "Segoe UI";
const GRAPHS = path.resolve(__dirname, "..", "results", "graphs");
const SHOTS = path.resolve(__dirname, "screenshots");

function title(s, t, dark) {
  s.addText(t, { x: 0.65, y: 0.38, w: 12.0, h: 0.78, fontFace: HF, fontSize: 31, bold: true, color: dark ? WHITE : NAVY, margin: 0, isTextBox: true });
}
function light() { const s = pres.addSlide(); s.background = { color: LIGHT }; return s; }
function dark() { const s = pres.addSlide(); s.background = { color: NAVY }; return s; }
function card(s, x, y, w, h, head, body, accent) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, fill: { color: WHITE }, line: { color: BORDER, width: 1 }, rectRadius: 0.14 });
  s.addShape(pres.ShapeType.roundRect, { x: x + 0.24, y: y + 0.24, w: 0.14, h: 0.48, fill: { color: accent || TEAL }, rectRadius: 0.05 });
  s.addText(head, { x: x + 0.52, y: y + 0.2, w: w - 0.76, h: 0.54, fontFace: HF, fontSize: 18.5, bold: true, color: NAVY, margin: 0, valign: "middle", isTextBox: true });
  s.addText(body, { x: x + 0.26, y: y + 0.88, w: w - 0.52, h: h - 1.05, fontFace: BF, fontSize: 15, color: INK, margin: 0, valign: "top", isTextBox: true });
}
function kpi(s, x, y, w, h, val, lbl, sub, accent) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, fill: { color: WHITE }, line: { color: BORDER, width: 1 }, rectRadius: 0.12 });
  s.addText(val, { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: 0.55, fontFace: HF, fontSize: 29, bold: true, color: accent || TEAL, margin: 0, isTextBox: true });
  s.addText(lbl, { x: x + 0.2, y: y + 0.7, w: w - 0.4, h: 0.3, fontFace: BF, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
  s.addText(sub, { x: x + 0.2, y: y + 0.98, w: w - 0.4, h: 0.3, fontFace: BF, fontSize: 11, color: MUTE, margin: 0, isTextBox: true });
}

// 1 Title
let s = dark();
s.addText("MeriBaari", { x: 0.8, y: 1.75, w: 11.5, h: 1.3, fontFace: HF, fontSize: 68, bold: true, color: AMBER, margin: 0, isTextBox: true });
s.addText("Give every student with speech differences the floor.", { x: 0.8, y: 3.2, w: 11.5, h: 0.85, fontFace: HF, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
s.addText("Personalised Whisper LoRA speech recognition + two-way Hold My Turn classroom coordination", { x: 0.8, y: 4.2, w: 11.5, h: 0.6, fontFace: BF, fontSize: 19, color: "CBD5E1", margin: 0, isTextBox: true });
s.addText("GHCI 27 Hackathon (Round 2)  |  Problem Statement 2: Accessible Learning", { x: 0.8, y: 6.45, w: 11.5, h: 0.4, fontFace: BF, fontSize: 14, color: "94A3B8", margin: 0, isTextBox: true });
s.addNotes("Open with the human classroom story: a student knows the answer, classmates cannot understand her speech, and the lesson moves on.");

// 2 Why Dysarthria? (Human Context & Who Is Ignored)
s = light(); title(s, "Why Dysarthria? Bright Minds Silently Left Out");
s.addShape(pres.ShapeType.roundRect, { x: 0.65, y: 1.32, w: 12.03, h: 0.86, fill: { color: NAVY }, rectRadius: 0.12 });
s.addText("Difficulty speaking is NOT difficulty thinking — yet students with dysarthria are routinely unheard, misunderstood, and skipped in class.", {
  x: 0.9, y: 1.4, w: 11.53, h: 0.7, fontFace: HF, fontSize: 16.8, bold: true, color: AMBER, valign: "middle", margin: 0, isTextBox: true
});
card(s, 0.65, 2.42, 5.85, 4.45, "Who Are Dysarthric Learners?",
  "• Dysarthria is a speech-motor impairment (commonly linked to cerebral palsy or neuromuscular conditions) — cognition and curiosity are fully intact.\n\n" +
  "• Speech may be slower, slurred, breathy, or acoustically unique to each individual, so no one-size-fits-all voice model fits everyone.\n\n" +
  "• Because fine-motor control is often affected too, typing fast on a keyboard is tiring — spoken voice remains their most natural channel.",
  TEAL);
card(s, 6.8, 2.42, 5.88, 4.45, "How They Are Ignored & Affected",
  "• Ignored by mainstream AI: Speech tools are trained on typical voices and break down on atypical speech (97.19% baseline Whisper WER on TORGO).\n\n" +
  "• Skipped by classroom pacing: Oral Q&A moves in 3–5 seconds; when a learner needs 15–30 seconds to speak, the class unintentionally moves on.\n\n" +
  "• The hidden cost: Learned silence, social isolation, and unfair grading where participation reflects speech speed instead of actual knowledge.",
  AMBER);
s.addNotes("Explain clearly why we chose dysarthric learners: intact intelligence, overlooked by both typical-speech AI and fast-paced oral classrooms, leading to learned silence.");

// 3 Problem Breakdown
s = light(); title(s, "The Classroom Breakdown: She Knows the Answer. Class Moves On.");
card(s, 0.65, 1.5, 3.85, 5.0, "Not understood", "General speech tools are trained on typical speech. For students with dysarthria (including cerebral palsy), generic Whisper-base.en averaged 97.19% WER across our 8 TORGO speakers.", AMBER);
card(s, 4.74, 1.5, 3.85, 5.0, "Hard to type", "Motor impairments often make typing slow or exhausting, and generic AAC symbol boards strip away a learner's own spontaneous words.", BLUE);
card(s, 8.83, 1.5, 3.85, 5.0, "Not given time", "Even accurate recognition arrives late. By the time she speaks and checks a transcript, the teacher has already moved to the next topic.", TEAL);
s.addNotes("Difficulty being understood is not difficulty learning.");

// 3 Solution Overview & Key Features
s = light(); title(s, "Solution Overview: How MeriBaari works in class");
const steps = [
  ["01  Hold My Turn", "One large tap alerts the teacher live. Teacher taps 'Hold turn' and the student sees 'Teacher is waiting!'"],
  ["02  Personal Voice", "Short recordings train a lightweight 0.40% LoRA adapter for that student on a 6 GB laptop GPU."],
  ["03  Tap to Confirm", "Student sees numbered candidates plus what a general model heard. Nothing is sent until she taps."],
  ["04  Be Heard", "Her exact chosen words are read aloud to the class and logged cleanly for the teacher."]
];
steps.forEach((st, i) => {
  const x = 0.65 + i * 3.08;
  s.addShape(pres.ShapeType.roundRect, { x, y: 1.65, w: 2.9, h: 3.95, fill: { color: NAVY }, rectRadius: 0.14 });
  s.addText(st[0], { x: x + 0.22, y: 1.88, w: 2.46, h: 0.6, fontFace: HF, fontSize: 19, bold: true, color: AMBER, margin: 0, isTextBox: true });
  s.addText(st[1], { x: x + 0.22, y: 2.6, w: 2.46, h: 2.8, fontFace: BF, fontSize: 15.8, color: WHITE, margin: 0, valign: "top", isTextBox: true });
});
s.addText("Her words only: POST /api/confirm is the sole path storing any student answer. Zero AI completion or rewriting.", { x: 0.65, y: 6.0, w: 12.0, h: 0.6, fontFace: BF, fontSize: 16, italic: true, color: MUTE, margin: 0, isTextBox: true });

// 4 Innovation: Hold My Turn
s = dark(); title(s, "Innovation: Two-Way Live Hold My Turn", true);
s.addText("Being understood is not enough if nobody waits.", { x: 0.65, y: 1.42, w: 12.0, h: 0.7, fontFace: HF, fontSize: 26, italic: true, color: AMBER, margin: 0, isTextBox: true });
s.addText([
  { text: "One large 88px tap sends a live SSE alert to the teacher: \"Asha has something to say.\"", options: { bullet: true, breakLine: true } },
  { text: "Private to the teacher dashboard — never singles out the student on a public projector.", options: { bullet: true, breakLine: true } },
  { text: "Teacher clicks \"I am holding their turn\" → student screen turns emerald live via SSE so she can speak calmly.", options: { bullet: true, breakLine: true } },
  { text: "1-click /demo side-by-side sandbox lets judges experience the live two-way loop in 15 seconds.", options: { bullet: true } }
], { x: 0.65, y: 2.4, w: 12.0, h: 3.6, fontFace: BF, fontSize: 19.5, color: WHITE, paraSpaceAfter: 14, margin: 0, valign: "top", isTextBox: true });
s.addText("Personalised ASR tools exist. MeriBaari pairs voice adaptation with real-time classroom pacing and dignity.", { x: 0.65, y: 6.25, w: 12.0, h: 0.55, fontFace: BF, fontSize: 15, color: "94A3B8", margin: 0, isTextBox: true });

// 5 Working Prototype Showcase (Real UI Screenshots)
s = light(); title(s, "Working Prototype: School-Ready Accessible UI");
const shotMeta = [
  { file: "landing.png", x: 0.65, label: "School Landing & 1-Click Demo (/)" },
  { file: "student_class.png", x: 4.74, label: "Student Studio — 88px Controls & Waveform" },
  { file: "teacher_portal.png", x: 8.83, label: "Teacher Command Center (/teacher)" }
];
shotMeta.forEach((m) => {
  s.addShape(pres.ShapeType.roundRect, { x: m.x, y: 1.45, w: 3.85, h: 3.35, fill: { color: WHITE }, line: { color: BORDER, width: 1.2 }, rectRadius: 0.12 });
  s.addImage({ path: path.join(SHOTS, m.file), x: m.x + 0.1, y: m.y || 1.55, w: 3.65, h: 2.55 });
  s.addText(m.label, { x: m.x + 0.1, y: 4.2, w: 3.65, h: 0.5, fontFace: BF, fontSize: 12.5, bold: true, color: NAVY, align: "center", valign: "middle", margin: 0, isTextBox: true });
});
s.addShape(pres.ShapeType.roundRect, { x: 0.65, y: 5.1, w: 12.03, h: 1.65, fill: { color: WHITE }, line: { color: BORDER, width: 1 }, rectRadius: 0.12 });
s.addText("Human-Centered Accessibility Verified in Chromium (375px Mobile, 200% Zoom, Keyboard-Only):\n• 88px primary student touch targets, 4px high-contrast focus rings, aria-live announcements, and 1-click High-Contrast Dark Mode.\n• Accessible in-app Pass & Delete modals (zero browser alert/confirm popups), quick-speak AAC phrase tiles, and 46 passing automated tests.", {
  x: 0.9, y: 5.22, w: 11.5, h: 1.4, fontFace: BF, fontSize: 14, color: INK, margin: 0, valign: "middle", isTextBox: true
});

// 6 Technology Stack & System Architecture
s = light(); title(s, "Technology Stack & System Architecture");
function box(x, y, w, h, t, sub, c) {
  s.addShape(pres.ShapeType.roundRect, { x, y, w, h, fill: { color: c }, rectRadius: 0.12 });
  s.addText([{ text: t, options: { bold: true, fontSize: 15.5, breakLine: true } }, { text: sub, options: { fontSize: 12 } }],
    { x: x + 0.12, y: y + 0.1, w: w - 0.24, h: h - 0.2, fontFace: BF, color: c === AMBER ? NAVY : WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
box(0.65, 1.65, 3.0, 1.45, "Student Studio (/)", "Vanilla JS/CSS, Web Audio API,\ntwo-way SSE, Web Speech TTS", NAVY);
box(0.65, 4.05, 3.0, 1.45, "Teacher Portal (/teacher)", "Live turn alerts, KPIs, consent,\nCSV export, one-click Delete All", NAVY);
box(4.45, 2.7, 3.3, 1.95, "FastAPI + SQLite + ffmpeg", "/transcribe  /hold  /confirm\nTwo-way SSE  |  HMAC Cookies\nRate limiting & 16 kHz WAV", TEAL);
box(8.55, 1.65, 4.1, 1.45, "Whisper + Per-Student LoRA", "PyTorch + Transformers + PEFT\n1 shared base + LRU adapter cache", "1E3A8A");
box(8.55, 4.05, 4.1, 1.45, "Docker & CI Pipeline", "Dockerfile + Render Blueprint\nGitHub Actions (46 pytest tests)", "92400E");
[[3.65, 2.38, 4.45, 3.25, false], [3.65, 4.78, 4.45, 4.15, true], [7.75, 3.25, 8.55, 2.38, true], [7.75, 4.15, 8.55, 4.78, false]].forEach(a =>
  s.addShape(pres.ShapeType.line, { x: Math.min(a[0], a[2]), y: Math.min(a[1], a[3]), w: Math.abs(a[2] - a[0]), h: Math.abs(a[3] - a[1]), flipV: a[4], line: { color: MUTE, width: 2 } })
);
s.addText("Self-hostable via Docker (Render/VM ready). Student audio stays local on the school server; never sent to external LLMs.", { x: 0.65, y: 6.1, w: 12.0, h: 0.55, fontFace: BF, fontSize: 14.5, italic: true, color: MUTE, margin: 0, isTextBox: true });

// 7 GenAI Models & Components + Data Sources & Processing Approach
s = light(); title(s, "GenAI Components & Data Processing Approach");
card(s, 0.65, 1.48, 5.85, 5.15, "GenAI Models & Components Used",
  "• Generative ASR Backbone: openai/whisper-base.en (72.9M params), encoder-decoder transformer.\n\n" +
  "• Per-Student LoRA Adaptation (PEFT): rank r=8, alpha=16, dropout=0.05 on q_proj & v_proj — only 294,912 trainable params (0.4046% of base).\n\n" +
  "• Safe Decoding & Gating: Beam search (5 beams, top 3 candidates) + no_repeat_ngram_size=3 to stop repetition loops; live trainer uses early stopping & validation-loss gating before deploying any adapter.\n\n" +
  "• Optional Lesson GenAI: Claude API writes chapter practice sentences & questions (offline rule-based fallback works without API key; never sees student audio/answers).",
  TEAL);
card(s, 6.8, 1.48, 5.88, 5.15, "Data Sources & Processing Pipeline",
  "• Research Dataset: TORGO public English dysarthric speech corpus (non-commercial research terms) — all 8 dysarthric speakers (F01, F03, F04, M01–M05; controls FC/MC excluded).\n\n" +
  "• Preprocessing & Quality Gates: Head-mic recordings converted via ffmpeg to 16 kHz mono 16-bit WAV. 2,880 valid utterances (172.16 min); 118 invalid/short/missing excluded.\n\n" +
  "• Leak-Free Split Protocol (seed 42): Normalised exact prompt groups assigned wholly to 80/10/10 train/val/test splits (zero prompt overlap, SHA-256 manifest digest, 7 unit tests).\n\n" +
  "• Training Efficiency: FP16 AMP + gradient checkpointing + patience-8 early stopping on a single 6 GB RTX 4050 laptop GPU.",
  BLUE);

// 8 Verified Benchmark Results (Main Chart Slide)
s = light(); title(s, "Verified TORGO Results: 8 Speakers, 52 LoRA Adapters");
kpi(s, 0.65, 1.28, 2.85, 1.38, "48.66%", "Macro WER (n = 75)", "Down from 97.19% (-49.9% rel.)", TEAL);
kpi(s, 3.7, 1.28, 2.85, 1.38, "32.39%", "Macro CER (n = 75)", "Down from 63.39% (-48.9% rel.)", TEAL);
kpi(s, 6.75, 1.28, 2.85, 1.38, "0.40%", "Trainable Params", "294,912 LoRA weights · 6 GB GPU", BLUE);
kpi(s, 9.8, 1.28, 2.85, 1.38, "44 / 52", "Adapters Improved", "8 / 8 improved at largest subset", AMBER);
s.addImage({ path: path.join(GRAPHS, "macro_wer_cer_curve.png"), x: 0.65, y: 2.85, w: 12.0, h: 4.18 });

// 9 Per-Speaker Gains, Real Held-Out Transcripts, & Diagnosed Failure Cases
s = light(); title(s, "Per-Speaker Gains, Real Transcripts & Honest Failures");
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
  ["F04", "25", "50.98%", "33.33%", "43.14% (150)", "31.37% at n=50; 395% CER -> 12.72% w/o 4 'xxx'"],
  ["M01", "37", "271.43%", "70.00%", "67.14% (200)", "Massive gain (64.29% at n=150, -76% rel.)"],
  ["M02", "40", "89.55%", "55.22%", "47.76% (200)", "Steady gain with more recordings"],
  ["M03", "41", "8.53%", "8.53%", "7.75% (200)", "Strong baseline; n=10 degraded to 89.9%"],
  ["M04", "29", "97.14%", "74.29%", "64.29% (200)", "Consistent drop at larger sizes"],
  ["M05", "48", "109.23%", "40.77%", "33.85% (200)", "Strong gain even at 10 clips (56.2%)"]
];
s.addTable(tblRows, {
  x: 0.65, y: 1.35, w: 12.0, rowH: 0.41, fontFace: BF, fontSize: 12.2, color: INK,
  border: { type: "solid", color: BORDER, pt: 0.75 }, fill: { color: WHITE },
  colW: [1.0, 0.85, 1.48, 1.32, 1.75, 5.6]
});
s.addShape(pres.ShapeType.roundRect, { x: 0.65, y: 5.4, w: 12.0, h: 1.62, fill: { color: "FFFBEB" }, line: { color: AMBER, width: 1.2 }, rectRadius: 0.12 });
s.addText("Real Held-Out Transcripts (M05, unseen test) & Diagnosed Failure Cases:\n• \"The box contained three sweaters.\" → General: \"contains three few letters\" | Personalised: \"The box contained three sweaters.\" (0% WER)\n• \"I looked up and noticed two old men.\" → General: \"I licked up and looked at the old men.\" | Personalised: Exact match (0% WER)\n• Diagnosed F04 CER spike: 4 invalid 'xxx' labels (2 hit 130-token loops); excluding them drops the same model's CER from 395.0% → 12.72% (vs. 16.67% general) → motivates no_repeat_ngram_size=3, data hygiene & Her Words Only; M03 (n=10) motivates validation-loss gating.", {
  x: 0.82, y: 5.48, w: 11.66, h: 1.46, fontFace: BF, fontSize: 12.0, color: "78350F", margin: 0, valign: "middle", isTextBox: true
});

// 10 Security, Privacy & Responsible AI
s = light(); title(s, "Security, Privacy & Responsible AI");
card(s, 0.65, 1.5, 3.85, 5.0, "Her words only", "The model never completes, corrects, or rewrites a student's answer. Only the candidate tapped by the student is ever spoken aloud or stored in the database.", TEAL);
card(s, 4.74, 1.5, 3.85, 5.0, "Consent & Erasure", "Guardian consent is enforced by API before any recording. One-click 'Delete all' wipes WAVs, DB rows, active holds, and LoRA weights from both disk and RAM immediately.", BLUE);
card(s, 8.83, 1.5, 3.85, 5.0, "Security & Boundaries", "HMAC-signed httpOnly cookies, login rate limiting (429), role isolation, sanitized CSV exports, and strict XSS escaping. Learning aid — never diagnosis or therapy.", AMBER);

// 11 Impact, Scalability & Real-World Application
s = light(); title(s, "Impact, Scalability & Real-World Roadmap");
kpi(s, 0.65, 1.38, 3.85, 1.38, "~1.2 MB", "Per-Student Adapter", "1,000 students ≈ 1.2 GB storage", TEAL);
kpi(s, 4.74, 1.38, 3.85, 1.38, "1 Base Model", "Shared in GPU RAM", "Bounded LRU adapter hot-swap", BLUE);
kpi(s, 8.83, 1.38, 3.85, 1.38, "6 GB GPU", "School-Affordable", "Proven on RTX 4050 laptop GPU", AMBER);
s.addShape(pres.ShapeType.roundRect, { x: 0.65, y: 3.02, w: 12.03, h: 3.85, fill: { color: WHITE }, line: { color: BORDER, width: 1 }, rectRadius: 0.14 });
s.addText([
  { text: "School-ready architecture: SQLite + single Docker container serves a classroom/school today; scales to districts via Postgres, object storage, and a GPU worker queue.", options: { bullet: true, breakLine: true } },
  { text: "Next ML milestone: extend validation-loss gating to held-out WER/CER gating + multi-seed robustness evaluation across larger speaker cohorts.", options: { bullet: true, breakLine: true } },
  { text: "Consented classroom pilot: partner with a special school or speech therapist to measure real classroom noise and Hold My Turn impact.", options: { bullet: true, breakLine: true } },
  { text: "Multilingual expansion: extend the same LoRA pipeline to Indian English, Hindi, and regional languages using multilingual Whisper + consented local speech.", options: { bullet: true } }
], { x: 0.9, y: 3.22, w: 11.5, h: 3.45, fontFace: BF, fontSize: 16.5, color: INK, paraSpaceAfter: 12, margin: 0, valign: "top", isTextBox: true });

// 12 Close
s = dark();
s.addText("When a student has something to say,\nthe classroom should wait, listen and understand.", { x: 0.8, y: 1.95, w: 11.7, h: 2.2, fontFace: HF, fontSize: 38, bold: true, color: WHITE, margin: 0, isTextBox: true });
s.addText("MeriBaari", { x: 0.8, y: 4.55, w: 11.7, h: 0.8, fontFace: HF, fontSize: 32, bold: true, color: AMBER, margin: 0, isTextBox: true });
s.addText("46 Passing Tests  |  8-Speaker TORGO Benchmark (-49.9% Rel. WER)  |  1-Click Live /demo  |  Docker & Render Ready", { x: 0.8, y: 5.55, w: 11.7, h: 0.5, fontFace: BF, fontSize: 15.5, color: "CBD5E1", margin: 0, isTextBox: true });
s.addText("GHCI 27 Hackathon — Problem Statement 2: Accessible Learning", { x: 0.8, y: 6.2, w: 11.7, h: 0.4, fontFace: BF, fontSize: 13.5, color: "94A3B8", margin: 0, isTextBox: true });

pres.writeFile({ fileName: path.join(__dirname, "MeriBaari_Deck.pptx") }).then(() => console.log("Written 13-slide MeriBaari_Deck.pptx"));
