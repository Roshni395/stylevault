// MediaPipe Tasks Vision, pinned. Models and wasm are downloaded once; images are processed in the browser only.
const VERSION = "1.5.0";
const BASE = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${VERSION}`;
const MODELS = {
  face: "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
  pose: "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
};

let modulePromise;
const cache = {};

const loadModule = () => (modulePromise ??= import(`${BASE}/vision_bundle.mjs`));

async function fileset() {
  const { FilesetResolver } = await loadModule();
  return FilesetResolver.forVisionTasks(`${BASE}/wasm`);
}

export async function faceLandmarker() {
  cache.face ??= (async () => {
    const { FaceLandmarker } = await loadModule();
    return FaceLandmarker.createFromOptions(await fileset(), {
      baseOptions: { modelAssetPath: MODELS.face }, runningMode: "IMAGE", numFaces: 1,
    });
  })();
  return cache.face;
}

export async function poseLandmarker() {
  cache.pose ??= (async () => {
    const { PoseLandmarker } = await loadModule();
    return PoseLandmarker.createFromOptions(await fileset(), {
      baseOptions: { modelAssetPath: MODELS.pose }, runningMode: "VIDEO", numPoses: 1,
    });
  })();
  return cache.pose;
}
