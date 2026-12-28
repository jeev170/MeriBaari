// Teacher dashboard: live turn alerts, students (consent, pass modal, training, deletion), lessons.
const T = { cfg: null, holds: {}, es: null, poll: null, checkingAuth: false, counts: { students: 0, personal: 0, answers: 0 } };

// Sync second theme toggle on the signed-out login header
const tLoginBtn = $("themeToggleLogin");
if (tLoginBtn) {
  const syncLoginBtn = () => {
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    tLoginBtn.textContent = dark ? "Light mode" : "High contrast";
  };
  syncLoginBtn();
  tLoginBtn.onclick = () => { $("themeToggle")?.click(); syncLoginBtn(); };
}

async function boot() {
  T.cfg = await api("/api/config");
  $("demo").hidden = !T.cfg.demo;
  $("demoLogin").hidden = !T.cfg.demo;
  $("aiNote").textContent = T.cfg.ai_lessons
    ? "A language model will write practice sentences and questions from your chapter. Please review them."
    : "Practice sentences are extracted from your chapter. Set ANTHROPIC_API_KEY to have a language model write better ones.";
  try { await api("/api/holds"); enter(); }
  catch (e) { $("loginShell").hidden = false; $("pin").focus(); }
}

function requireLogin(msg) {
  if (T.es) { T.es.close(); T.es = null; }
  if (T.poll) { clearInterval(T.poll); T.poll = null; }
  $("app").hidden = true;
  $("logout").hidden = true;
  $("connBadge").hidden = true;
  $("loginShell").hidden = false;
  $("loginErr").textContent = msg || "Your session expired. Please sign in again.";
  $("pin").focus();
}

function handleAuthErr(e) {
  if (e && e.status === 401) { requireLogin("Your session expired. Please sign in again."); return true; }
  return false;
}

function enter() {
  if (T.es) { T.es.close(); T.es = null; }
  if (T.poll) { clearInterval(T.poll); T.poll = null; }
  $("loginShell").hidden = true;
  $("app").hidden = false;
  $("logout").hidden = false;
  loadHolds(); loadAnswers(); loadStudents(); loadLessons(); connect();
  T.poll = setInterval(() => loadStudents().catch(handleAuthErr), 8000);
}

$("loginBtn").onclick = async () => {
  $("loginErr").textContent = "";
  try { await post("/api/teacher/login", { pin: $("pin").value }); $("pin").value = ""; enter(); }
  catch (e) { $("loginErr").textContent = e.message; }
};
$("pin").addEventListener("keydown", (e) => e.key === "Enter" && $("loginBtn").click());
$("logout").onclick = async () => { await post("/api/logout"); location.reload(); };

document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => {
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("on", x === b));
  ["class", "students", "lessons"].forEach((t) => ($("t-" + t).hidden = t !== b.dataset.t));
  if (b.dataset.title && $("shellTitle")) $("shellTitle").textContent = b.dataset.title;
}));

function updateKpis() {
  const waiting = Object.values(T.holds).filter((h) => h.status === "waiting").length;
  const open = Object.keys(T.holds).length;
  $("kpiWaiting").textContent = String(waiting);
  $("kpiAnswers").textContent = String(T.counts.answers);
  $("kpiStudents").textContent = String(T.counts.students);
  $("kpiPersonal").textContent = String(T.counts.personal);
  const cc = $("tabClassCount");
  cc.textContent = String(open);
  cc.hidden = open === 0;
  cc.classList.toggle("urgent", waiting > 0);
  const sc = $("tabStudCount");
  sc.textContent = String(T.counts.students);
  sc.hidden = T.counts.students === 0;
}

// ---------- live class ----------
function connect() {
  T.es = new EventSource("/events");
  T.es.onopen = () => { $("connBadge").hidden = false; };
  T.es.addEventListener("hold", (e) => {
    const h = JSON.parse(e.data);
    h.status === "done" ? delete T.holds[h.id] : (T.holds[h.id] = h);
    renderHolds();
    beep(h);
  });
  T.es.addEventListener("answer", () => loadAnswers().catch(handleAuthErr));
  T.es.addEventListener("student_deleted", (e) => {
    const d = JSON.parse(e.data);
    Object.keys(T.holds).forEach((k) => { if (T.holds[k].student_id === d.id) delete T.holds[k]; });
    renderHolds();
    loadAnswers().catch(handleAuthErr);
    loadStudents().catch(handleAuthErr);
  });
  T.es.onerror = async () => {
    $("connBadge").hidden = true;
    if (T.checkingAuth || !T.es) return;
    T.checkingAuth = true;
    try { await api("/api/holds"); } catch (e) { handleAuthErr(e); } finally { T.checkingAuth = false; }
  };
}

let lastBeep = 0;
function beep(h) {
  if (h.status !== "waiting" || Date.now() - lastBeep < 1500) return;
  lastBeep = Date.now();
  try {
    const c = new AudioContext(), o = c.createOscillator(), g = c.createGain();
    o.connect(g); g.connect(c.destination);
    g.gain.value = 0.08; o.frequency.value = 660;
    o.start(); o.stop(c.currentTime + 0.18);
  } catch (e) { /* no audio */ }
}

async function loadHolds() {
  try {
    T.holds = {};
    (await api("/api/holds")).forEach((h) => (T.holds[h.id] = h));
    renderHolds();
  } catch (e) { handleAuthErr(e); }
}

function bindHoldButtons(container) {
  container.querySelectorAll("button[data-h]").forEach((b) => {
    b.onclick = async () => {
      b.disabled = true;
      try { await post(`/api/holds/${b.dataset.h}/status`, { status: b.dataset.s }); }
      catch (e) { handleAuthErr(e); b.disabled = false; }
    };
  });
}

function renderHolds() {
  const list = Object.values(T.holds);
  $("alerts").innerHTML = list.filter((h) => h.status === "waiting").map((h) =>
    `<div class="alert">
      <div class="alert-left">
        <span class="alert-pulse" aria-hidden="true"></span>
        <span>${esc(h.student)} has something to say. Please wait for them.</span>
      </div>
      <div class="row" style="gap:8px">
        <button class="small" type="button" data-h="${esc(h.id)}" data-s="holding">I am holding their turn</button>
      </div>
    </div>`
  ).join("");
  bindHoldButtons($("alerts"));

  $("holds").innerHTML = list.length ? list.map((h) =>
    `<div class="item row">
      <span class="avatar" aria-hidden="true">${esc(initials(h.student))}</span>
      <div class="grow">
        <b>${esc(h.student)}</b>
        ${h.question ? `<div class="muted" style="font-size:0.78rem">${esc(h.question)}</div>` : ""}
      </div>
      <div class="hold-actions">
        <span class="tag ${esc(h.status)}">${esc(h.status === "holding" ? "holding turn" : h.status)}</span>
        ${h.status === "waiting" ? `<button class="small" type="button" data-h="${esc(h.id)}" data-s="holding">I am holding their turn</button>` : ""}
        <button class="sec small" type="button" data-h="${esc(h.id)}" data-s="done">Done</button>
      </div>
    </div>`
  ).join("") : `<div class="empty-state">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M18 11V6a2 2 0 0 0-2-2 2 2 0 0 0-2 2"/><path d="M14 10V4a2 2 0 0 0-2-2 2 2 0 0 0-2 2v2"/><path d="M10 10.5V6a2 2 0 0 0-2-2 2 2 0 0 0-2 2v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>
      <strong>No active turn requests</strong>
      <p>When a student taps "Hold my turn", they appear here immediately.</p>
    </div>`;
  bindHoldButtons($("holds"));
  updateKpis();
}

async function loadAnswers() {
  const a = await api("/api/answers");
  T.counts.answers = a.length;
  $("answers").innerHTML = a.length ? a.map((x) =>
    `<div class="answer-bubble">
      <div class="row" style="align-items:flex-start;gap:10px">
        <span class="avatar" aria-hidden="true">${esc(initials(x.student))}</span>
        <div class="grow">
          <div class="row" style="justify-content:space-between;gap:6px">
            <b>${esc(x.student)}</b>
            ${x.personalised ? '<span class="tag ok">personal model</span>' : ""}
          </div>
          <div class="answer-text">${esc(x.text)}</div>
          <div class="muted" style="margin-top:4px;font-size:0.78rem">
            ${x.question ? esc(x.question) + " · " : ""}${x.attempts} attempt(s)${x.seconds ? " · " + Math.round(x.seconds) + "s" : ""}
          </div>
        </div>
      </div>
    </div>`
  ).join("") : `<div class="empty-state">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
      <strong>No confirmed answers yet</strong>
      <p>Student-chosen answers appear here live the moment they tap to confirm.</p>
    </div>`;
  updateKpis();
}

// ---------- students ----------
$("addStudent").onclick = async () => {
  $("sErr").textContent = "";
  $("addStudent").disabled = true;
  try {
    const s = await post("/api/students", {
      name: $("sName").value,
      guardian_name: $("sGuardian").value,
      consent: $("sConsent").checked,
    });
    $("sName").value = $("sGuardian").value = "";
    $("sConsent").checked = false;
    loadStudents();
    const spaced = s.code.slice(0, 3) + " " + s.code.slice(3);
    await showModal({
      title: `${s.name} added`,
      bodyHtml: `<p class="muted">Give this personal sign-in code to <strong>${esc(s.name)}</strong> privately:</p>
        <div class="pass-code" id="passCode">${esc(spaced)}</div>
        <button class="sec small" type="button" id="copyCodeBtn" style="width:100%">Copy code (${esc(s.code)})</button>`,
      confirmLabel: "Done",
      onOpen: (backdrop) => {
        const cb = backdrop.querySelector("#copyCodeBtn");
        cb.onclick = async () => {
          try { await navigator.clipboard.writeText(s.code); cb.textContent = "Copied!"; }
          catch (e) { cb.textContent = s.code; }
        };
      },
    });
  } catch (e) { if (!handleAuthErr(e)) $("sErr").textContent = e.message; }
  finally { $("addStudent").disabled = false; }
};

async function loadStudents() {
  const rows = await api("/api/students");
  T.counts.students = rows.length;
  T.counts.personal = rows.filter((s) => s.personalised).length;
  $("students").innerHTML = rows.length ? `<table><thead><tr>
      <th>Student</th><th>Code</th><th>Recordings</th><th>Model</th><th>Answers</th><th>Actions</th>
    </tr></thead><tbody>` +
    rows.map((s) => {
      const pct = Math.min(100, Math.round((s.recordings / Math.max(1, s.target)) * 100));
      const modelHtml = s.personalised
        ? '<span class="tag ok">personal</span>'
        : `<span class="tag ${esc(s.training.state)}">${esc(s.training.state === "none" ? "general" : s.training.state)}</span>` +
          (s.training.state === "failed" ? `<div class="muted" style="max-width:220px;margin-top:4px;font-size:0.78rem">${esc(s.training.message)}</div>` : "");
      return `<tr>
        <td><div class="row" style="gap:10px;flex-wrap:nowrap"><span class="avatar" aria-hidden="true">${esc(initials(s.name))}</span><span style="font-weight:700">${esc(s.name)}</span></div></td>
        <td><button type="button" class="code-chip" data-copy="${esc(s.code)}" title="Copy sign-in code">${esc(s.code)}</button></td>
        <td>
          <div style="font-weight:600">${s.recordings}/${s.target}</div>
          <div class="bar slim" aria-hidden="true" style="margin-top:4px"><div style="width:${pct}%"></div></div>
        </td>
        <td>${modelHtml}</td>
        <td>${s.answers}${s.avg_attempts ? `<div class="muted" style="font-size:0.76rem">${s.avg_attempts} att · ${s.avg_seconds ?? "-"}s</div>` : ""}</td>
        <td><div class="row" style="gap:8px;flex-wrap:nowrap">
          <button class="small" type="button" data-train="${esc(s.id)}" ${s.recordings < 10 ? "disabled" : ""}>Build model</button>
          <a class="btn sec small" href="/api/students/${esc(s.id)}/export">Export</a>
          <button class="danger small" type="button" data-del="${esc(s.id)}" data-n="${esc(s.name)}">Delete all</button>
        </div></td>
      </tr>`;
    }).join("") + "</tbody></table>"
    : `<div class="empty-state">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>
        <strong>No students enrolled yet</strong>
        <p>Add your first student above with recorded guardian consent to generate their 6-character sign-in code.</p>
      </div>`;

  $("students").querySelectorAll("[data-copy]").forEach((b) => {
    b.onclick = async () => {
      try { await navigator.clipboard.writeText(b.dataset.copy); toast(`Copied code ${b.dataset.copy}`); }
      catch (e) { toast(`Code: ${b.dataset.copy}`); }
    };
  });
  $("students").querySelectorAll("[data-train]").forEach((b) => {
    b.onclick = async () => {
      try {
        const r = await post(`/api/students/${b.dataset.train}/train`);
        toast(r.message || "Model build started.", r.state === "failed" ? "err" : "ok");
        loadStudents();
      } catch (e) { if (!handleAuthErr(e)) toast(e.message, "err"); }
    };
  });
  $("students").querySelectorAll("[data-del]").forEach((b) => {
    b.onclick = async () => {
      const ok = await showModal({
        title: `Delete ${b.dataset.n}?`,
        bodyHtml: `<p>This permanently deletes <strong>${esc(b.dataset.n)}</strong> and ALL of their voice recordings, confirmed answers, turn requests, and personal speech model.</p><p class="muted" style="margin-top:8px">This cannot be undone.</p>`,
        confirmLabel: "Delete all data",
        confirmClass: "danger",
        cancelLabel: "Cancel",
      });
      if (!ok) return;
      try {
        await api(`/api/students/${b.dataset.del}`, { method: "DELETE" });
        toast(`Deleted all data for ${b.dataset.n}.`);
        loadStudents(); loadHolds(); loadAnswers();
      } catch (e) { handleAuthErr(e); }
    };
  });
  updateKpis();
}

// ---------- lessons ----------
function parseQuestions(raw) {
  const out = [];
  for (const line of String(raw || "").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const [q, ...rest] = trimmed.split("|");
    const text = (q || "").trim();
    const expected = rest.join("|").trim();
    if (text) out.push({ text, expected });
  }
  return out.length ? out : null;
}

$("addLesson").onclick = async () => {
  $("lErr").textContent = ""; $("addLesson").disabled = true;
  try {
    const questions = parseQuestions($("lQuestions").value);
    await post("/api/lessons", { title: $("lTitle").value, text: $("lText").value, questions });
    $("lTitle").value = $("lText").value = $("lQuestions").value = "";
    toast("Lesson created!");
    loadLessons();
  } catch (e) { if (!handleAuthErr(e)) $("lErr").textContent = e.message; }
  $("addLesson").disabled = false;
};

async function loadLessons() {
  const rows = await api("/api/lessons");
  $("lessons").innerHTML = rows.map((l) => `<div class="item">
    <div class="row" style="justify-content:space-between">
      <div>
        <b>${esc(l.title)}</b>${l.is_sample || l.id === "builtin" ? ' <span class="tag">sample</span>' : ""}
        <div class="muted" style="font-size:0.8rem">${l.sentences.length} practice sentences · ${l.questions.length} questions</div>
      </div>
      ${l.id !== "builtin" ? `<button class="danger small" type="button" data-l="${esc(l.id)}" data-lt="${esc(l.title)}">Delete</button>` : '<span class="muted" style="font-size:0.78rem">Built-in sample</span>'}
    </div>
    <details style="margin-top:6px"><summary class="muted">Preview sentences &amp; questions</summary>
      <ul>${l.sentences.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
      <b>Questions</b>
      <ul>${l.questions.length ? l.questions.map((q) => `<li>${esc(q.text)}</li>`).join("") : '<li class="muted">No questions set (free speaking in class).</li>'}</ul>
    </details>
  </div>`).join("");

  $("lessons").querySelectorAll("[data-l]").forEach((b) => {
    b.onclick = async () => {
      const ok = await showModal({
        title: `Delete "${b.dataset.lt}"?`,
        bodyHtml: `<p class="muted">Students will no longer see this lesson in Class mode.</p>`,
        confirmLabel: "Delete lesson",
        confirmClass: "danger",
        cancelLabel: "Cancel",
      });
      if (!ok) return;
      try { await api(`/api/lessons/${b.dataset.l}`, { method: "DELETE" }); toast("Lesson deleted."); loadLessons(); }
      catch (e) { handleAuthErr(e); }
    };
  });
}

boot();
