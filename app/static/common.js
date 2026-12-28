// Shared helpers: API calls, theme toggle, accessible modals/toasts, speech output, microphone recorder.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function initials(name) {
  const parts = String(name || "?").trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || "?";
}

function fmtTime(secs) {
  const s = Math.max(0, Math.floor(secs || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

// ---------- Theme (Warm Classroom Light default, High-Contrast Dark optional) ----------
function applyTheme(theme) {
  const t = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", t);
  const btn = $("themeToggle");
  if (btn) {
    btn.textContent = t === "dark" ? "Light mode" : "High contrast";
    btn.setAttribute("aria-pressed", String(t === "dark"));
  }
}
function initTheme() {
  let saved = "light";
  try { saved = localStorage.getItem("mb_theme") || "light"; } catch (e) { /* ignore */ }
  applyTheme(saved);
  const btn = $("themeToggle");
  if (btn) {
    btn.onclick = () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      try { localStorage.setItem("mb_theme", next); } catch (e) { /* ignore */ }
      applyTheme(next);
    };
  }
}

// ---------- API ----------
async function api(path, opts = {}) {
  const r = await fetch(path, { credentials: "same-origin", ...opts });
  let body = null;
  try { body = await r.json(); } catch (e) { /* non-JSON */ }
  if (!r.ok) {
    const err = new Error((body && (body.detail?.[0]?.msg || body.detail)) || r.statusText || "Request failed");
    err.status = r.status;
    throw err;
  }
  return body;
}
const post = (p, data) => api(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data || {}) });

// ---------- Toast notifications ----------
function toast(msg, kind = "ok") {
  let wrap = $("toastWrap");
  if (!wrap) {
    wrap = document.createElement("div");
    wrap.id = "toastWrap";
    wrap.className = "toast-wrap";
    wrap.setAttribute("aria-live", "polite");
    document.body.appendChild(wrap);
  }
  const el = document.createElement("div");
  el.className = "toast" + (kind === "err" ? " err-toast" : "");
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => { el.remove(); }, 4500);
}

// ---------- Accessible Modal (replaces browser alert/confirm) ----------
function showModal({ title, bodyHtml, confirmLabel = "OK", confirmClass = "", cancelLabel = null, onOpen = null }) {
  return new Promise((resolve) => {
    const prevFocus = document.activeElement;
    const backdrop = document.createElement("div");
    backdrop.className = "modal-backdrop";
    backdrop.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="mTitle">
      <h3 id="mTitle">${esc(title)}</h3>
      <div id="mBody">${bodyHtml}</div>
      <div class="modal-actions">
        ${cancelLabel ? `<button class="sec small" type="button" id="mCancel">${esc(cancelLabel)}</button>` : ""}
        <button class="${esc(confirmClass)} small" type="button" id="mOk">${esc(confirmLabel)}</button>
      </div>
    </div>`;
    document.body.appendChild(backdrop);

    const close = (val) => {
      document.removeEventListener("keydown", onKey);
      backdrop.remove();
      if (prevFocus && typeof prevFocus.focus === "function") prevFocus.focus();
      resolve(val);
    };
    const onKey = (e) => {
      if (e.key === "Escape") close(false);
    };
    document.addEventListener("keydown", onKey);
    backdrop.onclick = (e) => { if (e.target === backdrop) close(false); };
    const okBtn = backdrop.querySelector("#mOk");
    const cancelBtn = backdrop.querySelector("#mCancel");
    okBtn.onclick = () => close(true);
    if (cancelBtn) cancelBtn.onclick = () => close(false);
    if (onOpen) onOpen(backdrop);
    (cancelBtn || okBtn).focus();
  });
}

// ---------- Speech synthesis ----------
function speak(text, onEnd) {
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.95;
    if (onEnd) { u.onend = onEnd; u.onerror = onEnd; }
    speechSynthesis.speak(u);
  } catch (e) { if (onEnd) onEnd(); }
}

// ---------- Equalizer helper (15-bar reactive voice waveform) ----------
function setEqLevel(eqId, level, live) {
  const el = $(eqId);
  if (!el) return;
  el.classList.toggle("live", !!live);
  const bars = el.querySelectorAll("span");
  const mid = (bars.length - 1) / 2;
  const effective = live ? Math.max(0.14, level) : 0;
  bars.forEach((b, i) => {
    const dist = 1 - Math.abs(i - mid) / Math.max(1, mid + 0.5);
    const wave = live ? (0.65 + 0.35 * Math.sin(Date.now() / 140 + i * 0.85)) : 0;
    const h = live ? Math.max(6, Math.round(6 + effective * 26 * (0.45 + 0.55 * dist) * wave)) : 6;
    b.style.height = h + "px";
  });
}

// ---------- Microphone recorder ----------
class Recorder {
  constructor(onLevel, onTick) {
    this.onLevel = onLevel;
    this.onTick = onTick;
    this.rec = null;
    this.chunks = [];
    this.stream = null;
    this.ctx = null;
    this.timer = null;
    this.raf = null;
    this.startedAt = 0;
    this._stopped = false;
  }
  get active() { return !this._stopped && !!this.rec && this.rec.state === "recording"; }
  async start() {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("This browser cannot use the microphone. Use Chrome or Edge, and open the site over https.");
    }
    this._stopped = false;
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    if (this._stopped) {
      this.stream.getTracks().forEach((t) => t.stop());
      throw new Error("Recording cancelled.");
    }
    this.chunks = [];
    this.rec = new MediaRecorder(this.stream);
    this.rec.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
    this.startedAt = Date.now();
    if (this.onTick) {
      this.onTick(0);
      this.timer = setInterval(() => {
        if (!this.active) return;
        this.onTick((Date.now() - this.startedAt) / 1000);
      }, 250);
    }
    try {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (this.ctx.state === "suspended") await this.ctx.resume();
      const an = this.ctx.createAnalyser();
      an.fftSize = 512;
      an.smoothingTimeConstant = 0.7;
      this.ctx.createMediaStreamSource(this.stream).connect(an);
      const buf = new Uint8Array(an.fftSize);
      const tick = () => {
        if (!this.active) return;
        an.getByteTimeDomainData(buf);
        let m = 0;
        for (const v of buf) m = Math.max(m, Math.abs(v - 128));
        const boosted = Math.min(1, Math.pow(m / 26, 0.72));
        this.onLevel && this.onLevel(boosted, true);
        this.raf = requestAnimationFrame(tick);
      };
      this.rec.start();
      tick();
    } catch (e) {
      this.rec.start();
    }
  }
  abort() {
    this._stopped = true;
    if (this.timer) { clearInterval(this.timer); this.timer = null; }
    if (this.raf) { cancelAnimationFrame(this.raf); this.raf = null; }
    try { if (this.rec && this.rec.state === "recording") this.rec.stop(); } catch (e) { /* ignore */ }
    try { if (this.stream) this.stream.getTracks().forEach((t) => t.stop()); } catch (e) { /* ignore */ }
    try { if (this.ctx) this.ctx.close(); } catch (e) { /* ignore */ }
    this.onLevel && this.onLevel(0, false);
  }
  stop() {
    this._stopped = true;
    if (this.timer) { clearInterval(this.timer); this.timer = null; }
    if (this.raf) { cancelAnimationFrame(this.raf); this.raf = null; }
    return new Promise((resolve) => {
      if (!this.rec || this.rec.state !== "recording") {
        try { if (this.stream) this.stream.getTracks().forEach((t) => t.stop()); } catch (e) { /* ignore */ }
        try { if (this.ctx) this.ctx.close(); } catch (e) { /* ignore */ }
        this.onLevel && this.onLevel(0, false);
        resolve(new Blob(this.chunks, { type: "audio/webm" }));
        return;
      }
      this.rec.onstop = () => {
        this.stream.getTracks().forEach((t) => t.stop());
        try { this.ctx && this.ctx.close(); } catch (e) { /* ignore */ }
        this.onLevel && this.onLevel(0, false);
        resolve(new Blob(this.chunks, { type: this.rec.mimeType || "audio/webm" }));
      };
      this.rec.stop();
    });
  }
}

function micError(e) {
  if (e && e.name === "NotAllowedError") return "Microphone is blocked. Allow it in the browser address bar, then try again.";
  if (e && e.name === "NotFoundError") return "No microphone was found.";
  return e?.message || "Could not use the microphone.";
}

initTheme();
