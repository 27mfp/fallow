// Colisão 2D no plano do chão: retângulos orientados (edifícios, veículos, props).

export interface RectCollider {
  x: number;
  z: number;
  halfW: number;
  halfD: number;
  ry: number;
  label: string;
}

export function collides(x: number, z: number, radius: number, rects: RectCollider[]): boolean {
  for (const r of rects) {
    const dx = x - r.x, dz = z - r.z;
    const cos = Math.cos(r.ry), sin = Math.sin(r.ry);
    // Mundo → local do retângulo (inverso da rotação em Y).
    const lx = dx * cos - dz * sin;
    const lz = dx * sin + dz * cos;
    if (Math.abs(lx) < r.halfW + radius && Math.abs(lz) < r.halfD + radius) return true;
  }
  return false;
}

// Move com deslize em cada eixo (permite raspar em paredes/cantos).
export function moveWithCollision(
  pos: { x: number; z: number },
  dx: number,
  dz: number,
  radius: number,
  rects: RectCollider[],
  limit: number,
): void {
  const nx = Math.max(-limit, Math.min(limit, pos.x + dx));
  if (!collides(nx, pos.z, radius, rects)) pos.x = nx;
  const nz = Math.max(-limit, Math.min(limit, pos.z + dz));
  if (!collides(pos.x, nz, radius, rects)) pos.z = nz;
}

// Distância ao primeiro retângulo no segmento, em metros. A direção é unitária.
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
