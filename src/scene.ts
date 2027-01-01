import * as THREE from 'three';

export const scene = new THREE.Scene();
export const camera = new THREE.OrthographicCamera(-10, 10, 10, -10, 1, 200);

let renderer: THREE.WebGLRenderer;
let rt: THREE.WebGLRenderTarget;
const quadScene = new THREE.Scene();
const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
let quadMat: THREE.MeshBasicMaterial;
const raycaster = new THREE.Raycaster();
const groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
const ndc = new THREE.Vector2();
let aspect = 1;

// Pale, grimy sky: a grey morning in the countryside.
export const SKY = 0x9aa5ad;

// Fixed isometric camera in the Project Zomboid style:
// yaw and pitch never change; only zoom (wheel) and position (follows the player).
export const cam = {
  yaw: Math.PI / 4, // fixed 45° — the world sits diagonally on screen
  pitch: 0.57, // ~32.6°, within the agreed 30–35°
  zoom: 9, // half-height of the frustum in world units
  zoomMin: 5,
  zoomMax: 15,
  smoothX: 0,
  smoothZ: 0,
  initialized: false,
  topDown: false, // for map checking only (#debug&top=1)
};

const CAM_DIST = 80;

export function initRenderer(host: HTMLElement) {
  renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  host.appendChild(renderer.domElement);

  scene.background = new THREE.Color(SKY);
  // The orthographic camera is CAM_DIST from the target: fog starts near it
  // to darken only the horizon, not the whole scene.
  scene.fog = new THREE.Fog(SKY, 78, 128);

  const hemi = new THREE.HemisphereLight(0xcfd6db, 0x4a4438, 1.0);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xe8dfd0, 1.1);
  sun.position.set(18, 30, 12);
  scene.add(sun);

  quadMat = new THREE.MeshBasicMaterial({ depthTest: false, depthWrite: false });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), quadMat);
  quad.frustumCulled = false;
  quadScene.add(quad);

  resize();
  addEventListener('resize', resize);
  return { sun, hemi };
}

export function resize() {
  if (!renderer) return;
  const w = Math.max(320, innerWidth);
  const h = Math.max(240, innerHeight);
  renderer.setSize(w, h);

  // Render at moderate internal resolution scaled with NearestFilter: keeps the
  // pixelated look with silhouettes that read better for loot and characters.
  const scale = 0.65;
  const rw = Math.max(260, Math.floor(w * scale));
  const rh = Math.max(160, Math.floor(h * scale));
  if (rt) rt.dispose();
  rt = new THREE.WebGLRenderTarget(rw, rh, {
    minFilter: THREE.NearestFilter,
    magFilter: THREE.NearestFilter,
    depthBuffer: true,
    stencilBuffer: false,
  });
  quadMat.map = rt.texture;
  quadMat.needsUpdate = true;

  aspect = w / h;
  applyProjection(aspect);
}

function applyProjection(aspect: number) {
  const half = cam.zoom;
  camera.left = -half * aspect;
  camera.right = half * aspect;
  camera.top = half;
  camera.bottom = -half;
  camera.updateProjectionMatrix();
}

export function setZoom(z: number) {
  cam.zoom = Math.max(cam.zoomMin, Math.min(cam.topDown ? 40 : cam.zoomMax, z));
  applyProjection(aspect);
}

export function updateCamera(px: number, pz: number, dt: number) {
  if (!cam.initialized) {
    cam.smoothX = px;
    cam.smoothZ = pz;
    cam.initialized = true;
  }
  const k = 1 - Math.exp(-8 * dt);
  cam.smoothX += (px - cam.smoothX) * k;
  cam.smoothZ += (pz - cam.smoothZ) * k;

  if (cam.topDown) {
    camera.position.set(cam.smoothX, CAM_DIST, cam.smoothZ + 0.01);
    camera.lookAt(cam.smoothX, 0, cam.smoothZ);
    return;
  }
  const cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  camera.position.set(
    cam.smoothX + CAM_DIST * cp * Math.sin(cam.yaw),
    1 + CAM_DIST * sp,
    cam.smoothZ + CAM_DIST * cp * Math.cos(cam.yaw),
  );
  camera.lookAt(cam.smoothX, 1, cam.smoothZ);
}

export function render() {
  renderer.setRenderTarget(rt);
  renderer.render(scene, camera);
  renderer.setRenderTarget(null);
  renderer.render(quadScene, quadCam);
}

// Ground point under the cursor (for twin-stick aiming later).
export function screenRay(clientX: number, clientY: number) {
  ndc.set((clientX / innerWidth) * 2 - 1, -(clientY / innerHeight) * 2 + 1);
  raycaster.setFromCamera(ndc, camera);
  const hit = new THREE.Vector3();
  return raycaster.ray.intersectPlane(groundPlane, hit) ? hit : null;
}
