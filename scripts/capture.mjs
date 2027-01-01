// Captures frame by frame to validate animations, movement and layout.
// Usage: node scripts/capture.mjs [layout|walk|chase|motion|all|inventory] [outDir]
// Uses the local Playwright package, or the system install as a fallback.
import { createRequire } from 'node:module';
import { mkdirSync, readdirSync, existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { serveDirectory } from './static-server.mjs';
import { chromiumOptions } from './browser.mjs';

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

const mode = process.argv[2] || 'all';
const outDir = process.argv[3] || '/tmp/opencode/zm-frames';
mkdirSync(outDir, { recursive: true });

function findChromium() {
  const base = join(homedir(), '.cache/ms-playwright');
  if (!existsSync(base)) return undefined;
  const dirs = readdirSync(base).filter(d => d.startsWith('chromium_headless_shell-')).sort().reverse();
  for (const d of dirs) {
    const p = join(base, d, 'chrome-headless-shell-linux64', 'chrome-headless-shell');
    if (existsSync(p)) return p;
  }
  return undefined;
}

const server = await serveDirectory(resolve(process.cwd(), 'dist'));
const url = server.url + '/index.html#debug&pause=1';

async function openPage(browser, hash = '', viewport = { width: 960, height: 600 }) {
  const page = await browser.newPage({ viewport });
  const logs = [];
  page.on('console', m => logs.push(`${m.type()}: ${m.text()}`));
  page.on('pageerror', e => logs.push(`PAGEERROR: ${e.message}`));
  await page.goto(url + hash);
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  return { page, logs };
}

async function layout(browser) {
  const page = await browser.newPage({ viewport: { width: 1000, height: 1000 } });
  const logs = [];
  page.on('console', m => logs.push(`${m.type()}: ${m.text()}`));
  page.on('pageerror', e => logs.push(`PAGEERROR: ${e.message}`));
  await page.goto(url + '&top=1&x=0&z=0&zoom=32.5');
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  const issues = await page.evaluate(() => window.__zm.layout);
  console.log('LAYOUT ISSUES:', issues.length ? issues : 'none');
  if (process.env.DUMP_FOOTPRINTS) {
    const fp = await page.evaluate(() => window.__zm.footprints);
    for (const f of fp) console.log(`${f.kind} ${f.label} @(${f.x},${f.z}) ${(f.halfW * 2).toFixed(1)}x${(f.halfD * 2).toFixed(1)} ry=${f.ry.toFixed(2)}`);
  }
  await page.evaluate(() => window.__zm.step(1 / 60, 2));
  await page.screenshot({ path: join(outDir, 'map-top.png') });
  console.log(logs.filter(l => !l.includes('Layout:')).join('\n'));
  await page.close();
}

async function walk(browser) {
  const { page, logs } = await openPage(browser, '&x=-6&z=3&zoom=6');
  await page.evaluate(() => window.__zm.setInput(['w']));
  for (let i = 0; i < 8; i++) {
    await page.evaluate(() => window.__zm.step(1 / 12, 1));
    await page.screenshot({ path: join(outDir, `walk-${String(i).padStart(2, '0')}.png`) });
  }
  const pos = await page.evaluate(() => ({ ...window.__zm.pos }));
  console.log('WALK end pos:', pos);
  console.log(logs.join('\n'));
  await page.close();
}

async function chase(browser) {
  // Player near zombie_a (-7,-6) to trigger the chase
  const { page, logs } = await openPage(browser, '&x=-7&z=-2&zoom=7');
  for (let i = 0; i < 12; i++) {
    await page.evaluate(() => window.__zm.step(1 / 12, 1));
    const ents = await page.evaluate(() => window.__zm.entities());
    if (i % 2 === 0 || i === 11) {
      console.log(`t=${((i + 1) / 12).toFixed(2)}s`, JSON.stringify(ents.filter(e => e.kind.startsWith('zombie')).slice(0, 2)));
      await page.screenshot({ path: join(outDir, `chase-${String(i).padStart(2, '0')}.png`) });
    }
  }
  console.log(logs.join('\n'));
  await page.close();
}

async function inventory(browser) {
  const { page, logs } = await openPage(browser, '&x=-0.9&z=6.8&zoom=5', { width: 1280, height: 900 });
  await page.evaluate(() => {
    const game = window.__zm;
    const axe = game.pickups().find(p => p.stacks[0]?.id === 'melee_axe');
    if (!axe) throw new Error('Axe missing from the world');
    game.setPos(axe.x, axe.z);
    if (!game.pickupNearest()) throw new Error('Axe unavailable');
    game.setPos(-0.9, 6.8);
    game.aim.x = -0.42;
    game.aim.z = 0.9075;
  });
  await page.keyboard.press('5');
  await page.evaluate(() => window.__zm.step(1 / 60, 2));
  await page.locator('#interaction').waitFor();
  await page.screenshot({ path: join(outDir, 'hud_world.png') });

  await page.evaluate(() => {
    const game = window.__zm;
    // The character starts in underwear with a full safe container.
    // Put on the T-shirt to make room for the capture items.
    for (const id of ['tshirt', 'food_can', 'ammo_box']) {
      const pickup = game.pickups().find(p => p.stacks[0]?.id === id);
      if (!pickup) throw new Error(`Item missing from the world: ${id}`);
      game.setPos(pickup.x, pickup.z);
      if (!game.pickupNearest()) throw new Error(`Pickup unavailable: ${id}`);
    }
    game.setPos(-0.9, 6.8);
    game.step(1 / 60, 2);
  });
  await page.keyboard.press('i');
  await page.locator('#inventory').waitFor();
  await page.evaluate(() => new Promise(resolve => {
    requestAnimationFrame(() => {
      window.__zm.step(1 / 60);
      requestAnimationFrame(resolve);
    });
  }));
  await page.screenshot({ path: join(outDir, 'inventory_open.png') });
  console.log(logs.join('\n'));
  if (logs.some(log => /^(error:|PAGEERROR:)/.test(log))) throw new Error('Errors during the inventory capture');
  await page.close();
}

async function motion(browser) {
  const dir = join(outDir, 'motion');
  mkdirSync(dir, { recursive: true });
  const { page, logs } = await openPage(browser, '&x=2&z=6&zoom=5', { width: 800, height: 800 });
  await page.evaluate(() => {
    document.querySelector('#hud').hidden = true;
    const game = window.__zm;
    game.setPos(2, 6);
    game.aim.x = Math.SQRT1_2;
    game.aim.z = Math.SQRT1_2;
    game.step(0, 1);
  });
  const shot = name => page.screenshot({
    path: join(dir, `${name}.png`), clip: { x: 260, y: 220, width: 280, height: 330 },
  });

  // Walk: one full cycle (~0.51 s) in 8 frames, facing the camera.
  await page.evaluate(() => window.__zm.setInput(['s']));
  await page.evaluate(() => window.__zm.step(1 / 60, 2));
  for (let i = 0; i < 8; i++) {
    await page.evaluate(() => window.__zm.step(0.065, 1));
    await shot(`walk-${i}`);
  }
  await page.evaluate(() => window.__zm.setInput([]));

  // Run: one full cycle (~0.49 s) in 8 frames.
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  await page.evaluate(() => window.__zm.setInput(['s', 'shift']));
  await page.evaluate(() => window.__zm.step(1 / 60, 2));
  for (let i = 0; i < 8; i++) {
    await page.evaluate(() => window.__zm.step(0.062, 1));
    await shot(`run-${i}`);
  }
  await page.evaluate(() => window.__zm.setInput([]));

  // Crouched: Idle and one CrouchWalk cycle (~0.79 s) in 8 frames.
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  await page.keyboard.press('Control');
  await page.evaluate(() => window.__zm.step(1 / 60, 2));
  await shot('crouch-idle');
  await page.evaluate(() => window.__zm.setInput(['s']));
  for (let i = 0; i < 8; i++) {
    await page.evaluate(() => window.__zm.step(0.1, 1));
    await shot(`crouch-walk-${i}`);
  }
  await page.evaluate(() => window.__zm.setInput([]));

  // Jump: full arc (~0.7 s) in 8 frames and the landing.
  await page.keyboard.press('Control');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  await page.keyboard.press('Space');
  for (let i = 0; i < 8; i++) {
    await page.evaluate(() => window.__zm.step(0.09, 1));
    await shot(`jump-${i}`);
  }
  await page.evaluate(() => window.__zm.step(0.1, 1));
  await shot('jump-land');
  if (logs.some(log => /^(error:|PAGEERROR:)/.test(log))) {
    throw new Error('Errors during the motion capture');
  }
  console.log(logs.join('\n'));
  await page.close();
}

const browser = await chromium.launch(chromiumOptions(findChromium()));
try {
  if (mode === 'layout' || mode === 'all') await layout(browser);
  if (mode === 'walk' || mode === 'all') await walk(browser);
  if (mode === 'chase' || mode === 'all') await chase(browser);
  if (mode === 'motion' || mode === 'all') await motion(browser);
  if (mode === 'inventory') await inventory(browser);
} finally {
  await browser.close();
  await server.close();
}
