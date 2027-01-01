import { RAIL_Z, WORLD_HALF, type World } from '../world';
import { ROLE_ACCENTS, ROLE_MINIMAP_LETTERS } from '../raid/layout';

const SIZE = 132;
const CENTER = SIZE / 2;

function scaleFor(world: World) {
  const half = world.zone === 'raid' ? 44 : WORLD_HALF;
  return SIZE / (half * 2 + 4);
}

function toMap(x: number, z: number, scale: number): [number, number] {
  return [CENTER + x * scale, CENTER - z * scale];
}

function rect(ctx: CanvasRenderingContext2D, x: number, z: number, w: number, d: number, fill: string, scale: number) {
  const [mx, my] = toMap(x, z, scale);
  ctx.fillStyle = fill;
  ctx.fillRect(mx - (w * scale) / 2, my - (d * scale) / 2, w * scale, d * scale);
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

function footprintPoints(x: number, z: number, ry: number, halfW: number, halfD: number, scale: number): [number, number][] {
  const cos = Math.cos(ry), sin = Math.sin(ry);
  return [[-halfW, -halfD], [halfW, -halfD], [halfW, halfD], [-halfW, halfD]].map(([lx, lz]) =>
    toMap(x + lx * cos + lz * sin, z - lx * sin + lz * cos, scale));
}

function hexColor(value: number) {
  return `#${value.toString(16).padStart(6, '0')}`;
}

function iconBackdrop(ctx: CanvasRenderingContext2D, x: number, y: number) {
  ctx.beginPath();
  ctx.arc(x, y, 6.4, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(15, 19, 14, 0.72)';
  ctx.fill();
}

function drawTrainIcon(ctx: CanvasRenderingContext2D, x: number, y: number) {
  ctx.save();
  ctx.translate(x, y);
  ctx.strokeStyle = '#14180f';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(-6, 4);
  ctx.lineTo(6, 4);
  ctx.stroke();
  ctx.fillStyle = '#ffd37a';
  ctx.strokeStyle = '#14180f';
  ctx.lineWidth = 0.9;
  ctx.beginPath();
  ctx.roundRect(-5.5, -3.2, 11, 5.4, 1.2);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#f0b34d';
  ctx.fillRect(2.2, -4.7, 2.2, 1.8);
  ctx.strokeRect(2.2, -4.7, 2.2, 1.8);
  ctx.fillStyle = '#2b2a24';
  ctx.fillRect(-4.4, -2.2, 1.9, 1.7);
  ctx.fillRect(-1.9, -2.2, 1.9, 1.7);
  ctx.fillRect(0.6, -2.2, 1.9, 1.7);
  ctx.fillStyle = '#14180f';
  ctx.beginPath();
  ctx.arc(-3, 2.6, 1.2, 0, Math.PI * 2);
  ctx.arc(3, 2.6, 1.2, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawCarIcon(ctx: CanvasRenderingContext2D, x: number, y: number) {
  ctx.save();
  ctx.translate(x, y);
  ctx.beginPath();
  ctx.moveTo(-5.5, 2);
  ctx.lineTo(-4.9, -0.6);
  ctx.lineTo(-2.4, -0.6);
  ctx.lineTo(-1.4, -3);
  ctx.lineTo(1.9, -3);
  ctx.lineTo(3.1, -0.6);
  ctx.lineTo(5, -0.6);
  ctx.lineTo(5.5, 2);
  ctx.closePath();
  ctx.fillStyle = '#ffd37a';
  ctx.strokeStyle = '#14180f';
  ctx.lineWidth = 0.9;
  ctx.fill();
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(-0.9, -2.4);
  ctx.lineTo(1.5, -2.4);
  ctx.lineTo(2.3, -0.9);
  ctx.lineTo(-1.7, -0.9);
  ctx.closePath();
  ctx.fillStyle = '#2b2a24';
  ctx.fill();
  ctx.fillStyle = '#14180f';
  ctx.beginPath();
  ctx.arc(-3, 2.4, 1.3, 0, Math.PI * 2);
  ctx.arc(3, 2.4, 1.3, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

/** Compact minimap of the rural world, with north up (+z). */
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
    const scale = scaleFor(world);
    const raid = world.zone === 'raid';
    ctx.fillStyle = '#121711';
    ctx.fillRect(0, 0, SIZE, SIZE);

    // Subtle 8 m grid.
    ctx.strokeStyle = 'rgba(169, 187, 104, 0.08)';
    ctx.lineWidth = 1;
    for (let v = -24; v <= 24; v += 8) {
      const [x] = toMap(v, 0, scale);
      const [, y] = toMap(0, v, scale);
      ctx.beginPath();
      ctx.moveTo(Math.round(x) + 0.5, 0);
      ctx.lineTo(Math.round(x) + 0.5, SIZE);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, Math.round(y) + 0.5);
      ctx.lineTo(SIZE, Math.round(y) + 0.5);
      ctx.stroke();
    }

    const span = raid ? 88 : 64;
    const railZ = raid ? 39 : RAIL_Z;
    rect(ctx, 0, 0, 14, 14, '#3d3525', scale);
    rect(ctx, 0, 0, span, 7, '#34383b', scale);
    rect(ctx, 0, 0, 7, span, '#34383b', scale);
    if (raid) {
      // Sidewalks and centre dashes make the town streets read clearly.
      for (const side of [-1, 1]) {
        for (const [x0, x1] of [[-43.2, -7], [7, 43.2]] as const) {
          rect(ctx, (x0 + x1) / 2, side * 4.05, x1 - x0, 1.1, '#565852', scale);
        }
        for (const [z0, z1] of [[-43.2, -7], [7, 36.4]] as const) {
          rect(ctx, side * 4.05, (z0 + z1) / 2, 1.1, z1 - z0, '#565852', scale);
        }
      }
      for (const x of [-26, -13, 13, 26]) {
        for (let z = -2.6; z <= 2.6; z += 1.3) rect(ctx, x, z, 1.8, 0.45, '#8e8a7b', scale);
      }
      for (let i = -40; i <= 40; i += 8) {
        if (Math.abs(i) < 6) continue;
        rect(ctx, i, 0, 2.4, 0.25, '#8f8a7b', scale);
        rect(ctx, 0, i, 0.25, 2.4, '#8f8a7b', scale);
      }
      // Paved walks from the sidewalk to each entrance.
      for (const [x, z0, z1] of [
        [-26, 4.6, 6.4], [26, 4.6, 6.4], [-26, -6.4, -4.6], [26, -6.4, -4.6],
        [-12, 4.6, 14.6], [12, 4.6, 14.6], [-14, -18.4, -4.6], [14, -18.4, -4.6],
      ] as const) {
        rect(ctx, x, (z0 + z1) / 2, 1.5, Math.abs(z1 - z0), '#5c5d57', scale);
      }
    }
    rect(ctx, 0, railZ, span, 2.8, '#4a4033', scale);
    if (raid) {
      ctx.strokeStyle = '#2f2820';
      ctx.lineWidth = 1;
      for (let i = -43; i <= 43; i += 4) {
        const [x, y] = toMap(i, railZ, scale);
        ctx.beginPath();
        ctx.moveTo(Math.round(x) + 0.5, Math.round(y) - 2);
        ctx.lineTo(Math.round(x) + 0.5, Math.round(y) + 2);
        ctx.stroke();
      }
    }
    rect(ctx, 0, railZ - 0.7, span, 0.3, '#6c7174', scale);
    rect(ctx, 0, railZ + 0.7, span, 0.3, '#6c7174', scale);

    const layoutBuildings = raid ? world.raid?.layout.buildings ?? [] : [];
    for (const footprint of world.footprints) {
      const points = footprintPoints(footprint.x, footprint.z, footprint.ry, footprint.halfW, footprint.halfD, scale);
      if (raid && footprint.kind === 'building') {
        let role: (typeof layoutBuildings)[number]['role'] | undefined;
        let nearest = Infinity;
        for (const building of layoutBuildings) {
          const distance = Math.hypot(building.x - footprint.x, building.z - footprint.z);
          if (distance < nearest) {
            nearest = distance;
            role = building.role;
          }
        }
        if (role && nearest < 2.5) {
          polygon(ctx, points, hexColor(ROLE_ACCENTS[role]), '#141a12');
          const letter = ROLE_MINIMAP_LETTERS[role];
          if (letter) {
            const [mx, my] = toMap(footprint.x, footprint.z, scale);
            ctx.font = 'bold 7px monospace';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillStyle = '#141711';
            ctx.fillText(letter, mx, my + 0.5);
            ctx.textBaseline = 'alphabetic';
          }
          continue;
        }
      }
      const fill = footprint.kind === 'building' ? '#697452' : footprint.kind === 'vehicle' ? '#59636a' : '#444c3c';
      polygon(ctx, points, fill, footprint.kind === 'building' ? '#b3c47a' : 'rgba(20, 25, 20, 0.7)');
    }

    for (const point of world.stationPoints) {
      const [x, y] = toMap(point.x, point.z, scale);
      if (raid && point.kind === 'train_extract') {
        iconBackdrop(ctx, x, y);
        drawTrainIcon(ctx, x, y);
        continue;
      }
      if (raid && point.kind === 'car_extract') {
        iconBackdrop(ctx, x, y);
        drawCarIcon(ctx, x, y);
        continue;
      }
      ctx.fillStyle = '#dda94c';
      ctx.fillRect(Math.round(x) - 1, Math.round(y) - 1, 3, 3);
    }

    ctx.fillStyle = 'rgba(221, 169, 76, 0.55)';
    for (const pickup of world.pickups.snapshot()) {
      const [x, y] = toMap(pickup.x, pickup.z, scale);
      ctx.fillRect(Math.round(x), Math.round(y), 1, 1);
    }

    for (const mob of world.mobs) {
      if (mob.dead) continue;
      const [x, y] = toMap(mob.pos.x, mob.pos.z, scale);
      ctx.fillStyle = mob.kind === 'boss' ? '#ff7a58' : mob.aggro > 0 ? '#d3694a' : '#98a288';
      const size = mob.kind === 'boss' ? 3 : 2;
      ctx.fillRect(Math.round(x) - 1, Math.round(y) - 1, size, size);
    }

    const [px, py] = toMap(pos.x, pos.z, scale);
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
    ctx.fillText('W', 6, CENTER + 3);
    ctx.fillText('E', SIZE - 6, CENTER + 3);
  }
}
