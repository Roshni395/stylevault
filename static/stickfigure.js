// Draws a frontal stick figure from a pose template. Subject's left is drawn on the left, like a mirror.
const RELAXED = { shoulder: 12, elbow: 165, hip: 178, knee: 178 };
const rad = (deg) => (deg * Math.PI) / 180;

// 0 deg points straight down; positive angles swing outward (side = -1 for left, +1 for right).
const direction = (deg, side) => ({ x: side * Math.sin(rad(deg)), y: Math.cos(rad(deg)) });
const step = (from, dir, length) => ({ x: from.x + dir.x * length, y: from.y + dir.y * length });

function limb(joints, bend, side, key, size, shoulder, hip) {
  const prefix = side < 0 ? "l" : "r";
  const angle = (part) => joints[`${prefix}_${part}`] ?? RELAXED[part];

  const upperDeg = angle("shoulder");
  const elbow = step(shoulder, direction(upperDeg, side), size * 0.16);
  const flex = 180 - angle("elbow");
  const forearmDeg = upperDeg + (bend[prefix] === "down" ? -flex : flex);
  const wrist = step(elbow, direction(forearmDeg, side), size * 0.15);

  const thighDeg = Math.min(180 - angle("hip"), 70);
  const knee = step(hip, direction(thighDeg, side), size * 0.2);
  const ankle = step(knee, direction(thighDeg - (180 - angle("knee")), side), size * 0.2);
  return { arm: [shoulder, elbow, wrist], leg: [hip, knee, ankle], key };
}

function stroke(ctx, points) {
  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  points.slice(1).forEach((p) => ctx.lineTo(p.x, p.y));
  ctx.stroke();
}

export function drawStickFigure(canvas, template) {
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  const joints = template.joints, bend = template.bend ?? {};
  const cx = width / 2;
  ctx.clearRect(0, 0, width, height);
  ctx.strokeStyle = "#8a3b4f";
  ctx.fillStyle = "#8a3b4f";
  ctx.lineWidth = height * 0.025;
  ctx.lineCap = ctx.lineJoin = "round";

  ctx.beginPath();
  ctx.arc(cx, height * 0.13, height * 0.055, 0, Math.PI * 2);
  ctx.stroke();

  const shoulderY = height * 0.25, hipY = height * 0.54;
  const shoulders = { l: { x: cx - height * 0.1, y: shoulderY }, r: { x: cx + height * 0.1, y: shoulderY } };
  const hips = { l: { x: cx - height * 0.055, y: hipY }, r: { x: cx + height * 0.055, y: hipY } };
  stroke(ctx, [{ x: cx, y: height * 0.185 }, { x: cx, y: hipY }]);
  stroke(ctx, [shoulders.l, shoulders.r]);
  stroke(ctx, [hips.l, hips.r]);

  for (const side of [-1, 1]) {
    const k = side < 0 ? "l" : "r";
    const { arm, leg } = limb(joints, bend, side, k, height, shoulders[k], hips[k]);
    stroke(ctx, arm);
    stroke(ctx, leg);
  }
}
