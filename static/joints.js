// Joint angles from MediaPipe pose landmarks (indices 11-16 and 23-28); left/right are the subject's own.
// Each entry is [point A, vertex, point B]: the angle is measured at the vertex.
export const JOINTS = {
  l_shoulder: [23, 11, 13], r_shoulder: [24, 12, 14],
  l_elbow: [11, 13, 15], r_elbow: [12, 14, 16],
  l_hip: [11, 23, 25], r_hip: [12, 24, 26],
  l_knee: [23, 25, 27], r_knee: [24, 26, 28],
};

export const BODY_POINTS = [11, 12, 23, 24, 25, 26, 27, 28];
const MIN_VISIBILITY = 0.5;

export const isVisible = (landmark) => Boolean(landmark) && (landmark.visibility ?? 1) >= MIN_VISIBILITY;

function angleBetween(a, vertex, b) {
  const v1 = { x: a.x - vertex.x, y: a.y - vertex.y };
  const v2 = { x: b.x - vertex.x, y: b.y - vertex.y };
  const cos = (v1.x * v2.x + v1.y * v2.y) / (Math.hypot(v1.x, v1.y) * Math.hypot(v2.x, v2.y) || 1);
  return (Math.acos(Math.min(1, Math.max(-1, cos))) * 180) / Math.PI;
}

// Landmarks are normalised, so scale by the frame size first to keep angles true on non-square video.
export function measureAngles(landmarks, width, height, names) {
  const angles = {};
  for (const name of names) {
    const points = JOINTS[name].map((i) => landmarks[i]);
    const [a, vertex, b] = points.map((p) => ({ x: p.x * width, y: p.y * height }));
    angles[name] = points.every(isVisible) ? angleBetween(a, vertex, b) : null;
  }
  return angles;
}

const SIDE = { l: "left", r: "right" };

// diff = actual angle minus target angle.
export function hintFor(joint, diff) {
  const [side, part] = joint.split("_");
  const who = SIDE[side];
  const tooLow = diff < 0;
  switch (part) {
    case "shoulder": return tooLow ? `Raise your ${who} arm` : `Lower your ${who} arm`;
    case "elbow": return tooLow ? `Open your ${who} elbow a little` : `Bend your ${who} elbow more`;
    case "knee": return tooLow ? `Straighten your ${who} knee` : `Bend your ${who} knee more`;
    default: return tooLow ? `Stand a little taller on your ${who} side` : `Fold slightly at your ${who} hip`;
  }
}

// Returns {score 0-100, worst joint, missing joints, allOk}.
export function evaluate(template, angles) {
  const names = Object.keys(template.joints);
  const missing = names.filter((n) => angles[n] == null);
  const diffs = names.filter((n) => angles[n] != null).map((n) => ({ name: n, diff: angles[n] - template.joints[n] }));
  const tol = template.tolerance;
  const score = diffs.length
    ? (100 * diffs.reduce((sum, d) => sum + Math.max(0, 1 - Math.abs(d.diff) / (tol * 2)), 0)) / diffs.length
    : 0;
  const worst = diffs.reduce((w, d) => (!w || Math.abs(d.diff) > Math.abs(w.diff) ? d : w), null);
  return { score, worst, missing, allOk: missing.length === 0 && diffs.every((d) => Math.abs(d.diff) <= tol) };
}
