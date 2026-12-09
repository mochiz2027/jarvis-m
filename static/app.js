/* ========================================================
   AI 비서 시연 // MOZZIZ HQ YouTube Command Bridge Engine
   ======================================================== */

const MODE_META = {
  normal: {
    label: "일반 비서",
    badge: "GENERAL",
    placeholder: '시연에게 주제나 명령을 입력하세요... (예: ChatGPT 업무활용 쇼츠 대본 써줘)',
  },
  script: {
    label: "대본 생성",
    badge: "SCRIPT",
    placeholder: '[대본 모드] 영상 주제를 입력하세요... (예: 초보자용 Claude 활용법 60초 쇼츠)',
  },
  voice: {
    label: "음성 제작",
    badge: "VOICE TTS",
    placeholder: '[음성 모드] 시연 목소리로 읽을 나레이션 주제나 문장을 입력하세요...',
  },
  image: {
    label: "이미지·썸네일",
    badge: "COMFYUI IMG",
    placeholder: '[이미지 모드] 썸네일/장면 주제를 입력하세요... (ComfyUI 영문 프롬프트 + 카피 생성)',
  },
  video: {
    label: "영상·자막스펙",
    badge: "VIDEO SPEC",
    placeholder: '[영상 모드] 컷 편집·B-Roll·자막(SRT) 구성을 짤 영상 주제를 입력하세요...',
  },
};

const state = {
  history: [],
  schedule: [],
  lastAssistantItem: null,
  productionMode: "normal", // normal | script | voice | image | video
  voiceEnabled: true,
  sfxEnabled: true,
  warpOn: false,
  sceneIndex: 0, // 0: orbit, 1: milkyway, 2: nebula, 3: warp
  scenes: [
    { key: "orbit", label: "EARTH ORBIT", short: "ORBIT", warp: false },
    { key: "milkyway", label: "DEEP MILKY WAY", short: "GALAXY", warp: false },
    { key: "nebula", label: "NEBULA CORE", short: "NEBULA", warp: false },
    { key: "milkyway", label: "WARP DRIVE", short: "WARP!", warp: true },
  ],
  model: "qwen3.5:2b",
  busy: false,
  recording: false,
  wakeEnabled: false,
  awaitingCommand: false,
  speaking: false,
  dispatchCount: 0,
};

// DOM references
const el = {
  spaceCanvas: document.getElementById("spaceCanvas"),
  radarCanvas: document.getElementById("radarCanvas"),
  spectrumCanvas: document.getElementById("spectrumCanvas"),
  orbitalCanvas: document.getElementById("orbitalCanvas"),
  micWaveCanvas: document.getElementById("micWaveCanvas"),
  scanWave: document.getElementById("scanWave"),
  chatFeed: document.getElementById("chatFeed"),
  sysLog: document.getElementById("sysLog"),
  commandInput: document.getElementById("commandInput"),
  btnSend: document.getElementById("btnSend"),
  btnWake: document.getElementById("btnWake"),
  wakeText: document.getElementById("wakeText"),
  btnMic: document.getElementById("btnMic"),
  micIcon: document.getElementById("micIcon"),
  micText: document.getElementById("micText"),
  arcReactor: document.getElementById("arcReactor"),
  coreStateText: document.getElementById("coreStateText"),
  activeModeBadge: document.getElementById("activeModeBadge"),
  activeModelBadge: document.getElementById("activeModelBadge"),
  modelButtons: document.getElementById("modelButtons"),
  pillJarvis: document.getElementById("pillJarvis"),
  pillHQ: document.getElementById("pillHQ"),
  pillWake: document.getElementById("pillWake"),
  pillVoice: document.getElementById("pillVoice"),
  pillMode: document.getElementById("pillMode"),
  hudClock: document.getElementById("hudClock"),
  hudDispatchCount: document.getElementById("hudDispatchCount"),
  sceneBadge: document.getElementById("sceneBadge"),
  valLatency: document.getElementById("valLatency"),
  valPipeline: document.getElementById("valPipeline"),
  voicePlayer: document.getElementById("voicePlayer"),
  // Schedule
  scheduleList: document.getElementById("scheduleList"),
  scheduleProgress: document.getElementById("scheduleProgress"),
  scheduleForm: document.getElementById("scheduleForm"),
  schTime: document.getElementById("schTime"),
  schCategory: document.getElementById("schCategory"),
  schTitle: document.getElementById("schTitle"),
  // External Node badges
  nodeJarvis: document.getElementById("nodeJarvis"),
  nodeHQ: document.getElementById("nodeHQ"),
  nodeComfy: document.getElementById("nodeComfy"),
  nodeTTS: document.getElementById("nodeTTS"),
  // Production mode switches
  btnModeScript: document.getElementById("btnModeScript"),
  btnModeVoice: document.getElementById("btnModeVoice"),
  btnModeImage: document.getElementById("btnModeImage"),
  btnModeVideo: document.getElementById("btnModeVideo"),
  stateScript: document.getElementById("stateScript"),
  stateVoiceMode: document.getElementById("stateVoiceMode"),
  stateImage: document.getElementById("stateImage"),
  stateVideo: document.getElementById("stateVideo"),
  // Macros
  btnMacroSchedule: document.getElementById("btnMacroSchedule"),
  btnMacroShorts: document.getElementById("btnMacroShorts"),
  btnMacroLongform: document.getElementById("btnMacroLongform"),
  btnMacroDispatch: document.getElementById("btnMacroDispatch"),
  // Right deck
  btnVoice: document.getElementById("btnVoice"),
  btnSfx: document.getElementById("btnSfx"),
  btnWarpScene: document.getElementById("btnWarpScene"),
  btnClear: document.getElementById("btnClear"),
  stateVoice: document.getElementById("stateVoice"),
  stateSfx: document.getElementById("stateSfx"),
  stateScene: document.getElementById("stateScene"),
};

// ========================================================
// 1. Synthesized Sci-Fi Console Sound Effects (Web Audio)
// ========================================================
let audioCtx = null;
function getAudioCtx() {
  if (!audioCtx) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (Ctx) audioCtx = new Ctx();
  }
  if (audioCtx && audioCtx.state === "suspended") audioCtx.resume();
  return audioCtx;
}

function playSfx(type = "click") {
  if (!state.sfxEnabled) return;
  const ctx = getAudioCtx();
  if (!ctx) return;

  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.connect(gain);
  gain.connect(ctx.destination);

  if (type === "click") {
    osc.type = "triangle";
    osc.frequency.setValueAtTime(760, now);
    osc.frequency.exponentialRampToValueAtTime(340, now + 0.06);
    gain.gain.setValueAtTime(0.08, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.065);
    osc.start(now);
    osc.stop(now + 0.07);
  } else if (type === "warp") {
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(110, now);
    osc.frequency.exponentialRampToValueAtTime(520, now + 0.42);
    gain.gain.setValueAtTime(0.06, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.46);
    osc.start(now);
    osc.stop(now + 0.48);
  } else if (type === "dispatch") {
    osc.type = "sine";
    osc.frequency.setValueAtTime(440, now);
    osc.frequency.setValueAtTime(660, now + 0.09);
    osc.frequency.setValueAtTime(880, now + 0.18);
    gain.gain.setValueAtTime(0.08, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.34);
    osc.start(now);
    osc.stop(now + 0.36);
  } else if (type === "mic") {
    osc.type = "sine";
    osc.frequency.setValueAtTime(560, now);
    osc.frequency.exponentialRampToValueAtTime(880, now + 0.1);
    gain.gain.setValueAtTime(0.08, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
    osc.start(now);
    osc.stop(now + 0.13);
  } else if (type === "wake") {
    osc.type = "sine";
    osc.frequency.setValueAtTime(523.25, now);
    osc.frequency.setValueAtTime(659.25, now + 0.08);
    osc.frequency.setValueAtTime(783.99, now + 0.16);
    gain.gain.setValueAtTime(0.09, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.34);
    osc.start(now);
    osc.stop(now + 0.36);
  }
}

// ========================================================
// 2. System Log & Visual Pulse Helpers
// ========================================================
function pushLog(text) {
  const ts = new Date().toTimeString().slice(0, 8);
  const line = document.createElement("div");
  line.textContent = `[${ts}] ${text}`;
  el.sysLog.appendChild(line);
  el.sysLog.scrollTop = el.sysLog.scrollHeight;
  while (el.sysLog.children.length > 40) el.sysLog.removeChild(el.sysLog.firstChild);
}

function pulseScanWave() {
  el.scanWave.classList.remove("scanning");
  void el.scanWave.offsetWidth;
  el.scanWave.classList.add("scanning");
}

// ========================================================
// 3. Deep Space Viewport Canvas
// ========================================================
const spaceCtx = el.spaceCanvas.getContext("2d");
const stars = [];
const STAR_COUNT = 240;

function resizeSpaceCanvas() {
  el.spaceCanvas.width = window.innerWidth;
  el.spaceCanvas.height = window.innerHeight;
}
window.addEventListener("resize", resizeSpaceCanvas);
resizeSpaceCanvas();

for (let i = 0; i < STAR_COUNT; i++) {
  stars.push({
    x: (Math.random() - 0.5) * 2000,
    y: (Math.random() - 0.5) * 1400,
    z: Math.random() * 1400 + 80,
    color: i % 5 === 0 ? "#bae6fd" : i % 9 === 0 ? "#fde68a" : "#ffffff",
  });
}

let frameT = 0;
function drawSpace() {
  const w = el.spaceCanvas.width;
  const h = el.spaceCanvas.height;
  const cx = w * 0.5;
  const cy = h * 0.42;
  frameT += 0.012;

  const sc = state.scenes[state.sceneIndex];
  const bg = spaceCtx.createLinearGradient(0, 0, 0, h);
  if (sc.key === "nebula") {
    bg.addColorStop(0, "#030512");
    bg.addColorStop(0.5, "#0d1030");
    bg.addColorStop(1, "#030611");
  } else {
    bg.addColorStop(0, "#01030a");
    bg.addColorStop(0.55, "#040b1d");
    bg.addColorStop(1, "#02050d");
  }
  spaceCtx.fillStyle = bg;
  spaceCtx.fillRect(0, 0, w, h);

  spaceCtx.save();
  spaceCtx.translate(cx, cy);
  spaceCtx.rotate(-0.38);
  const neb = spaceCtx.createRadialGradient(0, 0, 20, 0, 0, w * 0.55);
  if (sc.key === "nebula") {
    neb.addColorStop(0, "rgba(56, 232, 255, 0.34)");
    neb.addColorStop(0.35, "rgba(99, 102, 241, 0.22)");
    neb.addColorStop(1, "rgba(0,0,0,0)");
  } else if (sc.key === "milkyway") {
    neb.addColorStop(0, "rgba(186, 230, 253, 0.28)");
    neb.addColorStop(0.4, "rgba(56, 189, 248, 0.14)");
    neb.addColorStop(1, "rgba(0,0,0,0)");
  } else {
    neb.addColorStop(0, "rgba(56, 189, 248, 0.14)");
    neb.addColorStop(0.5, "rgba(30, 64, 175, 0.08)");
    neb.addColorStop(1, "rgba(0,0,0,0)");
  }
  spaceCtx.fillStyle = neb;
  spaceCtx.scale(1.6, 0.42);
  spaceCtx.beginPath();
  spaceCtx.arc(0, 0, w * 0.52, 0, Math.PI * 2);
  spaceCtx.fill();
  spaceCtx.restore();

  const speed = state.warpOn ? 34 : 2.0;
  for (const s of stars) {
    const prevZ = s.z;
    s.z -= speed;
    if (s.z <= 20) {
      s.x = (Math.random() - 0.5) * 2000;
      s.y = (Math.random() - 0.5) * 1400;
      s.z = 1450;
      continue;
    }

    const sx = (s.x / s.z) * 460 + cx;
    const sy = (s.y / s.z) * 460 + cy;
    const px = (s.x / prevZ) * 460 + cx;
    const py = (s.y / prevZ) * 460 + cy;
    if (sx < -50 || sx > w + 50 || sy < -50 || sy > h + 50) continue;

    const size = Math.max(0.6, (1 - s.z / 1500) * (state.warpOn ? 2.6 : 2.0));
    const alpha = Math.min(1, (1 - s.z / 1500) * 1.15);

    if (state.warpOn) {
      spaceCtx.strokeStyle = `rgba(186, 238, 255, ${alpha})`;
      spaceCtx.lineWidth = size;
      spaceCtx.beginPath();
      spaceCtx.moveTo(px, py);
      spaceCtx.lineTo(sx, sy);
      spaceCtx.stroke();
    } else {
      spaceCtx.fillStyle = s.color;
      spaceCtx.globalAlpha = alpha;
      spaceCtx.beginPath();
      spaceCtx.arc(sx, sy, size, 0, Math.PI * 2);
      spaceCtx.fill();
      spaceCtx.globalAlpha = 1;
    }
  }

  if (sc.key === "orbit") {
    const radius = Math.max(w * 0.95, 920);
    const py = h * 0.72 + radius;
    const atmos = spaceCtx.createRadialGradient(cx, py, radius - 45, cx, py, radius + 75);
    atmos.addColorStop(0, "rgba(10, 28, 66, 0.96)");
    atmos.addColorStop(0.55, "rgba(28, 128, 230, 0.65)");
    atmos.addColorStop(0.75, "rgba(96, 224, 255, 0.42)");
    atmos.addColorStop(1, "rgba(0, 0, 0, 0)");
    spaceCtx.fillStyle = atmos;
    spaceCtx.beginPath();
    spaceCtx.arc(cx, py, radius + 75, Math.PI * 1.15, Math.PI * 1.85);
    spaceCtx.fill();

    const mx = w * 0.64;
    const my = h * 0.21;
    const moonGrad = spaceCtx.createRadialGradient(mx - 10, my - 10, 4, mx, my, 30);
    moonGrad.addColorStop(0, "rgba(226, 232, 240, 0.78)");
    moonGrad.addColorStop(0.65, "rgba(100, 116, 139, 0.42)");
    moonGrad.addColorStop(1, "rgba(15, 23, 42, 0.05)");
    spaceCtx.fillStyle = moonGrad;
    spaceCtx.beginPath();
    spaceCtx.arc(mx, my, 30, 0, Math.PI * 2);
    spaceCtx.fill();
  } else if (sc.key === "nebula") {
    const flare = spaceCtx.createRadialGradient(cx, cy, 4, cx, cy, 175);
    flare.addColorStop(0, "rgba(255, 255, 255, 0.85)");
    flare.addColorStop(0.2, "rgba(56, 232, 255, 0.42)");
    flare.addColorStop(1, "rgba(0, 0, 0, 0)");
    spaceCtx.fillStyle = flare;
    spaceCtx.beginPath();
    spaceCtx.arc(cx, cy, 175, 0, Math.PI * 2);
    spaceCtx.fill();
  }

  requestAnimationFrame(drawSpace);
}
drawSpace();

// ========================================================
// 4. Compact Radar, Spectrum & Orbital Holo Canvases
// ========================================================
const radarCtx = el.radarCanvas.getContext("2d");
const specCtx = el.spectrumCanvas.getContext("2d");
const orbCtx = el.orbitalCanvas.getContext("2d");
let radarAngle = 0;

function drawHudCanvases() {
  const accent = state.warpOn ? "#ffb020" : "#38e8ff";

  // Compact Radar
  const rw = el.radarCanvas.width;
  const rh = el.radarCanvas.height;
  const rcx = rw / 2;
  const rcy = rh / 2;
  const maxR = rw * 0.44;
  radarCtx.clearRect(0, 0, rw, rh);
  radarCtx.strokeStyle = "rgba(56, 232, 255, 0.3)";
  radarCtx.lineWidth = 1;
  [0.45, 0.95].forEach((f) => {
    radarCtx.beginPath();
    radarCtx.arc(rcx, rcy, maxR * f, 0, Math.PI * 2);
    radarCtx.stroke();
  });
  radarAngle += state.warpOn ? 0.065 : 0.03;
  radarCtx.save();
  radarCtx.translate(rcx, rcy);
  radarCtx.rotate(radarAngle);
  radarCtx.strokeStyle = accent;
  radarCtx.lineWidth = 1.8;
  radarCtx.beginPath();
  radarCtx.moveTo(0, 0);
  radarCtx.lineTo(maxR, 0);
  radarCtx.stroke();
  radarCtx.restore();

  // Spectrum
  const sw = el.spectrumCanvas.width;
  const sh = el.spectrumCanvas.height;
  specCtx.clearRect(0, 0, sw, sh);
  specCtx.strokeStyle = accent;
  specCtx.lineWidth = 1.5;
  specCtx.beginPath();
  const amp = state.busy ? 13 : state.speaking ? 11 : 6;
  for (let x = 0; x < sw; x += 4) {
    const y =
      sh * 0.52 +
      Math.sin(x * 0.08 + frameT * 5) * amp * Math.sin((x / sw) * Math.PI);
    if (x === 0) specCtx.moveTo(x, y);
    else specCtx.lineTo(x, y);
  }
  specCtx.stroke();

  // Orbital Holo
  const ow = el.orbitalCanvas.width;
  const oh = el.orbitalCanvas.height;
  const ocx = ow / 2;
  const ocy = oh / 2;
  orbCtx.clearRect(0, 0, ow, oh);
  orbCtx.strokeStyle = "rgba(56, 232, 255, 0.34)";
  orbCtx.lineWidth = 1;
  [1, 0.68].forEach((scale, idx) => {
    orbCtx.save();
    orbCtx.translate(ocx, ocy);
    orbCtx.rotate(-0.18 + idx * 0.1);
    orbCtx.beginPath();
    orbCtx.ellipse(0, 0, 82 * scale, 22 * scale, 0, 0, Math.PI * 2);
    orbCtx.stroke();
    const ang = frameT * (1.3 + idx * 0.8) + idx * 2;
    orbCtx.fillStyle = accent;
    orbCtx.beginPath();
    orbCtx.arc(Math.cos(ang) * 82 * scale, Math.sin(ang) * 22 * scale, 2.4, 0, Math.PI * 2);
    orbCtx.fill();
    orbCtx.restore();
  });
  const sphere = orbCtx.createRadialGradient(ocx - 6, ocy - 6, 2, ocx, ocy, 19);
  sphere.addColorStop(0, "#ffffff");
  sphere.addColorStop(0.35, accent);
  sphere.addColorStop(1, "rgba(15, 23, 42, 0.15)");
  orbCtx.fillStyle = sphere;
  orbCtx.beginPath();
  orbCtx.arc(ocx, ocy, 19, 0, Math.PI * 2);
  orbCtx.fill();

  requestAnimationFrame(drawHudCanvases);
}
drawHudCanvases();

setInterval(() => {
  el.hudClock.textContent = new Date().toTimeString().slice(0, 8);
}, 500);

// ========================================================
// 5. 오늘의 일정 (Today's Schedule CRUD)
// ========================================================
function renderSchedule() {
  const items = state.schedule;
  const doneCount = items.filter((i) => i.done).length;
  el.scheduleProgress.textContent = `${doneCount} / ${items.length} DONE`;

  el.scheduleList.innerHTML = "";
  if (!items.length) {
    el.scheduleList.innerHTML = `<div style="font-size:0.74rem;color:#7ea3c4;text-align:center;padding:16px 4px;">등록된 오늘 일정이 없습니다.</div>`;
    return;
  }

  items.forEach((it) => {
    const row = document.createElement("div");
    row.className = `sch-item ${it.done ? "done" : ""}`;

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.className = "sch-check";
    cb.checked = !!it.done;
    cb.onchange = async () => {
      playSfx("click");
      const r = await fetch(`/api/schedule/${it.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ done: cb.checked }),
      });
      const d = await r.json();
      if (d.items) {
        state.schedule = d.items;
        renderSchedule();
        pushLog(`SCHEDULE ${cb.checked ? "DONE" : "OPEN"}: ${it.title.slice(0, 18)}`);
      }
    };

    const info = document.createElement("div");
    info.className = "sch-info";
    info.innerHTML = `
      <div class="sch-top">
        <span class="sch-time">${escapeHtml(it.time || "")}</span>
        <span class="sch-cat cat-${escapeHtml(it.category || "일정")}">${escapeHtml(it.category || "일정")}</span>
      </div>
      <div class="sch-title-text">${escapeHtml(it.title || "")}</div>
    `;

    const del = document.createElement("button");
    del.className = "sch-del";
    del.textContent = "✕";
    del.title = "삭제";
    del.onclick = async () => {
      playSfx("click");
      const r = await fetch(`/api/schedule/${it.id}`, { method: "DELETE" });
      const d = await r.json();
      if (d.items) {
        state.schedule = d.items;
        renderSchedule();
      }
    };

    row.appendChild(cb);
    row.appendChild(info);
    row.appendChild(del);
    el.scheduleList.appendChild(row);
  });
}

async function loadSchedule() {
  try {
    const r = await fetch("/api/schedule");
    const d = await r.json();
    state.schedule = d.items || [];
    renderSchedule();
  } catch (err) {
    pushLog(`SCH LOAD ERR: ${err.message}`);
  }
}

el.scheduleForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = el.schTitle.value.trim();
  if (!title) return;
  playSfx("click");
  try {
    const r = await fetch("/api/schedule", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        time: el.schTime.value.trim() || "15:00",
        category: el.schCategory.value,
        title,
      }),
    });
    const d = await r.json();
    if (d.items) {
      state.schedule = d.items;
      el.schTitle.value = "";
      renderSchedule();
      pushLog(`SCHEDULE ADDED: ${title.slice(0, 20)}`);
    }
  } catch (err) {
    pushLog(`SCH ADD ERR: ${err.message}`);
  }
});

// ========================================================
// 6. Production Mode Switching (대본 / 음성 / 이미지 / 영상)
// ========================================================
function setProductionMode(mode) {
  const next = state.productionMode === mode ? "normal" : mode;
  state.productionMode = next;
  const meta = MODE_META[next];

  el.activeModeBadge.textContent = meta.badge;
  el.pillMode.textContent = `모드: ${meta.label}`;
  el.commandInput.placeholder = meta.placeholder;
  el.valPipeline.textContent = meta.badge;

  const map = [
    ["script", el.btnModeScript, el.stateScript],
    ["voice", el.btnModeVoice, el.stateVoiceMode],
    ["image", el.btnModeImage, el.stateImage],
    ["video", el.btnModeVideo, el.stateVideo],
  ];
  map.forEach(([key, btn, stEl]) => {
    const active = next === key;
    btn.classList.toggle("active", active);
    stEl.textContent = active ? "ACTIVE" : "READY";
  });

  playSfx("click");
  pushLog(`PRODUCTION MODE -> ${meta.badge}`);
}

el.btnModeScript.addEventListener("click", () => setProductionMode("script"));
el.btnModeVoice.addEventListener("click", () => setProductionMode("voice"));
el.btnModeImage.addEventListener("click", () => setProductionMode("image"));
el.btnModeVideo.addEventListener("click", () => setProductionMode("video"));

// ========================================================
// 7. MOZZIZ HQ Dispatch & WAV Download
// ========================================================
function downloadBase64Wav(b64, filename = "siyeon_narration.wav") {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const blob = new Blob([bytes], { type: "audio/wav" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function dispatchToHQ(item) {
  if (!item || !item.content) {
    appendMessage("assistant", "⚠️ 전송할 작업물이 아직 없습니다. 먼저 대본·음성·이미지·영상 중 하나를 생성해 주세요.");
    return;
  }
  playSfx("dispatch");
  pulseScanWave();
  try {
    const r = await fetch("/api/dispatch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        category: item.mode || state.productionMode || "script",
        title: `시연 생성 [${(item.mode || "general").toUpperCase()}]`,
        content: item.content,
        model: item.model || state.model,
        metadata: { has_audio: !!item.audioBase64 },
      }),
    });
    const d = await r.json();
    state.dispatchCount += 1;
    el.hudDispatchCount.textContent = `${state.dispatchCount} PKT`;

    if (d.status === "live_dispatched") {
      pushLog(`HQ LIVE DISPATCH OK (${d.dispatch_id})`);
      appendMessage("assistant", `🚀 **MOZZIZ HQ(:8787) 실시간 전송 완료!**\n- 패킷 ID: \`${d.dispatch_id}\`\n- 로컬 백업: \`${d.saved_file}\``);
    } else {
      pushLog(`HQ QUEUED LOCAL (${d.dispatch_id})`);
      appendMessage("assistant", `📦 **MOZZIZ HQ 연동 패킷 저장 완료** *(현재 HQ :8787 오프라인 → 로컬 자료창고 대기열에 저장됨)*\n- 패킷 ID: \`${d.dispatch_id}\`\n- 저장 경로: \`${d.saved_file}\``);
    }
  } catch (err) {
    pushLog(`DISPATCH ERR: ${err.message}`);
  }
}

// ========================================================
// 8. Chat Rendering & Voice Playback
// ========================================================
function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function formatMessageHtml(text) {
  let html = escapeHtml(text);
  html = html.replace(/```([\s\S]*?)```/g, (_, code) => `<pre><code>${code.trim()}</code></pre>`);
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  return html;
}

function playBase64Wav(b64, onComplete = null) {
  if (!b64) {
    if (onComplete) onComplete();
    return;
  }
  el.voicePlayer.src = `data:audio/wav;base64,${b64}`;
  state.speaking = true;
  pauseWakeForSpeech();
  el.arcReactor.classList.add("speaking");
  const finish = () => {
    state.speaking = false;
    el.arcReactor.classList.remove("speaking");
    resumeWakeAfterSpeech();
    if (onComplete) onComplete();
  };
  el.voicePlayer.onended = finish;
  el.voicePlayer.onerror = finish;
  el.voicePlayer.play().catch(finish);
}

function appendMessage(role, content, meta = {}) {
  const welcome = el.chatFeed.querySelector(".welcome-holo");
  if (welcome) welcome.remove();

  const card = document.createElement("div");
  card.className = `msg-card ${role}`;

  const header = document.createElement("div");
  header.className = "msg-meta";
  const who = role === "user" ? "👨‍🚀 함장" : "🛸 AI 비서 시연";
  const tag = meta.mode && meta.mode !== "normal" ? ` · ${meta.mode.toUpperCase()}` : "";
  header.innerHTML = `<span>${who}${tag}${meta.model ? ` · ${meta.model}` : ""}</span>`;

  if (role === "assistant") {
    const actions = document.createElement("div");
    actions.className = "msg-actions";

    const replay = document.createElement("button");
    replay.className = "replay-btn";
    replay.textContent = "🔊 재생";
    replay.onclick = async () => {
      playSfx("click");
      if (meta.audioBase64) {
        playBase64Wav(meta.audioBase64);
      } else {
        replay.textContent = "합성중...";
        try {
          const r = await fetch("/api/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: content }),
          });
          const d = await r.json();
          if (d.audio_base64) {
            meta.audioBase64 = d.audio_base64;
            playBase64Wav(d.audio_base64);
          }
        } catch (err) {
          pushLog(`TTS ERR: ${err.message}`);
        } finally {
          replay.textContent = "🔊 재생";
        }
      }
    };
    actions.appendChild(replay);

    if (meta.audioBase64) {
      const dl = document.createElement("button");
      dl.className = "replay-btn";
      dl.textContent = "💾 WAV";
      dl.onclick = () => {
        playSfx("click");
        downloadBase64Wav(meta.audioBase64, `siyeon_${Date.now()}.wav`);
      };
      actions.appendChild(dl);
    }

    const hqBtn = document.createElement("button");
    hqBtn.className = "replay-btn hq-btn";
    hqBtn.textContent = "🚀 HQ전송";
    hqBtn.onclick = () =>
      dispatchToHQ({
        content,
        mode: meta.mode || state.productionMode,
        model: meta.model || state.model,
        audioBase64: meta.audioBase64,
      });
    actions.appendChild(hqBtn);

    header.appendChild(actions);
  }

  const body = document.createElement("div");
  body.className = "msg-body";
  body.innerHTML = formatMessageHtml(content);

  card.appendChild(header);
  card.appendChild(body);
  el.chatFeed.appendChild(card);
  el.chatFeed.scrollTop = el.chatFeed.scrollHeight;
}

async function sendCommand(text, overrideMode = null) {
  const prompt = (text || "").trim();
  if (!prompt || state.busy) return;

  const wakeParsed = parseWakePhrase(prompt);
  if (wakeParsed.matched && !wakeParsed.command) {
    await triggerSiyeonWake(wakeParsed.isWorkMode, prompt);
    return;
  }
  const effectivePrompt = wakeParsed.matched && wakeParsed.command ? wakeParsed.command : prompt;
  const activeMode = overrideMode || state.productionMode;

  state.busy = true;
  el.btnSend.disabled = true;
  el.arcReactor.classList.add("busy");
  el.coreStateText.textContent = `시연 [${MODE_META[activeMode].label}] 연산 중...`;
  playSfx("click");

  appendMessage("user", prompt);
  pushLog(`CMD [${activeMode.toUpperCase()}] > ${effectivePrompt.slice(0, 26)}`);

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: effectivePrompt,
        history: state.history,
        model: state.model,
        voice_enabled: state.voiceEnabled,
        mode: activeMode,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "API 오류");

    state.history.push({ role: "user", content: effectivePrompt });
    state.history.push({ role: "assistant", content: data.answer });

    const itemMeta = {
      engine: data.engine,
      model: data.model,
      mode: activeMode,
      audioBase64: data.audio_base64,
      content: data.answer,
    };
    state.lastAssistantItem = itemMeta;
    appendMessage("assistant", data.answer, itemMeta);

    const llmMs = data.latency_ms?.llm || 0;
    el.valLatency.textContent = `${llmMs} ms`;
    pushLog(`AI RX (${data.engine}, ${llmMs}ms)`);

    if (data.audio_base64) {
      el.coreStateText.textContent = "시연 음성 채널 송출 중...";
      playBase64Wav(data.audio_base64, () => {
        el.coreStateText.textContent = getIdleCoreText();
      });
    } else if (data.tts_error) {
      pushLog(`TTS WARN: ${data.tts_error}`);
    }
  } catch (err) {
    appendMessage("assistant", `⚠️ 통신 오류: ${err.message}`);
    pushLog(`COMM ERR: ${err.message}`);
  } finally {
    state.busy = false;
    el.btnSend.disabled = false;
    el.arcReactor.classList.remove("busy");
    if (!state.speaking) el.coreStateText.textContent = getIdleCoreText();
  }
}

// ========================================================
// 9. Wake Word Engine ("시연", "시연 일하자")
// ========================================================
const wakeAudioCache = {};
let wakeRecognition = null;
let wakeRestartTimer = null;
let awaitCmdTimer = null;
let lastWakeTimestamp = 0;

function getIdleCoreText() {
  if (state.awaitingCommand) return '✨ 시연이 듣고 있습니다... 지금 명령을 말씀하세요!';
  if (state.wakeEnabled) return '👂 호출 대기 중 · "시연" 또는 "시연 일하자"라고 불러보세요';
  return '시연 대기 중 · "시연" 또는 "시연 일하자"로 호출하세요';
}

function parseWakePhrase(raw) {
  const normalized = (raw || "").trim();
  const compact = normalized.replace(/\s+/g, "");
  const workMatch = normalized.match(/시연[아이어]?\s*일\s*하자(?:요)?(?:\s*(.*))?$/);
  if (workMatch) {
    return { matched: true, isWorkMode: true, command: (workMatch[1] || "").trim() };
  }
  const callMatch = normalized.match(/(?:^|\s)시연(?:아|이|님|야|어)?(?:[,!.\s]+(.*))?$/);
  if (callMatch || compact === "시연" || compact === "시연아") {
    return { matched: true, isWorkMode: false, command: (callMatch && callMatch[1] ? callMatch[1] : "").trim() };
  }
  return { matched: false, isWorkMode: false, command: "" };
}

function enterAwaitingCommandMode() {
  state.awaitingCommand = true;
  el.btnWake.classList.add("awake");
  el.wakeText.textContent = "명령 듣는중";
  el.pillWake.textContent = "● 시연 호출됨: 명령 대기";
  el.pillWake.className = "hud-pill warn";
  el.coreStateText.textContent = getIdleCoreText();
  if (awaitCmdTimer) clearTimeout(awaitCmdTimer);
  awaitCmdTimer = setTimeout(exitAwaitingCommandMode, 12000);
}

function exitAwaitingCommandMode() {
  state.awaitingCommand = false;
  if (awaitCmdTimer) {
    clearTimeout(awaitCmdTimer);
    awaitCmdTimer = null;
  }
  el.btnWake.classList.remove("awake");
  if (state.wakeEnabled) {
    el.wakeText.textContent = "대기 ON";
    el.pillWake.textContent = '● 호출 대기: "시연"';
    el.pillWake.className = "hud-pill online";
  } else {
    el.wakeText.textContent = "호출 대기";
    el.pillWake.textContent = "● 호출 대기: OFF";
    el.pillWake.className = "hud-pill";
  }
  if (!state.busy && !state.speaking) el.coreStateText.textContent = getIdleCoreText();
}

async function triggerSiyeonWake(isWorkMode, heardText) {
  const now = Date.now();
  if (now - lastWakeTimestamp < 1800) return;
  lastWakeTimestamp = now;

  playSfx("wake");
  pulseScanWave();

  const greetKey = isWorkMode ? "work" : "call";
  const greetText = isWorkMode
    ? "네 함장님, 시연입니다! 오늘 유튜브 제작 일정과 대본·음성·이미지·영상 작업 바로 시작할까요?"
    : "네 함장님, 시연입니다. 무엇을 도와드릴까요?";

  appendMessage("user", heardText || (isWorkMode ? "시연 일하자" : "시연"));
  pushLog(`WAKE -> ${isWorkMode ? "WORK MODE" : "STANDBY CALL"}`);

  let audioB64 = wakeAudioCache[greetKey] || "";
  if (!audioB64 && state.voiceEnabled) {
    try {
      const r = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: greetText }),
      });
      const d = await r.json();
      if (d.audio_base64) {
        audioB64 = d.audio_base64;
        wakeAudioCache[greetKey] = audioB64;
      }
    } catch (err) {
      pushLog(`WAKE TTS ERR: ${err.message}`);
    }
  }

  appendMessage("assistant", greetText, { model: "SIYEON", audioBase64: audioB64 });

  if (audioB64 && state.voiceEnabled) {
    el.coreStateText.textContent = "시연 응답 송출 중...";
    playBase64Wav(audioB64, () => {
      if (state.wakeEnabled) enterAwaitingCommandMode();
      else el.coreStateText.textContent = getIdleCoreText();
    });
  } else if (state.wakeEnabled) {
    enterAwaitingCommandMode();
  }
}

function pauseWakeForSpeech() {
  if (wakeRecognition) {
    try { wakeRecognition.stop(); } catch (_) {}
  }
}

function resumeWakeAfterSpeech() {
  if (!state.wakeEnabled || state.recording || state.speaking) return;
  if (wakeRestartTimer) clearTimeout(wakeRestartTimer);
  wakeRestartTimer = setTimeout(() => {
    if (state.wakeEnabled && !state.recording && !state.speaking) startWakeRecognitionLoop();
  }, 450);
}

function startWakeRecognitionLoop() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    pushLog("WEB SPEECH API NOT SUPPORTED");
    state.wakeEnabled = false;
    exitAwaitingCommandMode();
    return;
  }
  if (wakeRecognition) {
    try { wakeRecognition.onend = null; wakeRecognition.stop(); } catch (_) {}
  }
  wakeRecognition = new SpeechRec();
  wakeRecognition.lang = "ko-KR";
  wakeRecognition.continuous = true;
  wakeRecognition.interimResults = false;

  wakeRecognition.onresult = async (event) => {
    if (state.speaking || state.recording) return;
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (!event.results[i].isFinal) continue;
      const transcript = event.results[i][0].transcript.trim();
      if (!transcript) continue;
      pushLog(`HEARD: ${transcript.slice(0, 26)}`);
      const parsed = parseWakePhrase(transcript);
      if (parsed.matched) {
        if (parsed.command) {
          exitAwaitingCommandMode();
          playSfx("wake");
          await sendCommand(parsed.command);
        } else {
          await triggerSiyeonWake(parsed.isWorkMode, transcript);
        }
      } else if (state.awaitingCommand && !state.busy) {
        exitAwaitingCommandMode();
        await sendCommand(transcript);
      }
    }
  };

  wakeRecognition.onerror = (e) => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      state.wakeEnabled = false;
      el.btnWake.classList.remove("listening");
      exitAwaitingCommandMode();
    }
  };

  wakeRecognition.onend = () => {
    if (state.wakeEnabled && !state.speaking && !state.recording) {
      wakeRestartTimer = setTimeout(() => {
        if (state.wakeEnabled && !state.speaking && !state.recording) {
          try { wakeRecognition.start(); } catch (_) {}
        }
      }, 300);
    }
  };

  try { wakeRecognition.start(); } catch (_) {}
}

function toggleWakeListening() {
  state.wakeEnabled = !state.wakeEnabled;
  if (state.wakeEnabled) {
    playSfx("wake");
    el.btnWake.classList.add("listening");
    el.wakeText.textContent = "대기 ON";
    el.pillWake.textContent = '● 호출 대기: "시연"';
    el.pillWake.className = "hud-pill online";
    el.coreStateText.textContent = getIdleCoreText();
    pushLog('WAKE LISTENER ON ("시연" / "시연 일하자")');
    startWakeRecognitionLoop();
  } else {
    playSfx("click");
    el.btnWake.classList.remove("listening");
    if (wakeRestartTimer) clearTimeout(wakeRestartTimer);
    if (wakeRecognition) {
      try { wakeRecognition.onend = null; wakeRecognition.stop(); } catch (_) {}
      wakeRecognition = null;
    }
    exitAwaitingCommandMode();
    pushLog("WAKE LISTENER OFF");
  }
}

// ========================================================
// 10. Manual Mic PCM WAV Recorder
// ========================================================
let micStream = null, micAudioCtx = null, micProcessor = null, micAnalyser = null;
let micBuffers = [], micSampleRate = 16000, waveRaf = null;
const micWaveCtx = el.micWaveCanvas.getContext("2d");

function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (o, s) => { for (let i = 0; i < s.length; i++) view.setUint8(o + i, s.charCodeAt(i)); };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([view], { type: "audio/wav" });
}

function drawMicWave() {
  if (!state.recording || !micAnalyser) return;
  const data = new Uint8Array(micAnalyser.fftSize);
  micAnalyser.getByteTimeDomainData(data);
  const w = el.micWaveCanvas.width, h = el.micWaveCanvas.height;
  micWaveCtx.clearRect(0, 0, w, h);
  micWaveCtx.strokeStyle = "#ff4d6d";
  micWaveCtx.lineWidth = 2;
  micWaveCtx.beginPath();
  const slice = w / data.length;
  for (let i = 0; i < data.length; i++) {
    const y = ((data[i] / 128.0) * h) / 2;
    if (i === 0) micWaveCtx.moveTo(0, y);
    else micWaveCtx.lineTo(i * slice, y);
  }
  micWaveCtx.stroke();
  waveRaf = requestAnimationFrame(drawMicWave);
}

async function startRecording() {
  try {
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const Ctx = window.AudioContext || window.webkitAudioContext;
    micAudioCtx = new Ctx();
    micSampleRate = micAudioCtx.sampleRate;
    const source = micAudioCtx.createMediaStreamSource(micStream);
    micAnalyser = micAudioCtx.createAnalyser();
    micAnalyser.fftSize = 512;
    micProcessor = micAudioCtx.createScriptProcessor(4096, 1, 1);
    micBuffers = [];
    micProcessor.onaudioprocess = (e) => {
      if (!state.recording) return;
      micBuffers.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
    source.connect(micAnalyser);
    source.connect(micProcessor);
    micProcessor.connect(micAudioCtx.destination);
    state.recording = true;
    pauseWakeForSpeech();
    el.btnMic.classList.add("recording");
    el.commandInput.parentElement.classList.add("recording");
    el.micIcon.textContent = "⏹️";
    el.micText.textContent = "녹음 중지";
    el.coreStateText.textContent = "음성 수신 중... 말씀 후 [녹음 중지]를 누르세요";
    playSfx("mic");
    drawMicWave();
  } catch (err) {
    pushLog(`MIC ERR: ${err.message}`);
  }
}

async function stopRecordingAndSend() {
  state.recording = false;
  if (waveRaf) cancelAnimationFrame(waveRaf);
  el.btnMic.classList.remove("recording");
  el.commandInput.parentElement.classList.remove("recording");
  el.micIcon.textContent = "🎤";
  el.micText.textContent = "수동 녹음";
  playSfx("click");

  if (micProcessor) micProcessor.disconnect();
  if (micStream) micStream.getTracks().forEach((t) => t.stop());
  if (micAudioCtx) micAudioCtx.close();

  const totalLen = micBuffers.reduce((acc, b) => acc + b.length, 0);
  if (totalLen < 1000) {
    resumeWakeAfterSpeech();
    return;
  }
  const merged = new Float32Array(totalLen);
  let offset = 0;
  for (const b of micBuffers) { merged.set(b, offset); offset += b.length; }
  const wavBlob = encodeWav(merged, micSampleRate);

  el.coreStateText.textContent = "음성 신호 해독 중 (STT)...";
  try {
    const fd = new FormData();
    fd.append("audio", wavBlob, "voice.wav");
    const r = await fetch("/api/stt", { method: "POST", body: fd });
    const d = await r.json();
    if (d.text) await sendCommand(d.text);
    else el.coreStateText.textContent = d.error || "음성을 인식하지 못했습니다.";
  } catch (err) {
    pushLog(`STT ERR: ${err.message}`);
  } finally {
    resumeWakeAfterSpeech();
  }
}

// ========================================================
// 11. Macros & Right Console Controls
// ========================================================
el.btnMacroSchedule.addEventListener("click", () => {
  sendCommand("오늘 등록된 일정을 시간 순서대로 브리핑하고, 완료되지 않은 작업 중 가장 먼저 착수할 우선순위를 추천해줘.", "normal");
});

el.btnMacroShorts.addEventListener("click", () => {
  if (state.productionMode !== "script") setProductionMode("script");
  sendCommand("AI 교육 유튜브 채널용 60초 쇼츠 3편을 기획해줘. 각 편마다 [주제 / 3초 훅 / 핵심 대본 요약 / 추천 썸네일 문구]를 정리해줘.", "script");
});

el.btnMacroLongform.addEventListener("click", () => {
  if (state.productionMode !== "script") setProductionMode("script");
  sendCommand("초보자를 위한 'ChatGPT·AI 업무 자동화' 10분 롱폼 강의 영상의 목차, 오프닝 대본, 그리고 클릭률 높은 썸네일 문구 3안을 작성해줘.", "script");
});

el.btnMacroDispatch.addEventListener("click", () => {
  dispatchToHQ(state.lastAssistantItem);
});

el.btnVoice.addEventListener("click", () => {
  state.voiceEnabled = !state.voiceEnabled;
  el.btnVoice.classList.toggle("active", state.voiceEnabled);
  el.stateVoice.textContent = state.voiceEnabled ? "ON" : "MUTE";
  el.pillVoice.textContent = state.voiceEnabled ? "● 시연 음성: ON" : "● 시연 음성: MUTE";
  el.pillVoice.classList.toggle("online", state.voiceEnabled);
  playSfx("click");
});

el.btnSfx.addEventListener("click", () => {
  state.sfxEnabled = !state.sfxEnabled;
  el.btnSfx.classList.toggle("active", state.sfxEnabled);
  el.stateSfx.textContent = state.sfxEnabled ? "ON" : "OFF";
  if (state.sfxEnabled) playSfx("click");
});

el.btnWarpScene.addEventListener("click", () => {
  state.sceneIndex = (state.sceneIndex + 1) % state.scenes.length;
  const sc = state.scenes[state.sceneIndex];
  state.warpOn = sc.warp;
  document.body.classList.toggle("mode-warp", state.warpOn);
  el.btnWarpScene.classList.toggle("active", state.warpOn);
  el.sceneBadge.textContent = sc.label;
  el.stateScene.textContent = sc.short;
  playSfx(state.warpOn ? "warp" : "click");
  pushLog(`VIEWPORT -> ${sc.label}`);
});

el.btnClear.addEventListener("click", () => {
  playSfx("click");
  state.history = [];
  state.lastAssistantItem = null;
  el.chatFeed.innerHTML = `
    <div class="welcome-holo">
      <div class="welcome-ring"></div>
      <h3>통신 로그 초기화 완료</h3>
      <p>새로운 AI 유튜브 제작 명령을 내려주세요.</p>
    </div>
  `;
  pushLog("COMM BUFFER CLEARED");
});

el.btnSend.addEventListener("click", () => {
  const val = el.commandInput.value;
  el.commandInput.value = "";
  sendCommand(val);
});

el.commandInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    const val = el.commandInput.value;
    el.commandInput.value = "";
    sendCommand(val);
  }
});

el.btnWake.addEventListener("click", toggleWakeListening);
el.btnMic.addEventListener("click", () => {
  if (state.recording) stopRecordingAndSend();
  else startRecording();
});

// ========================================================
// 12. Init: Load Schedule & Live Node Status
// ========================================================
async function initBridge() {
  pushLog("BOOTING SIYEON × MOZZIZ HQ BRIDGE...");
  await loadSchedule();
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    state.model = data.default_model || "qwen3.5:2b";
    state.dispatchCount = data.dispatch_count || 0;
    el.activeModelBadge.textContent = state.model;
    el.hudDispatchCount.textContent = `${state.dispatchCount} PKT`;

    // OpenJarvis
    if (data.jarvis_api === "online") {
      el.pillJarvis.textContent = "● OPENJARVIS: ONLINE";
      el.pillJarvis.className = "hud-pill online";
      el.nodeJarvis.textContent = "ONLINE";
      el.nodeJarvis.className = "node-badge ok";
    } else {
      el.pillJarvis.textContent = "● OPENJARVIS: CLI";
      el.pillJarvis.className = "hud-pill warn";
      el.nodeJarvis.textContent = "CLI";
      el.nodeJarvis.className = "node-badge standby";
    }

    // MOZZIZ HQ (:8787)
    if (data.mozziz_hq?.online) {
      el.pillHQ.textContent = "● MOZZIZ HQ: LINKED";
      el.pillHQ.className = "hud-pill online";
      el.nodeHQ.textContent = "LINKED";
      el.nodeHQ.className = "node-badge ok";
      pushLog(`MOZZIZ HQ LINKED (${data.mozziz_hq.url})`);
    } else {
      el.pillHQ.textContent = "● MOZZIZ HQ: STANDBY";
      el.pillHQ.className = "hud-pill";
      el.nodeHQ.textContent = "STANDBY";
      el.nodeHQ.className = "node-badge standby";
    }

    // ComfyUI (:8188)
    if (data.comfyui?.online) {
      el.nodeComfy.textContent = "READY";
      el.nodeComfy.className = "node-badge ok";
      pushLog("COMFYUI GPU (:8188) READY");
    } else {
      el.nodeComfy.textContent = "STANDBY";
      el.nodeComfy.className = "node-badge standby";
    }

    // Typecast TTS
    el.nodeTTS.textContent = data.typecast_ready ? "READY" : "OFF";
    el.nodeTTS.className = data.typecast_ready ? "node-badge ok" : "node-badge";

    if (Array.isArray(data.models) && data.models.length > 0) {
      el.modelButtons.innerHTML = "";
      data.models.forEach((m) => {
        const b = document.createElement("button");
        b.className = `model-chip ${m === state.model ? "active" : ""}`;
        b.textContent = m;
        b.onclick = () => {
          playSfx("click");
          state.model = m;
          el.activeModelBadge.textContent = m;
          document.querySelectorAll(".model-chip").forEach((c) => c.classList.remove("active"));
          b.classList.add("active");
          pushLog(`AI MODEL -> ${m}`);
        };
        el.modelButtons.appendChild(b);
      });
    }
  } catch (err) {
    pushLog(`INIT ERR: ${err.message}`);
  }
}

initBridge();
