import { el, itemById } from "./api.js";
import { faceLandmarker } from "./mediapipe.js";

// FaceLandmarker indices, read from MediaPipe's FACE_LANDMARKS_LIPS / LEFT_EYE / RIGHT_EYE / FACE_OVAL connection tables.
const OUTER_LIP = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185];
const INNER_LIP = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191];
const EYES = {
  right: { outer: 33, inner: 133, upper: [33, 246, 161, 160, 159, 158, 157, 173, 133], lower: [133, 155, 154, 153, 145, 144, 163, 7, 33] },
  left: { outer: 263, inner: 362, upper: [362, 398, 384, 385, 386, 387, 388, 466, 263], lower: [263, 249, 390, 373, 374, 380, 381, 382, 362] },
};
const MOUTH_CORNER = { right: 61, left: 291 };
const FOREHEAD_TOP = 10, CHIN = 152, EAR_SIDE = { right: 234, left: 454 };

const FEATURES = [
  ["lips", "Lipstick"], ["blush", "Blush"], ["liner", "Eyeliner / kajal"],
  ["earrings", "Earrings"], ["necklace", "Necklace"], ["tikka", "Maang tikka"],
];
const EARRING_CATS = ["jhumkas", "earrings", "studs"], NECK_CATS = ["necklace", "choker"];

const loadImage = (src) => new Promise((resolve, reject) => {
  const img = new Image();
  img.onload = () => resolve(img);
  img.onerror = () => reject(new Error("Could not load image"));
  img.src = src;
});

const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const mix = (a, b, t) => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });

function pickItems(look) {
  const items = [...look.makeup_ids, ...look.jewellery_ids].map(itemById).filter(Boolean);
  const first = (cats) => items.find((i) => cats.includes(i.category));
  return {
    lip: first(["lipstick", "lip tint"]), blush: first(["blush"]), liner: first(["eyeliner", "kajal"]),
    earrings: first(EARRING_CATS), necklace: first(NECK_CATS), tikka: first(["maang tikka"]),
  };
}

function drawPath(ctx, points, close = true) {
  ctx.moveTo(points[0].x, points[0].y);
  points.slice(1).forEach((p) => ctx.lineTo(p.x, p.y));
  if (close) ctx.closePath();
}

function paintLips(ctx, pt, shade) {
  const layer = document.createElement("canvas");
  layer.width = ctx.canvas.width;
  layer.height = ctx.canvas.height;
  const lc = layer.getContext("2d");
  lc.fillStyle = shade;
  lc.beginPath();
  drawPath(lc, OUTER_LIP.map(pt));
  drawPath(lc, INNER_LIP.map(pt));
  lc.fill("evenodd");
  ctx.save();
  ctx.globalCompositeOperation = "multiply";
  ctx.globalAlpha = 0.55;
  ctx.filter = "blur(1.5px)";
  ctx.drawImage(layer, 0, 0);
  ctx.restore();
}

function paintBlush(ctx, pt, shade, faceWidth) {
  for (const side of ["right", "left"]) {
    const eye = pt(EYES[side].outer), mouth = pt(MOUTH_CORNER[side]);
    const centre = mix(eye, mouth, 0.55);
    const outward = side === "right" ? -1 : 1;
    centre.x += outward * faceWidth * 0.03;
    const radius = faceWidth * 0.14;
    const gradient = ctx.createRadialGradient(centre.x, centre.y, 0, centre.x, centre.y, radius);
    gradient.addColorStop(0, shade + "aa");
    gradient.addColorStop(1, shade + "00");
    ctx.save();
    ctx.globalCompositeOperation = "multiply";
    ctx.fillStyle = gradient;
    ctx.fillRect(centre.x - radius, centre.y - radius, radius * 2, radius * 2);
    ctx.restore();
  }
}

function paintLiner(ctx, pt, shade, kajal) {
  ctx.save();
  ctx.strokeStyle = shade;
  ctx.lineCap = ctx.lineJoin = "round";
  for (const side of ["right", "left"]) {
    const eye = EYES[side];
    const outer = pt(eye.outer), inner = pt(eye.inner);
    const width = dist(outer, inner);
    const strokes = kajal ? [[eye.lower, 0.09, 0.8], [eye.upper, 0.05, 0.6]] : [[eye.upper, 0.07, 0.9]];
    for (const [indices, thickness, alpha] of strokes) {
      ctx.globalAlpha = alpha;
      ctx.lineWidth = width * thickness;
      ctx.beginPath();
      drawPath(ctx, indices.map(pt), false);
      ctx.stroke();
    }
    if (!kajal) {
      const dir = { x: (outer.x - inner.x) / width, y: (outer.y - inner.y) / width };
      const wing = { x: outer.x + dir.x * width * 0.22, y: outer.y + dir.y * width * 0.22 - width * 0.14 };
      ctx.globalAlpha = 0.9;
      ctx.lineWidth = width * 0.05;
      ctx.beginPath();
      ctx.moveTo(outer.x, outer.y);
      ctx.lineTo(wing.x, wing.y);
      ctx.stroke();
    }
  }
  ctx.restore();
}

// Fits the image inside a width x height box (keeping its shape), hanging from the anchor point.
function drawPiece(ctx, image, anchor, box, angle, mirror = false) {
  const scale = Math.min(box.width / image.naturalWidth, box.height / image.naturalHeight);
  const width = image.naturalWidth * scale, height = image.naturalHeight * scale;
  ctx.save();
  ctx.translate(anchor.x, anchor.y);
  ctx.rotate(angle);
  if (mirror) ctx.scale(-1, 1);
  ctx.drawImage(image, -width / 2, 0, width, height);
  ctx.restore();
}

function render(canvas, base, lm, opts, images, items) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(base, 0, 0);
  const pt = (i) => ({ x: lm[i].x * canvas.width, y: lm[i].y * canvas.height });
  const faceHeight = dist(pt(FOREHEAD_TOP), pt(CHIN));
  const faceWidth = dist(pt(EAR_SIDE.right), pt(EAR_SIDE.left));
  const roll = Math.atan2(pt(EYES.left.outer).y - pt(EYES.right.outer).y, pt(EYES.left.outer).x - pt(EYES.right.outer).x);

  if (opts.lips && items.lip) paintLips(ctx, pt, items.lip.shade || "#b03050");
  if (opts.blush) paintBlush(ctx, pt, items.blush?.shade || "#e8837a", faceWidth);
  if (opts.liner) paintLiner(ctx, pt, items.liner?.shade || "#1a1412", items.liner?.category === "kajal");
  if (opts.earrings && images.earrings) {
    const box = { width: faceHeight * 0.2, height: faceHeight * 0.3 };
    drawPiece(ctx, images.earrings, { ...pt(EAR_SIDE.right), y: pt(EAR_SIDE.right).y + faceHeight * 0.04 }, box, roll);
    drawPiece(ctx, images.earrings, { ...pt(EAR_SIDE.left), y: pt(EAR_SIDE.left).y + faceHeight * 0.04 }, box, roll, true);
  }
  if (opts.necklace && images.necklace) {
    const chin = pt(CHIN);
    drawPiece(ctx, images.necklace, { x: chin.x, y: chin.y + faceHeight * 0.12 },
      { width: faceWidth * 1.15, height: faceHeight * 0.45 }, roll);
  }
  if (opts.tikka && images.tikka) {
    const top = pt(FOREHEAD_TOP);
    const eyes = mix(pt(EYES.right.outer), pt(EYES.left.outer), 0.5);
    drawPiece(ctx, images.tikka, mix(top, eyes, 0.14), { width: faceWidth * 0.16, height: faceHeight * 0.22 }, roll);
  }
}

async function loadJewelleryImages(items) {
  const entries = await Promise.all(
    ["earrings", "necklace", "tikka"].map(async (key) =>
      [key, items[key] ? await loadImage(`/api/items/${items[key].id}/image`) : null]));
  return Object.fromEntries(entries);
}

export async function openMakeupPreview(look, showDialog) {
  const status = el("p", { className: "note" }, "Loading the face model (downloaded once, then runs in your browser)…");
  const canvas = el("canvas", { id: "preview-canvas" });
  const toggles = el("div", { className: "toggles" });
  showDialog(el("h2", {}, `Makeup & jewellery: ${look.title}`), status, canvas, toggles);

  try {
    const base = await loadImage(`/api/profile/photo/face?t=${Date.now()}`);
    canvas.width = base.naturalWidth;
    canvas.height = base.naturalHeight;
    const detector = await faceLandmarker();
    const result = detector.detect(base);
    if (!result.faceLandmarks.length) throw new Error("No face found. Try a clearer, front-facing photo in Profile.");
    const lm = result.faceLandmarks[0];
    const items = pickItems(look);
    const images = await loadJewelleryImages(items);
    const opts = Object.fromEntries(FEATURES.map(([key]) => [key, true]));
    const redraw = () => render(canvas, base, lm, opts, images, items);

    toggles.replaceChildren(...FEATURES.map(([key, label]) => {
      const available = key === "blush" || key === "liner" || Boolean(items[key === "lips" ? "lip" : key]);
      const box = el("input", { type: "checkbox", checked: available, disabled: !available });
      opts[key] = available;
      box.onchange = () => { opts[key] = box.checked; redraw(); };
      return el("label", {}, box, label);
    }));
    toggles.append(el("button", {
      className: "btn small", textContent: "Download",
      onclick: () => canvas.toBlob((blob) => {
        const link = el("a", { href: URL.createObjectURL(blob), download: "makeup-preview.png" });
        link.click();
        URL.revokeObjectURL(link.href);
      }),
    }));
    redraw();
    status.textContent = "Toggle pieces on and off. Nothing leaves your browser.";
  } catch (err) {
    status.textContent = err.message.includes("Could not load")
      ? "Upload a face photo in the Profile tab first." : err.message;
  }
}
