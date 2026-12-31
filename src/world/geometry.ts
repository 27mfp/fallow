import { cam } from '../scene';
import type { RectCollider } from '../collision';

  export function contains(bounds: RectCollider, x: number, z: number, margin = 0) {
    const dx = x - bounds.x, dz = z - bounds.z;
    const cos = Math.cos(bounds.ry), sin = Math.sin(bounds.ry);
    return Math.abs(dx * cos - dz * sin) <= bounds.halfW + margin &&
      Math.abs(dx * sin + dz * cos) <= bounds.halfD + margin;
  }

  /** Distância até à entrada do retângulo orientado ao longo de um raio horizontal. */
  function rayRectDistance(bounds: RectCollider, ox: number, oz: number, dx: number, dz: number) {
    const cos = Math.cos(bounds.ry), sin = Math.sin(bounds.ry);
    const px = (ox - bounds.x) * cos - (oz - bounds.z) * sin;
    const pz = (ox - bounds.x) * sin + (oz - bounds.z) * cos;
    const vx = dx * cos - dz * sin;
    const vz = dx * sin + dz * cos;
    let near = 0, far = Infinity;
    for (const [p, v, half] of [[px, vx, bounds.halfW], [pz, vz, bounds.halfD]] as const) {
      if (Math.abs(v) < 1e-6) {
        if (Math.abs(p) > half) return Infinity;
        continue;
      }
      const a = (-half - p) / v, b = (half - p) / v;
      near = Math.max(near, Math.min(a, b));
      far = Math.min(far, Math.max(a, b));
      if (near > far) return Infinity;
    }
    return near >= 0 ? near : Infinity;
  }
  const cameraDx = Math.sin(cam.yaw), cameraDz = Math.cos(cam.yaw);
  const cameraSlope = Math.tan(cam.pitch);
  export function blocksView(bounds: RectCollider, top: number, px: number, pz: number, baseY: number) {
    const distance = rayRectDistance(bounds, px, pz, cameraDx, cameraDz);
    return distance > 0.05 && distance < Infinity && top > baseY + distance * cameraSlope;
  }
