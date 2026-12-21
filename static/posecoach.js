import { $, api, el, getJSON } from "./api.js";
import { BODY_POINTS, evaluate, hintFor, isVisible, measureAngles } from "./joints.js";
import { poseLandmarker } from "./mediapipe.js";
import { drawStickFigure } from "./stickfigure.js";

const HOLD_MS = 1000, COOLDOWN_MS = 4000, BURST_FRAMES = 5, BURST_SPAN_MS = 1000;
const SKELETON = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28]];

const session = { look: null, poses: [], pose: null, stream: null, running: false, holdStart: null, cooldownUntil: 0, busy: false, lastScore: 0, shotUrls: [] };
let ui = {};

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export function sharpness(canvas) {
  const w = 160, h = Math.max(1, Math.round((w * canvas.height) / canvas.width));
  const small = Object.assign(document.createElement("canvas"), { width: w, height: h });
  const ctx = small.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(canvas, 0, 0, w, h);
  const { data } = ctx.getImageData(0, 0, w, h);
  const gray = new Float32Array(w * h);
  for (let i = 0; i < gray.length; i++) gray[i] = 0.299 * data[i * 4] + 0.587 * data[i * 4 + 1] + 0.114 * data[i * 4 + 2];
  let sum = 0, sumSq = 0, n = 0;
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      const lap = 4 * gray[i] - gray[i - 1] - gray[i + 1] - gray[i - w] - gray[i + w];
      sum += lap; sumSq += lap * lap; n++;
    }
  }
  return n ? sumSq / n - (sum / n) ** 2 : 0;
}

function drawSkeleton(landmarks) {
  const canvas = ui.overlay, ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!landmarks) return;
  ctx.strokeStyle = "#4cd08a";
  ctx.lineWidth = 4;
  for (const [a, b] of SKELETON) {
    if (!isVisible(landmarks[a]) || !isVisible(landmarks[b])) continue;
    ctx.beginPath();
    ctx.moveTo(landmarks[a].x * canvas.width, landmarks[a].y * canvas.height);
    ctx.lineTo(landmarks[b].x * canvas.width, landmarks[b].y * canvas.height);
    ctx.stroke();
  }
}

function frameToCanvas() {
  const canvas = Object.assign(document.createElement("canvas"), { width: ui.video.videoWidth, height: ui.video.videoHeight });
  canvas.getContext("2d").drawImage(ui.video, 0, 0);
  return canvas;
}

async function captureBurst() {
  session.busy = true;
  ui.hint.textContent = "Hold still, capturing…";
  const frames = [];
  for (let i = 0; i < BURST_FRAMES; i++) {
    const canvas = frameToCanvas();
    const sharp = sharpness(canvas);
    frames.push({ canvas, total: 0.5 * (sharp / (sharp + 100)) + 0.5 * (session.lastScore / 100) });
    await sleep(BURST_SPAN_MS / (BURST_FRAMES - 1));
  }
  frames.sort((a, b) => b.total - a.total);
  await showShots(frames.slice(0, 3));
  session.cooldownUntil = performance.now() + COOLDOWN_MS;
  session.holdStart = null;
  session.busy = false;
}

const toBlob = (canvas) => new Promise((resolve) => canvas.toBlob(resolve, "image/png"));

async function showShots(frames) {
  session.shotUrls.forEach(URL.revokeObjectURL);
  session.shotUrls = [];
  const figures = [];
  for (const [index, frame] of frames.entries()) {
    const blob = await toBlob(frame.canvas);
    const url = URL.createObjectURL(blob);
    session.shotUrls.push(url);
    const save = el("button", { className: "btn small ghost", textContent: "Save to vault" });
    save.onclick = async () => {
      const body = new FormData();
      body.append("file", blob, "capture.png");
      body.append("look_id", session.look.id);
      body.append("pose_id", session.pose.id);
      await api("/api/captures", { method: "POST", body });
      save.textContent = "Saved (encrypted) ✓";
      save.disabled = true;
    };
    figures.push(el("figure", {}, el("img", { src: url, alt: `Best shot ${index + 1}` }),
      el("a", { href: url, download: `pose-${session.pose.id}-${index + 1}.png`, className: "btn small", textContent: "Download" }), " ", save));
  }
  ui.shots.replaceChildren(...figures);
  ui.hint.textContent = "Great! Here are your best 3 shots. Captures stay in this browser unless you save them.";
}

function handleFrame(landmarks, now) {
  drawSkeleton(landmarks);
  if (session.busy) return;
  const template = session.pose.template;
  const burst = template.mode === "burst";
  const fullBody = landmarks && BODY_POINTS.every((i) => isVisible(landmarks[i]));
  if (!landmarks) return report("I can't see you. Step into the frame.", 0, false, now);

  let ok = false, score = 0, hint;
  if (burst) {
    ok = fullBody; score = fullBody ? 100 : 0;
    hint = fullBody ? "Go for it. Twirl now!" : "Step back so your full body is visible";
  } else {
    const result = evaluate(template, measureAngles(landmarks, ui.video.videoWidth, ui.video.videoHeight, Object.keys(template.joints)));
    ok = result.allOk; score = result.score;
    if (result.missing.length) hint = "Step back so your full body is visible";
    else if (ok) hint = "Perfect, hold it!";
    else hint = hintFor(result.worst.name, result.worst.diff);
  }
  report(hint, score, ok, now);
}

function report(hint, score, ok, now) {
  session.lastScore = score;
  ui.score.textContent = `Match: ${Math.round(score)}%`;
  if (ok && now >= session.cooldownUntil) {
    session.holdStart ??= now;
    const held = Math.min(1, (now - session.holdStart) / HOLD_MS);
    ui.hint.textContent = held < 1 ? `${hint} (${Math.round(held * 100)}%)` : hint;
    if (held >= 1) captureBurst();
  } else {
    session.holdStart = null;
    if (now >= session.cooldownUntil) ui.hint.textContent = hint;
  }
}

async function tick(landmarker, lastTime = -1) {
  if (!session.running) return;
  if (ui.video.readyState >= 2 && ui.video.currentTime !== lastTime) {
    const result = landmarker.detectForVideo(ui.video, performance.now());
    handleFrame(result.landmarks[0], performance.now());
    lastTime = ui.video.currentTime;
  }
  requestAnimationFrame(() => tick(landmarker, lastTime));
}

async function startCamera() {
  if (!navigator.mediaDevices?.getUserMedia) {
    ui.hint.textContent = "Camera access needs localhost or HTTPS. Open this app at http://127.0.0.1 on the laptop.";
    return;
  }
  ui.hint.textContent = "Loading the pose model (downloaded once, runs in your browser)…";
  try {
    const landmarker = await poseLandmarker();
    session.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } } });
    ui.video.srcObject = session.stream;
    await ui.video.play();
    ui.overlay.width = ui.video.videoWidth;
    ui.overlay.height = ui.video.videoHeight;
    session.running = true;
    ui.start.textContent = "Stop camera";
    tick(landmarker);
  } catch (err) {
    ui.hint.textContent = `Could not start the camera: ${err.message}`;
  }
}

export function stopCamera() {
  session.running = false;
  session.stream?.getTracks().forEach((t) => t.stop());
  session.stream = null;
  if (ui.start) ui.start.textContent = "Start camera";
}

function selectPose(pose) {
  session.pose = pose;
  session.holdStart = null;
  document.querySelectorAll(".pose-card").forEach((c) => c.classList.toggle("active", c.dataset.id === pose.id));
  ui.details.replaceChildren(
    el("h3", {}, pose.name), el("p", {}, pose.description),
    el("p", { className: "note" }, `Angle: ${pose.tips.angle}. Framing: ${pose.tips.framing}. Light: ${pose.tips.light}.`));
}

function poseCard(pose) {
  const canvas = Object.assign(document.createElement("canvas"), { width: 120, height: 180 });
  drawStickFigure(canvas, pose.template);
  const card = el("div", { className: "pose-card" }, canvas, el("div", {}, pose.name));
  card.dataset.id = pose.id;
  card.onclick = () => selectPose(pose);
  return card;
}

export async function openCoach(look) {
  stopCamera();
  session.look = look;
  session.poses = (await getJSON(`/api/looks/${look.id}/poses`)).poses;
  ui = {
    video: el("video", { playsInline: true, muted: true }),
    overlay: el("canvas", { className: "overlay" }),
    hint: el("div", { className: "hint", textContent: "Pick a pose, then start the camera." }),
    score: el("div", { className: "score" }),
    shots: el("div", { className: "shots" }),
    details: el("div", { className: "card" }),
    start: el("button", { className: "btn", textContent: "Start camera" }),
  };
  ui.start.onclick = () => (session.running ? stopCamera() : startCamera());
  $("#coach-root").replaceChildren(
    el("h2", {}, `Poses for: ${look.title}`),
    el("div", { className: "pose-cards" }, session.poses.map(poseCard)),
    ui.details,
    el("p", {}, ui.start),
    el("div", { className: "stage" }, ui.video, ui.overlay), ui.hint, ui.score, ui.shots);
  selectPose(session.poses[0]);
}

export function initCoach() {
  $("#coach-root").replaceChildren(el("p", { className: "note" }, "Get suggestions in the Stylist tab, then press “Poses” on a look."));
  document.addEventListener("tab-shown", (event) => {
    if (event.detail !== "coach") stopCamera();
  });
}
