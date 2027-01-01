// Records short videos of the player animations for frame-by-frame review.
// Usage: node scripts/anim-videos.mjs [outDir]
import { createRequire } from 'node:module';
import { existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { serveDirectory } from './static-server.mjs';
import { chromiumOptions } from './browser.mjs';
import { execFileSync } from 'node:child_process';

// Use the local Playwright package first, then fall back to the global install on this machine.
function loadPlaywright() {
  const loaders = [
    () => createRequire(import.meta.url)('playwright'),
    () => createRequire('/usr/lib/node_modules/@playwright/cli/node_modules/')('playwright'),
  ];
  for (const load of loaders) {
    try {
      return load();
    } catch {
      // Try the next location.
    }
  }
  throw new Error('Playwright not found. Run npm ci and npx playwright install chromium.');
}
const { chromium } = loadPlaywright();

const outDir = resolve(process.argv[2] || '/tmp/opencode/zm-anim-videos');
mkdirSync(outDir, { recursive: true });
const framesRoot = join(tmpdir(), 'zm-anim-frames');
rmSync(framesRoot, { recursive: true, force: true });
mkdirSync(framesRoot, { recursive: true });

function findChromium() {
  const base = join(homedir(), '.cache/ms-playwright');
  if (!existsSync(base)) return undefined;
  for (const dir of readdirSync(base).filter(d => d.startsWith('chromium_headless_shell-')).sort().reverse()) {
    const path = join(dir, 'chrome-headless-shell-linux64', 'chrome-headless-shell');
    if (existsSync(join(base, path))) return join(base, path);
  }
  return undefined;
}

const server = await serveDirectory(resolve('dist'));
const appUrl = server.url + '/index.html';
const url = appUrl + '#debug&pause=1&x=2&z=6&zoom=5';
const clip = { x: 390, y: 370, width: 420, height: 460 };
const FPS = 24;
const DT = 1 / FPS;
const SIDE = Math.SQRT1_2;

const browser = await chromium.launch(chromiumOptions(findChromium()));
const page = await browser.newPage({ viewport: { width: 1200, height: 1200 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(url);
await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
await page.evaluate(() => { document.querySelector('#hud').hidden = true; });

// Keeps the camera exactly centred on the player during recordings.
const step = (frames = 1) => page.evaluate(([n, dt]) => {
  const game = window.__zm;
  for (let i = 0; i < n; i++) {
    game.cam.initialized = false;
    game.step(dt, 1);
  }
}, [frames, DT]);

async function ensureStanding() {
  if (await page.evaluate(() => window.__zm.motion().crouched)) {
    await page.keyboard.press('Control');
    await step(1);
  }
  if (await page.evaluate(() => !window.__zm.motion().grounded)) await step(24);
}

async function reset() {
  await page.evaluate(() => {
    const game = window.__zm;
    game.setInput([]);
    game.equip(null);
    game.setAmmo(30);
    game.setPos(2, 6);
    game.aim.x = Math.SQRT1_2;
    game.aim.z = -Math.SQRT1_2;
    game.cam.initialized = false;
    game.step(0, 1);
  });
}

async function record(name, frames, prepare) {
  const dir = join(framesRoot, name);
  mkdirSync(dir, { recursive: true });
  await prepare();
  for (let i = 0; i < frames; i++) {
    if (i > 0) await step(1);
    await page.screenshot({ path: join(dir, `frame-${String(i).padStart(3, '0')}.png`), clip });
  }
  const video = join(outDir, `${name}.mp4`);
  execFileSync('ffmpeg', [
    '-y', '-loglevel', 'error', '-framerate', String(FPS),
    '-i', join(dir, 'frame-%03d.png'),
    '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-movflags', '+faststart', video,
  ]);
  console.log(`video: ${name}.mp4 (${frames} frames)`);
}

await reset();
await ensureStanding();

await record('walk', 26, async () => {
  await reset();
  await page.evaluate(() => window.__zm.setInput(['d']));
  await step(2);
});

await record('jog', 24, async () => {
  await reset();
  await page.keyboard.down('Shift');
  await step(2);
  await page.keyboard.up('Shift');
  await page.evaluate(() => window.__zm.setInput(['d']));
  await step(2);
});

await record('run', 24, async () => {
  await reset();
  await page.evaluate(() => window.__zm.setInput(['d', 'shift']));
  await step(18);
});

await record('crouch-idle', 30, async () => {
  await reset();
  await ensureStanding();
  await page.keyboard.press('Control');
  await step(4);
});

await record('crouch-walk', 38, async () => {
  await reset();
  if (!(await page.evaluate(() => window.__zm.motion().crouched))) {
    await page.keyboard.press('Control');
    await step(2);
  }
  await page.evaluate(() => window.__zm.setInput(['d']));
  await step(2);
});

await record('jump', 22, async () => {
  await reset();
  await ensureStanding();
  await page.keyboard.press('Space');
});

for (const [name, weapon, frames] of [
  ['attack-knife', 'knife', 18],
  ['attack-swing', 'wooden_bat', 22],
  ['attack-axe', 'melee_axe', 24],
  ['attack-pistol', 'pistol', 16],
  ['attack-rifle', 'rifle', 14],
  ['attack-shotgun', 'shotgun', 22],
]) {
  await record(name, frames, async () => {
    await reset();
    await ensureStanding();
    await page.evaluate(id => {
      const game = window.__zm;
      game.setAmmo(30);
      game.equip(id);
      game.aim.x = Math.SQRT1_2;
      game.aim.z = -Math.SQRT1_2;
      game.cam.initialized = false;
      game.step(0, 1);
      game.attack();
    }, weapon);
  });
}

// Contact sheets (4x2 or 3x3) to review the videos without a player.
for (const [name, fps, tile] of [
  ['walk', 8, '4x2'], ['jog', 8, '4x2'], ['run', 8, '4x2'], ['crouch-idle', 4, '4x2'], ['crouch-walk', 6, '3x3'],
  ['jump', 8, '4x2'], ['attack-knife', 8, '4x2'], ['attack-swing', 8, '4x2'], ['attack-axe', 8, '4x2'],
  ['attack-pistol', 8, '4x2'], ['attack-rifle', 8, '4x2'], ['attack-shotgun', 8, '4x2'],
]) {
  execFileSync('ffmpeg', [
    '-y', '-loglevel', 'error', '-i', join(outDir, `${name}.mp4`),
    '-vf', `fps=${fps},scale=240:-1,tile=${tile}:padding=2:margin=2:color=0x1b1e1a`,
    '-frames:v', '1', join(outDir, `${name}-sheet.png`),
  ]);
}

// Game screenshots: translucent occlusion and the hover tooltip over an item.
const shots = await browser.newPage({ viewport: { width: 1280, height: 800 } });
await shots.goto(appUrl + '#debug&pause=1&x=-17.5&z=12.5&zoom=6');
await shots.waitForFunction(() => window.__zm, null, { timeout: 20000 });
await shots.evaluate(() => { window.__zm.setPos(-17.5, 12.5); window.__zm.step(0, 1); });
await shots.screenshot({ path: join(outDir, 'oclusao-posto.png') });
await shots.evaluate(() => { window.__zm.setPos(-16, -13); window.__zm.step(0, 1); });
await shots.screenshot({ path: join(outDir, 'oclusao-casa.png') });
await shots.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
const tipPickup = await shots.evaluate(() => window.__zm.pickups().find(p => p.stacks[0]?.id === 'tshirt'));
const tipAt = await shots.evaluate(([x, z]) => window.__zm.screenOf(x, z, 0.2), [tipPickup.x, tipPickup.z]);
await shots.mouse.move(tipAt.x, tipAt.y);
await shots.waitForFunction(() => !document.querySelector('#item-tooltip')?.hidden);
await shots.screenshot({ path: join(outDir, 'dica-item.png') });
await shots.close();

await browser.close();
await server.close();
rmSync(framesRoot, { recursive: true, force: true });
if (errors.length) throw new Error(`Console errors in the videos: ${errors.join('; ')}`);
console.log(`Videos saved to ${outDir}`);
