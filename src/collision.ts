// 2D collision on the ground plane: oriented rectangles and circles.

export interface RectCollider {
  x: number;
  z: number;
  halfW: number;
  halfD: number;
  ry: number;
  label: string;
  radius?: number;
}

export function collides(x: number, z: number, radius: number, rects: RectCollider[]): boolean {
  for (const r of rects) {
    const dx = x - r.x, dz = z - r.z;
    if (r.radius !== undefined) {
      if (Math.hypot(dx, dz) < r.radius + radius) return true;
      continue;
    }
    const cos = Math.cos(r.ry), sin = Math.sin(r.ry);
    // World → rectangle local space (inverse of the Y rotation).
    const lx = dx * cos - dz * sin;
    const lz = dx * sin + dz * cos;
    if (radius === 0 && Math.abs(lx) < r.halfW && Math.abs(lz) < r.halfD) return true;
    const closestX = Math.max(0, Math.abs(lx) - r.halfW);
    const closestZ = Math.max(0, Math.abs(lz) - r.halfD);
    if (closestX ** 2 + closestZ ** 2 < radius ** 2) return true;
  }
  return false;
}

// Moves with sliding on each axis (allows grazing along walls/corners).
export function moveWithCollision(
  pos: { x: number; z: number },
  dx: number,
  dz: number,
  radius: number,
  rects: RectCollider[],
  limit: number,
): void {
  const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / Math.max(0.05, radius / 2)));
  for (let i = 0; i < steps; i++) {
    const nx = Math.max(-limit, Math.min(limit, pos.x + dx / steps));
    if (!collides(nx, pos.z, radius, rects)) pos.x = nx;
    const nz = Math.max(-limit, Math.min(limit, pos.z + dz / steps));
    if (!collides(pos.x, nz, radius, rects)) pos.z = nz;
  }
}

// Distance to the first rectangle along the segment, in metres. The direction is unit length.
export function rayColliderDistance(
  origin: { x: number; z: number },
  direction: { x: number; z: number },
  range: number,
  rects: RectCollider[],
) {
  let nearest = range;
  for (const rect of rects) {
    const cos = Math.cos(rect.ry), sin = Math.sin(rect.ry);
    const x = origin.x - rect.x, z = origin.z - rect.z;
    if (rect.radius !== undefined) {
      const along = x * direction.x + z * direction.z;
      const side = x * direction.z - z * direction.x;
      const discriminant = rect.radius ** 2 - side ** 2;
      if (discriminant >= 0 && along <= nearest + rect.radius) {
        const halfChord = Math.sqrt(discriminant);
        if (along + halfChord >= 0) nearest = Math.min(nearest, Math.max(0, along - halfChord));
      }
      continue;
    }
    const axes = [
      [x * cos - z * sin, direction.x * cos - direction.z * sin, rect.halfW],
      [x * sin + z * cos, direction.x * sin + direction.z * cos, rect.halfD],
    ];
    let entry = 0, exit = nearest;
    for (const [position, speed, half] of axes) {
      if (Math.abs(speed) < 1e-8) {
        if (Math.abs(position) > half) exit = -1;
        continue;
      }
      const a = (-half - position) / speed, b = (half - position) / speed;
      entry = Math.max(entry, Math.min(a, b));
      exit = Math.min(exit, Math.max(a, b));
    }
    if (entry <= exit) nearest = entry;
  }
  return nearest;
}

export function hasClearPath(
  from: { x: number; z: number }, to: { x: number; z: number }, rects: RectCollider[],
) {
  const x = to.x - from.x, z = to.z - from.z;
  const distance = Math.hypot(x, z);
  return distance < 1e-8 || rayColliderDistance(from, { x: x / distance, z: z / distance }, distance, rects) === distance;
}
