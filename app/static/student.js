// Student app: sign in, voice enrolment, class mode (two-way Hold My Turn, speak, confirm).
const S = {
  me: null, cfg: null, lessons: [], li: 0, qi: 0, prompts: [], pi: 0,
  rec: null, es: null, attempts: 0, startT: null, lastPersonal: false, busy: false,
  lastConfirmed: "", checkingAuth: false,
};
const views = ["login", "home", "enrol", "class"];
const show = (v) => {
  views.forEach((x) => ($(x).hidden = x !== v));
  $("teacherLink").hidden = v !== "login";
  const pn = $("publicNav");
  if (pn) pn.hidden = v !== "login";
};

function closeStudentEvents() {
  if (S.es) { S.es.close(); S.es = null; }
}

function connectStudentEvents() {
  closeStudentEvents();
  S.es = new EventSource("/api/student/events");
  S.es.addEventListener("hold", (e) => {
    const h = JSON.parse(e.data);
    renderTurnBanner(h.status);
    if (h.status === "holding") {
      gentleChime();
      $("status").textContent = "Your teacher is holding your turn. Take your time.";
    } else if (h.status === "done") {
      $("status").textContent = "";
    }
  });
  S.es.addEventListener("session_ended", () => {
    closeStudentEvents();
    S.me = null;
    $("who").hidden = true;
    show("login");
    $("loginErr").textContent = "Please sign in with your code.";
  });
  S.es.onerror = async () => {
    if (S.checkingAuth || !S.es) return;
    S.checkingAuth = true;
    try { await api("/api/student/me"); }
    catch (e) {
      if (e && e.status === 401) {
        closeStudentEvents();
        S.me = null;
        $("who").hidden = true;
        show("login");
      }
    } finally { S.checkingAuth = false; }
  };
}

function gentleChime() {
  try {
    const c = new AudioContext(), o = c.createOscillator(), g = c.createGain();
    o.connect(g); g.connect(c.destination);
    g.gain.value = 0.06; o.frequency.value = 523.25;
    o.start(); o.frequency.setValueAtTime(659.25, c.currentTime + 0.12);
    o.stop(c.currentTime + 0.28);
  } catch (e) { /* audio unsupported */ }
}

function renderTurnBanner(status) {
  const b = $("turnBanner");
  if (!b) return;
  if (status === "holding") {
    b.hidden = false;
    b.className = "turn-banner holding";
    b.textContent = "Your teacher is holding your turn — take your time!";
  } else if (status === "waiting") {
    b.hidden = false;
    b.className = "turn-banner waiting";
    b.textContent = "Turn requested — your teacher can see you have something to say.";
  } else {
    b.hidden = true;
    b.textContent = "";
  }
}

async function boot() {
  S.cfg = await api("/api/config");
  $("demo").hidden = !S.cfg.demo;
  const db = $("tryDemoBtn");
  if (db) db.hidden = !S.cfg.demo;
  initSpeakerExplorer();
  try {
    S.me = await api("/api/student/me");
    connectStudentEvents();
    await goHome();
  } catch (e) {
    show("login");
    $("code").focus();
  }
}

const SPK_INFO = {
  ALL: { img: "/results/graphs/macro_wer_cer_curve.png", badge: "All 8 Speakers · 52 Runs", note: "Balanced 8-speaker macro WER fell 97.19% → 48.66% (−49.9% rel.) and CER fell 63.39% → 32.39% at n=75." },
  M01: { img: "/results/graphs/M01_learning_curve.png", badge: "M01 · 271.4% → 64.3% WER", note: "Severe baseline (271.4% WER). Personalisation cut WER by 207.1 pp (−76.3% relative) at 150 clips." },
  M05: { img: "/results/graphs/M05_learning_curve.png", badge: "M05 · 109.2% → 33.9% WER", note: "Strong gain even at 10 clips (56.2% WER), reaching 33.85% WER and 21.6% CER at 150–200 clips." },
  F01: { img: "/results/graphs/F01_learning_curve.png", badge: "F01 · 94.7% → 47.4% WER", note: "WER cut in half (94.74% → 47.37%) and CER down to 31.82% using just 50–75 clips (~2 min of speech)." },
  M02: { img: "/results/graphs/M02_learning_curve.png", badge: "M02 · 89.6% → 47.8% WER", note: "Consistent improvement as recordings grow: 89.55% baseline down to 47.76% WER at 200 clips." },
  M04: { img: "/results/graphs/M04_learning_curve.png", badge: "M04 · 97.1% → 64.3% WER", note: "Every adapted model beats general Whisper, reaching 64.29% WER and 44.16% CER at 200 clips." },
  F04: { img: "/results/graphs/F04_learning_curve.png", badge: "F04 · 51.0% → 31.4% WER (n=50)", note: "Best at n=50 (31.37% WER). CER spiked at n=100/150 due to 2 non-speech 'xxx' clips hitting 130-token greedy repetition loops." },
  F03: { img: "/results/graphs/F03_learning_curve.png", badge: "F03 · 55.9% → 49.0% WER (n=400)", note: "Negative transfer on small subsets (10–75 clips); adaptation becomes beneficial at 100–400 clips." },
  M03: { img: "/results/graphs/M03_learning_curve.png", badge: "M03 · 8.5% → 7.8% WER (Honest Limit)", note: "Already very low baseline (8.53% WER). Tiny 10-clip run degraded to 89.9% — proving why validation-gated fallback is essential." },
};

function initSpeakerExplorer() {
  const wrap = $("spkTabs");
  if (!wrap) return;
  wrap.querySelectorAll("button[data-spk]").forEach((btn) => {
    btn.onclick = () => {
      const info = SPK_INFO[btn.dataset.spk];
      if (!info) return;
      wrap.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === btn));
      $("spkChart").src = info.img;
      $("spkChart").alt = info.badge;
      $("spkBadge").textContent = info.badge;
      $("spkNote").textContent = info.note;
    };
  });
}

$("loginBtn").onclick = async () => {
  $("loginErr").textContent = "";
  try {
    S.me = await post("/api/student/login", { code: $("code").value });
    connectStudentEvents();
    await goHome();
  } catch (e) { $("loginErr").textContent = e.message; }
};
$("code").addEventListener("keydown", (e) => e.key === "Enter" && $("loginBtn").click());
$("logout").onclick = async () => {
  cancelActiveRec();
  closeStudentEvents();
  await post("/api/logout");
  S.me = null;
  $("who").hidden = true;
  $("who").textContent = "";
  show("login");
  $("code").value = "";
  $("code").focus();
};

async function goHome() {
  S.me = await api("/api/student/me");
  $("who").textContent = S.me.name;
  $("who").hidden = false;
  $("homeGreeting").textContent = `Hi, ${S.me.name} — ready for class?`;
  const pct = Math.min(100, Math.round((S.me.recordings / Math.max(1, S.me.target)) * 100));
  $("enrolBar").style.width = pct + "%";
  $("enrolPct").textContent = `${S.me.recordings}/${S.me.target}`;
  const circ = 301.59;
  const ringFill = $("ringFill");
  if (ringFill) {
    ringFill.style.strokeDashoffset = String(circ * (1 - (S.me.personalised ? 1 : pct / 100)));
    ringFill.classList.toggle("ready", !!S.me.personalised);
  }
  $("ringNum").textContent = S.me.personalised ? "Ready" : `${S.me.recordings}/${S.me.target}`;
  $("ringSub").textContent = S.me.personalised ? "personal" : "clips";

  const t = S.me.training;
  const tag = $("modelTag");
  if (S.me.personalised) {
    tag.textContent = "Personal model ready";
    $("enrolText").textContent = `Your personal model is ready (${S.me.recordings} recordings). Record more any time to improve it.`;
  } else if (t.state === "running") {
    tag.textContent = "Training model...";
    $("enrolText").textContent = "Your personal model is being built. Your teacher started it.";
  } else {
    tag.textContent = "General model";
    $("enrolText").textContent = `${S.me.recordings} of ${S.me.target} recordings. Your teacher builds your personal model after you record enough.`;
  }

  $("phrases").innerHTML = S.cfg.core_phrases.map((p) =>
    `<button class="sec small phr" type="button" data-p="${esc(p)}">
      <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/></svg>
      <span>${esc(p)}</span>
    </button>`
  ).join("");
  $("phrases").querySelectorAll("button").forEach((b) => {
    b.onclick = () => {
      $("phrases").querySelectorAll("button").forEach((x) => x.classList.remove("speaking"));
      b.classList.add("speaking");
      speak(b.dataset.p, () => b.classList.remove("speaking"));
    };
  });
  show("home");
}

function cancelActiveRec() {
  if (S.rec) {
    try { S.rec.abort(); } catch (e) { /* ignore */ }
    S.rec = null;
  }
  S.busy = false;
  if ($("enrolRec")) { $("enrolRec").textContent = "Record"; $("enrolRec").classList.remove("on"); $("enrolRec").disabled = !S.prompts.length; }
  if ($("enrolTimer")) { $("enrolTimer").textContent = "0:00"; $("enrolTimer").classList.remove("live"); }
  setEqLevel("enrolEq", 0, false);
  if ($("speakBtn")) { $("speakBtn").innerHTML = SPEAK_IDLE_HTML; $("speakBtn").classList.remove("on"); $("speakBtn").disabled = false; }
  if ($("classTimer")) { $("classTimer").textContent = "0:00"; $("classTimer").classList.remove("live"); }
  setEqLevel("classEq", 0, false);
}

$("toEnrol").onclick = () => startEnrol();
$("toClass").onclick = () => startClass();
$("enrolBack").onclick = $("classBack").onclick = () => { cancelActiveRec(); goHome(); };

// ---------- enrolment ----------
async function startEnrol() {
  try {
    const r = await api("/api/enrol/prompts");
    S.prompts = r.prompts; S.pi = 0; showPrompt(); show("enrol");
  } catch (e) {
    if (e && e.status === 401) { closeStudentEvents(); S.me = null; $("who").hidden = true; show("login"); $("loginErr").textContent = e.message; }
    else toast(e.message, "err");
  }
}
function showPrompt() {
  $("enrolErr").textContent = "";
  $("enrolTimer").textContent = "0:00";
  $("enrolTimer").classList.remove("live");
  setEqLevel("enrolEq", 0, false);
  const pct = Math.min(100, Math.round((S.me.recordings / Math.max(1, S.me.target)) * 100));
  $("enrolStepBar").style.width = pct + "%";
  $("prompt").textContent = S.prompts[S.pi] || "";
  $("enrolMsg").textContent = S.prompts.length ? `${S.me.recordings} recorded so far` : "All done";
  if (!S.prompts.length) $("prompt").textContent = "All sentences recorded. Thank you!";
  $("enrolRec").disabled = !S.prompts.length;
  $("enrolSkip").disabled = S.prompts.length <= 1;
}
$("enrolSkip").onclick = () => { cancelActiveRec(); S.pi = (S.pi + 1) % Math.max(1, S.prompts.length); showPrompt(); };
$("enrolRec").onclick = async () => {
  $("enrolErr").textContent = "";
  if (S.busy) return;
  try {
    if (S.rec && S.rec.active) {
      S.busy = true;
      $("enrolRec").disabled = true;
      $("enrolRec").textContent = "Saving...";
      $("enrolRec").classList.remove("on");
      $("enrolTimer").classList.remove("live");
      const blob = await S.rec.stop();
      S.rec = null;
      setEqLevel("enrolEq", 0, false);
      const fd = new FormData(); fd.append("prompt", S.prompts[S.pi]); fd.append("file", blob, "a.webm");
      const me = await api("/api/enrol/record", { method: "POST", body: fd });
      S.me = me; S.pi++;
      if (S.pi >= S.prompts.length) { const r = await api("/api/enrol/prompts"); S.prompts = r.prompts; S.pi = 0; }
      toast("Recording saved!");
      showPrompt();
    } else {
      S.busy = true;
      $("enrolRec").disabled = true;
      $("enrolRec").textContent = "Starting mic...";
      const rec = new Recorder(
        (l, live) => setEqLevel("enrolEq", l, live),
        (sec) => { $("enrolTimer").textContent = fmtTime(sec); $("enrolTimer").classList.add("live"); }
      );
      S.rec = rec;
      await rec.start();
      $("enrolRec").innerHTML = '<span class="rec-dot" aria-hidden="true"></span> Stop';
      $("enrolRec").classList.add("on");
      $("enrolRec").disabled = false;
      S.busy = false;
      return;
    }
  } catch (e) {
    if (S.rec) { try { S.rec.abort(); } catch (_) { /* ignore */ } S.rec = null; }
    $("enrolErr").textContent = e.name ? micError(e) : e.message;
    $("enrolTimer").textContent = "0:00";
    $("enrolTimer").classList.remove("live");
    setEqLevel("enrolEq", 0, false);
  }
  S.busy = false;
  $("enrolRec").textContent = "Record";
  $("enrolRec").classList.remove("on");
  $("enrolRec").disabled = !S.prompts.length;
};

// ---------- class ----------
async function startClass() {
  try {
    S.lessons = await api("/api/lessons");
    $("lessonSel").innerHTML = S.lessons.map((l, i) => `<option value="${i}">${esc(l.title)}${l.is_sample ? " (sample)" : ""}</option>`).join("");
    S.li = 0; S.qi = 0; renderQ();
    const h = await api("/api/hold/mine");
    renderTurnBanner(h.status);
    $("status").textContent = h.status === "holding"
      ? "Your teacher is holding your turn. Take your time."
      : h.status === "waiting" ? "Your teacher can see you want to answer." : "";
    show("class");
  } catch (e) {
    if (e && e.status === 401) { closeStudentEvents(); S.me = null; $("who").hidden = true; show("login"); $("loginErr").textContent = e.message; }
    else toast(e.message, "err");
  }
}
$("lessonSel").onchange = () => { cancelActiveRec(); S.li = +$("lessonSel").value; S.qi = 0; renderQ(); };
function curQ() { const qs = S.lessons[S.li]?.questions || []; return qs.length ? qs[S.qi % qs.length] : null; }
function renderQ() {
  const qs = S.lessons[S.li]?.questions || [];
  const q = curQ();
  const qc = $("qCounter");
  if (qs.length) {
    qc.textContent = `${(S.qi % qs.length) + 1} / ${qs.length}`;
    qc.hidden = false;
  } else {
    qc.hidden = true;
  }
  $("question").textContent = q ? q.text : "No question set for this lesson. Say anything you like.";
  $("candCard").hidden = true; $("doneCard").hidden = true; $("err").textContent = "";
  $("classTimer").textContent = "0:00"; $("classTimer").classList.remove("live");
  setEqLevel("classEq", 0, false);
  S.attempts = 0; S.startT = null;
}
$("readQ").onclick = () => speak($("question").textContent);
$("nextQ").onclick = () => { cancelActiveRec(); S.qi++; renderQ(); };

$("holdBtn").onclick = async () => {
  try {
    const h = await post("/api/hold", { question: curQ()?.text || null });
    renderTurnBanner(h.status || "waiting");
    $("status").textContent = h.status === "holding"
      ? "Your teacher is holding your turn. Take your time."
      : "Your teacher can see you want to answer. Take your time.";
  } catch (e) { $("err").textContent = e.message; }
};

const SPEAK_IDLE_HTML = '<svg class="icon-lg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v1a7 7 0 0 1-14 0v-1"/><line x1="12" x2="12" y1="18" y2="22"/></svg> Speak';

$("speakBtn").onclick = async () => {
  $("err").textContent = "";
  if (S.busy) return;
  try {
    if (S.rec && S.rec.active) {
      S.busy = true;
      $("speakBtn").disabled = true;
      $("speakBtn").textContent = "Working...";
      $("speakBtn").classList.remove("on");
      $("classTimer").classList.remove("live");
      const blob = await S.rec.stop();
      S.rec = null;
      setEqLevel("classEq", 0, false);
      S.attempts++;
      $("status").textContent = "Listening to what you said...";
      const fd = new FormData(); fd.append("file", blob, "a.webm"); fd.append("hint", curQ()?.expected || ""); fd.append("compare", "true");
      if (curQ()?.text) fd.append("question", curQ().text);
      const r = await api("/api/transcribe", { method: "POST", body: fd });
      S.lastPersonal = r.personalised;
      $("classTimer").textContent = "0:00";
      showCands(r.candidates, r.personalised, r.general, r.recognition_id);
    } else {
      S.busy = true;
      $("speakBtn").disabled = true;
      $("speakBtn").textContent = "Starting mic...";
      $("status").textContent = "Opening microphone...";
      const rec = new Recorder(
        (l, live) => setEqLevel("classEq", l, live),
        (sec) => { $("classTimer").textContent = fmtTime(sec); $("classTimer").classList.add("live"); }
      );
      S.rec = rec;
      await rec.start();
      if (!S.startT) S.startT = Date.now();
      $("speakBtn").innerHTML = '<span class="rec-dot" aria-hidden="true"></span> Stop';
      $("speakBtn").classList.add("on");
      $("speakBtn").disabled = false;
      $("status").textContent = "Recording. Tap Stop when you finish.";
      S.busy = false;
      return;
    }
  } catch (e) {
    if (S.rec) { try { S.rec.abort(); } catch (_) { /* ignore */ } S.rec = null; }
    $("err").textContent = e.name ? micError(e) : e.message;
    $("status").textContent = "";
    $("classTimer").textContent = "0:00";
    $("classTimer").classList.remove("live");
    setEqLevel("classEq", 0, false);
  }
  S.busy = false;
  $("speakBtn").innerHTML = SPEAK_IDLE_HTML;
  $("speakBtn").classList.remove("on");
  $("speakBtn").disabled = false;
};

function showCands(c, personal, general, recognitionId) {
  $("candCard").hidden = false; $("cands").innerHTML = "";
  $("candHead").textContent = c.length ? "Tap what you meant" : "I could not understand that";
  c.forEach((x, idx) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "cand";
    const left = document.createElement("span");
    left.className = "cand-left";
    const num = document.createElement("span");
    num.className = "cand-num";
    num.textContent = String(idx + 1);
    const txt = document.createElement("span");
    txt.textContent = x.text;
    left.appendChild(num);
    left.appendChild(txt);
    b.appendChild(left);
    if (typeof x.confidence === "number" && x.confidence > 0) {
      const badge = document.createElement("span");
      badge.className = "cand-badge";
      badge.textContent = `${Math.round(x.confidence * 100)}%`;
      b.appendChild(badge);
    }
    b.onclick = () => confirmAns(x.text, personal, recognitionId);
    $("cands").appendChild(b);
  });
  const g = $("general"); g.hidden = !general;
  if (general) g.textContent = "A general speech model heard: " + (general.map((x) => x.text)[0] || "nothing");
  $("status").textContent = c.length ? "Which one did you mean?" : "Please try again.";
}
$("retry").onclick = () => { $("candCard").hidden = true; $("status").textContent = "Okay. Tap Speak and try again."; };

async function confirmAns(text, personal, recognitionId) {
  const secs = S.startT ? (Date.now() - S.startT) / 1000 : null;
  try {
    await post("/api/confirm", { recognition_id: recognitionId, text, question: curQ()?.text || null, attempts: S.attempts || 1, seconds: secs, personalised: !!personal });
    S.lastConfirmed = text;
    $("candCard").hidden = true;
    $("doneCard").hidden = false;
    $("final").textContent = text;
    renderTurnBanner("none");
    $("status").textContent = "Your answer was sent to your teacher.";
    speak(text);
  } catch (e) { $("err").textContent = e.message; }
}
$("replayAns").onclick = () => { if (S.lastConfirmed) speak(S.lastConfirmed); };

boot();
