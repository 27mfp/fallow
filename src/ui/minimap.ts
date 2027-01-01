import { RAIL_Z, WORLD_HALF, type World } from '../world';

const SIZE = 132;
const SCALE = SIZE / (WORLD_HALF * 2 + 4);
const CENTER = SIZE / 2;

function toMap(x: number, z: number): [number, number] {
  return [CENTER + x * SCALE, CENTER - z * SCALE];
}

function rect(ctx: CanvasRenderingContext2D, x: number, z: number, w: number, d: number, fill: string) {
  const [mx, my] = toMap(x, z);
  ctx.fillStyle = fill;
  ctx.fillRect(mx - (w * SCALE) / 2, my - (d * SCALE) / 2, w * SCALE, d * SCALE);
}

function polygon(ctx: CanvasRenderingContext2D, points: [number, number][], fill: string, stroke?: string) {
  ctx.beginPath();
  points.forEach(([x, y], index) => index ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 0.7;
    ctx.stroke();
  }
}

function footprintPoints(x: number, z: number, ry: number, halfW: number, halfD: number): [number, number][] {
  const cos = Math.cos(ry), sin = Math.sin(ry);
  return [[-halfW, -halfD], [halfW, -halfD], [halfW, halfD], [-halfW, halfD]].map(([lx, lz]) =>
    toMap(x + lx * cos + lz * sin, z - lx * sin + lz * cos));
}

/** Minimapa compacto do mundo rural, com norte para cima (+z). */
export class Minimap {
  private ctx: CanvasRenderingContext2D | null;
  private lastDraw = -Infinity;

  constructor(private canvas: HTMLCanvasElement) {
    this.ctx = canvas.getContext('2d');
  }

  update(world: World, pos: { x: number; z: number }, aim: { x: number; z: number }) {
    const now = performance.now();
    if (now - this.lastDraw < 180) return;
    this.lastDraw = now;
    const ctx = this.ctx;
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#121711';
    ctx.fillRect(0, 0, SIZE, SIZE);

    // Grelha discreta de 8 m.
    ctx.strokeStyle = 'rgba(169, 187, 104, 0.08)';
    ctx.lineWidth = 1;
    for (let v = -24; v <= 24; v += 8) {
      const [x] = toMap(v, 0);
      const [, y] = toMap(0, v);
      ctx.beginPath();
      ctx.moveTo(Math.round(x) + 0.5, 0);
      ctx.lineTo(Math.round(x) + 0.5, SIZE);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, Math.round(y) + 0.5);
      ctx.lineTo(SIZE, Math.round(y) + 0.5);
      ctx.stroke();
    }

    rect(ctx, 0, 0, 14, 14, '#3d3525');
    rect(ctx, 0, 0, 64, 7, '#34383b');
    rect(ctx, 0, 0, 7, 64, '#34383b');
    rect(ctx, 0, RAIL_Z, 64, 2.8, '#4a4033');
    rect(ctx, 0, RAIL_Z - 0.7, 64, 0.3, '#6c7174');
    rect(ctx, 0, RAIL_Z + 0.7, 64, 0.3, '#6c7174');

    for (const footprint of world.footprints) {
      const points = footprintPoints(footprint.x, footprint.z, footprint.ry, footprint.halfW, footprint.halfD);
      const fill = footprint.kind === 'building' ? '#697452' : footprint.kind === 'vehicle' ? '#59636a' : '#444c3c';
      polygon(ctx, points, fill, footprint.kind === 'building' ? '#b3c47a' : 'rgba(20, 25, 20, 0.7)');
    }

    for (const point of world.stationPoints) {
      const [x, y] = toMap(point.x, point.z);
      ctx.fillStyle = '#dda94c';
      ctx.fillRect(Math.round(x) - 1, Math.round(y) - 1, 3, 3);
    }

    ctx.fillStyle = 'rgba(221, 169, 76, 0.55)';
    for (const pickup of world.pickups.snapshot()) {
      const [x, y] = toMap(pickup.x, pickup.z);
      ctx.fillRect(Math.round(x), Math.round(y), 1, 1);
    }

    for (const mob of world.mobs) {
      if (mob.dead) continue;
      const [x, y] = toMap(mob.pos.x, mob.pos.z);
      ctx.fillStyle = mob.kind === 'boss' ? '#ff7a58' : mob.aggro > 0 ? '#d3694a' : '#98a288';
      const size = mob.kind === 'boss' ? 3 : 2;
      ctx.fillRect(Math.round(x) - 1, Math.round(y) - 1, size, size);
    }

    const [px, py] = toMap(pos.x, pos.z);
    const facing = Math.atan2(aim.x, aim.z);
    ctx.save();
    ctx.translate(px, py);
    ctx.rotate(facing);
    ctx.beginPath();
    ctx.moveTo(0, -5);
    ctx.lineTo(3.4, 4);
    ctx.lineTo(0, 2.4);
    ctx.lineTo(-3.4, 4);
    ctx.closePath();
    ctx.fillStyle = '#e8efb9';
    ctx.fill();
    ctx.strokeStyle = '#14180f';
    ctx.lineWidth = 0.8;
    ctx.stroke();
    ctx.restore();

    ctx.font = '8px monospace';
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(205, 220, 172, 0.75)';
    ctx.fillText('N', CENTER, 9);
    ctx.fillText('S', CENTER, SIZE - 3);
    ctx.fillText('O', 6, CENTER + 3);
    ctx.fillText('E', SIZE - 6, CENTER + 3);
  }
}
