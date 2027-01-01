// Focused regression: movement with panels open, reach while walking and cutaway.
// Usage: node scripts/verify.mjs [path/to/index.html]
import { createRequire } from 'node:module';
import { existsSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { availableParallelism } from 'node:os';
import { dirname } from 'node:path';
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

const html = resolve(process.argv[2] || 'dist/index.html');
if (!existsSync(html)) throw new Error(`Missing build: ${html}. Run npm run build first.`);
const server = await serveDirectory(dirname(html));
const appUrl = `${server.url}/index.html`;
const base = appUrl + '#debug&pause=1';

function findChromium() {
  const dir = join(homedir(), '.cache/ms-playwright');
  if (!existsSync(dir)) return undefined;
  for (const name of readdirSync(dir).filter(d => d.startsWith('chromium_headless_shell-')).sort().reverse()) {
    const path = join(dir, name, 'chrome-headless-shell-linux64', 'chrome-headless-shell');
    if (existsSync(path)) return path;
  }
  return undefined;
}

function assert(ok, message) {
  if (!ok) throw new Error(message);
  console.log(`ok - ${message}`);
}

async function open(browser, hash = '', viewport = { width: 960, height: 600 }) {
  const page = await browser.newPage({ viewport });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text());
  });
  await page.goto(base + hash);
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  return { page, errors };
}

const step = (page, frames = 1, dt = 1 / 60) =>
  page.evaluate(([n, d]) => window.__zm.step(d, n), [frames, dt]);
const position = page => page.evaluate(() => ({ ...window.__zm.pos }));
const distance = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
const groundLabels = page => page.evaluate(() =>
  [...document.querySelectorAll('#nearby-list [data-action^="ground-"]')].map(el => el.getAttribute('aria-label')));
const containerIds = page => page.evaluate(() =>
  [...document.querySelectorAll('#nearby-list [data-action^="container-"]')].map(el => el.dataset.action));
const cutaway = page => page.evaluate(() => window.__zm.cutaway());
const byLabel = (state, label) => state.find(entry => entry.label === label);
const roof = (building, prefix) => building.roofs.find(group => group.label.startsWith(prefix));

const inventory = page => page.evaluate(() => window.__zm.inventory());
const vitals = page => page.evaluate(() => window.__zm.vitals());
const skills = async page => {
  await page.evaluate(() => window.__zm.openTab('skills'));
  return page.locator('#skill-panel .skill').evaluateAll(rows => Object.fromEntries(rows.map(row => [
    row.querySelector('strong')?.textContent ?? '',
    { level: Number(row.querySelector('.skill-level')?.textContent), xp: row.querySelector('small')?.textContent ?? '' },
  ])));
};
const closePanel = async page => {
  if (await page.locator('#inventory').isVisible()) {
    await page.keyboard.press('Tab');
    await step(page, 1);
  }
};
const openPanel = async page => {
  if (!(await page.locator('#inventory').isVisible())) {
    await page.keyboard.press('Tab');
    await step(page, 1);
  }
};
const pickItem = async (page, id) => {
  const ok = await page.evaluate(itemId => {
    const g = window.__zm;
    const pickup = g.pickups().find(entry => entry.stacks[0]?.id === itemId && !entry.bag);
    if (!pickup) return false;
    g.setPos(pickup.x, pickup.z);
    g.step(0, 1);
    return g.pickupNearest();
  }, id);
  await step(page, 1);
  return ok;
};
const itemCounts = page => page.evaluate(() => {
  const state = window.__zm.inventory();
  const counts = {};
  const add = (id, quantity) => { counts[id] = (counts[id] ?? 0) + quantity; };
  for (const cells of Object.values(state.containers)) for (const cell of cells) if (cell) add(cell.id, cell.quantity);
  for (const id of Object.values(state.clothing)) if (id) add(id, 1);
  return counts;
});
const contextAction = async (page, locator, label) => {
  await locator.click({ button: 'right' });
  await step(page, 1);
  const labels = (await page.locator('#context-menu button').allInnerTexts()).map(text => text.trim());
  if (!labels.includes(label)) throw new Error(`Option "${label}" missing from menu: ${labels.join(', ')}`);
  await page.locator('#context-menu button').filter({ hasText: new RegExp(`^${label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`) }).first().click();
  await step(page, 1);
};
const takeContainer = async (page, id) => {
  await openPanel(page);
  await page.locator(`#nearby-list [data-action="container-${id}"]`).click();
  await step(page, 1);
  await page.locator(`#nearby-list [data-action="take-${id}"]`).click();
  await step(page, 1);
  await closePanel(page);
};

async function movement(browser) {
  const { page, errors } = await open(browser, '&x=-6&z=3&zoom=6');
  await step(page, 1, 0);
  const start = await position(page);

  // Key held before opening, while the panel is open and after closing.
  await page.keyboard.down('w');
  await step(page, 15);
  const beforeOpen = await position(page);
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isVisible(), 'Tab opens the inventory');
  await step(page, 25);
  const whileOpen = await position(page);
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isHidden(), 'Tab closes the inventory');
  await step(page, 25);
  const afterClose = await position(page);
  await page.keyboard.up('w');
  await step(page, 5);
  const stopped = await position(page);
  assert(distance(start, beforeOpen) > 0.2, 'W moves before opening the inventory');
  assert(distance(beforeOpen, whileOpen) > 0.2, 'W keeps moving with the inventory open');
  assert(distance(whileOpen, afterClose) > 0.2, 'W keeps moving after closing the inventory');
  assert(distance(afterClose, stopped) < 1e-6, 'keyup stops movement');

  // New movement inside the panel and blur.
  await page.keyboard.press('Tab');
  const openPos = await position(page);
  await page.keyboard.down('d');
  await step(page, 25);
  const movedD = await position(page);
  await page.keyboard.up('d');
  await step(page, 3);
  const stoppedD = await position(page);
  assert(distance(openPos, movedD) > 0.2, 'D moves with the inventory open');
  assert(distance(movedD, stoppedD) < 1e-6, 'keyup of D stops movement');
  await page.keyboard.down('w');
  await step(page, 3);
  const beforeBlur = await position(page);
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await step(page, 3);
  const afterBlur = await position(page);
  await page.keyboard.up('w');
  assert(distance(beforeBlur, afterBlur) < 1e-6, 'blur clears movement keys');

  // Editable fields stay protected, even if focus arrives while walking.
  await page.evaluate(() => {
    const input = document.createElement('input');
    input.id = 'verify-input';
    document.body.append(input);
  });
  await page.evaluate(() => { window.__zm.setPos(1, 5.8); window.__zm.step(0, 1); });
  const startFocus = await position(page);
  await page.keyboard.down('w');
  await step(page, 15);
  const beforeFocus = await position(page);
  await page.evaluate(() => document.querySelector('#verify-input')?.focus());
  await step(page, 5);
  const afterFocus = await position(page);
  await step(page, 5);
  const stoppedFocus = await position(page);
  assert(distance(startFocus, beforeFocus) > 0.1, 'W moves before focusing an editable field');
  assert(distance(beforeFocus, afterFocus) < 1e-6, 'focus on an editable field stops movement');
  assert(distance(afterFocus, stoppedFocus) < 1e-6, 'movement stays stopped with an editable field focused');
  const beforeInput = await position(page);
  await page.keyboard.down('w');
  await step(page, 5);
  await page.keyboard.up('w');
  const afterInput = await position(page);
  await page.evaluate(() => document.querySelector('#verify-input')?.remove());
  assert(distance(beforeInput, afterInput) < 1e-6, 'W does not move with an editable field focused');

  // Ground proximity follows reach while walking with the panel open.
  await page.evaluate(() => { window.__zm.setPos(1, 5.8); window.__zm.step(0, 1); });
  assert((await groundLabels(page)).includes('Canned food'), 'nearby item appears in the Around you column');
  await page.keyboard.down('w');
  await step(page, 180);
  await page.keyboard.up('w');
  await step(page, 1, 0);
  assert(!(await groundLabels(page)).includes('Canned food'), 'item leaves the list when walking away');

  // Container follows reach while walking inside a house.
  await page.evaluate(() => { window.__zm.setPos(-12.8, -8); window.__zm.step(0, 1); });
  assert((await containerIds(page)).includes('container-house_a:fridge-0'), 'nearby furniture appears in reach');
  await page.keyboard.down('d');
  await step(page, 220);
  await page.keyboard.up('d');
  await step(page, 1, 0);
  assert(!(await containerIds(page)).includes('container-house_a:fridge-0'), 'furniture leaves the list when walking away');

  assert(errors.length === 0, `no console errors during movement (${errors.join('; ')})`);
  await page.close();
}

async function motionCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  const state = () => page.evaluate(() => window.__zm.motion());
  const reset = () => page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });

  // Walk: speed and cycle synced with the real stride (Walk_Loop, 32f).
  const start = await position(page);
  const idle = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  const walk = await state();
  const end = await position(page);
  await page.keyboard.up('w');
  const walkDist = distance(start, end);
  const walkTs = walk.speed / (1.388 / (32 / 24));
  assert(idle.anim === 'Idle' && idle.grounded && !idle.crouched, 'initial state standing still');
  assert(walk.anim === 'Walk' && walk.speed > 1.3 && walk.speed < 1.5, 'walk at ~1.4 m/s');
  assert(Math.abs(walk.timeScale - walkTs) < 0.02, 'walk timeScale follows the real speed');
  assert(Math.abs((walk.steps - idle.steps) - walkDist / 0.694) <= 1, 'steps fire at foot contact');

  // Jog: a quick Shift tap toggles jog (Jog at ~2.8 m/s).
  await reset();
  await page.keyboard.down('Shift');
  await step(page, 2);
  await page.keyboard.up('Shift');
  const jogStart = await position(page);
  const jog0 = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  const jog = await state();
  const jogEnd = await position(page);
  await page.keyboard.up('w');
  const jogDist = distance(jogStart, jogEnd);
  const jogTs = jog.speed / (2.55 / (22 / 24));
  assert(jog.anim === 'Jog' && jog.speed > 2.6 && jog.speed < 3.0, 'jog toggles with Shift and uses Jog at ~2.8 m/s');
  assert(Math.abs(jog.timeScale - jogTs) < 0.02, 'jog timeScale follows the real speed');
  assert(Math.abs((jog.steps - jog0.steps) - jogDist / 1.275) <= 1, 'jog steps synced');
  await page.keyboard.down('Shift');
  await step(page, 2);
  await page.keyboard.up('Shift');
  await step(page, 1);

  // Run: uses the Run clip with its own stride and synced steps.
  await reset();
  const runStart = await position(page);
  const run0 = await state();
  await page.keyboard.down('Shift');
  await page.keyboard.down('w');
  await step(page, 90);
  const run = await state();
  const runEnd = await position(page);
  await page.keyboard.up('w');
  await page.keyboard.up('Shift');
  const runDist = distance(runStart, runEnd);
  const runTs = run.speed / (2.65 / (16 / 24));
  assert(run.anim === 'Run' && run.speed > 4.1 && run.speed < 4.6, 'run uses Run at ~4.34 m/s');
  assert(Math.abs(run.timeScale - runTs) < 0.02, 'run timeScale follows the real speed');
  assert(Math.abs((run.steps - run0.steps) - runDist / 1.325) <= 1, 'run steps synced');

  // Crouch: Control toggles, lowers speed and uses CrouchIdle/CrouchWalk.
  await reset();
  await page.keyboard.press('Control');
  await step(page, 2);
  let crouch = await state();
  assert(crouch.crouched && crouch.anim === 'CrouchIdle', 'Control crouches and shows CrouchIdle');
  const crouchStart = await position(page);
  const crouch0 = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  crouch = await state();
  const crouchEnd = await position(page);
  await page.keyboard.up('w');
  const crouchDist = distance(crouchStart, crouchEnd);
  const crouchTs = crouch.speed / (1.18 / (48 / 24));
  assert(crouch.anim === 'CrouchWalk' && crouch.speed > 0.80 && crouch.speed < 1.00, 'crouched walk at ~0.90 m/s');
  assert(Math.abs(crouch.timeScale - crouchTs) < 0.02, 'crouched timeScale follows the real speed');
  assert(Math.abs((crouch.steps - crouch0.steps) - crouchDist / 0.59) <= 1, 'crouched steps synced');
  await page.keyboard.press('Control');
  await step(page, 2);
  crouch = await state();
  assert(!crouch.crouched && crouch.anim === 'Idle', 'Control stands back up');

  // Jump: Space lifts off, reaches the apex and lands, returning to Idle.
  await reset();
  await page.keyboard.press('Space');
  await step(page, 1);
  let air = await state();
  assert(!air.grounded && air.anim === 'Jump' && air.jumpHeight > 0, 'Space starts the jump with Jump');
  await step(page, 15);
  const apex = await state();
  assert(!apex.grounded && apex.jumpHeight > 0.5, 'jump reaches the apex');
  await page.evaluate(() => window.__zm.attack());
  await step(page, 1);
  const attackedAir = await state();
  assert(attackedAir.anim === 'Jump' && !attackedAir.grounded, 'attack is ignored during the jump');
  await page.keyboard.press('Space');
  await step(page, 1);
  const secondSpace = await state();
  assert(!secondSpace.grounded && secondSpace.jumpHeight > 0.4, 'second Space in the air does not restart the jump');
  await step(page, 26);
  const landed = await state();
  assert(landed.grounded && landed.jumpHeight === 0 && landed.anim === 'JumpLand', 'standing landing uses JumpLand');
  await step(page, 40);
  const recovered = await state();
  assert(recovered.grounded && recovered.anim === 'Idle', 'jump lands and returns to Idle');

  // Jumping from crouched stands the character up and Control is ignored in the air.
  await page.keyboard.press('Control');
  await step(page, 1);
  await page.keyboard.press('Space');
  await step(page, 1);
  const fromCrouch = await state();
  assert(!fromCrouch.crouched && !fromCrouch.grounded && fromCrouch.anim === 'Jump', 'jumping cancels crouching');
  await page.keyboard.press('Control');
  await step(page, 1);
  const midair = await state();
  assert(!midair.crouched && !midair.grounded, 'Control is ignored during the jump');
  await step(page, 60);

  // Space jumps even with a HUD button focused and the panel closed.
  await page.evaluate(() => document.querySelector('#inventory-toggle')?.focus());
  await page.keyboard.press('Space');
  await step(page, 1);
  const focusedJump = await state();
  assert(!focusedJump.grounded && focusedJump.anim === 'Jump', 'Space jumps with a button focused and the panel closed');
  await step(page, 60);
  await page.evaluate(() => document.activeElement instanceof HTMLElement && document.activeElement.blur());

  assert(errors.length === 0, `no console errors during movement (${errors.join('; ')})`);
  await page.close();
}

async function interactionCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  // The mouse no longer aims or turns the character; only movement sets direction.
  await page.evaluate(() => { window.__zm.aim.x = 0; window.__zm.aim.z = -1; window.__zm.step(0, 1); });
  const before = await page.evaluate(() => ({ ...window.__zm.aim }));
  await page.mouse.move(120, 120);
  await page.mouse.move(700, 420);
  const after = await page.evaluate(() => ({ ...window.__zm.aim }));
  assert(Math.abs(after.x - before.x) < 1e-9 && Math.abs(after.z - before.z) < 1e-9,
    'moving the mouse does not change aim');
  await page.keyboard.down('d');
  await step(page, 8);
  await page.keyboard.up('d');
  const movedAim = await page.evaluate(() => ({ ...window.__zm.aim }));
  assert(movedAim.x > 0.6 && movedAim.z < -0.6, 'walking turns the character toward movement');

  // Hovering over a ground item shows name and description.
  const pickup = await page.evaluate(() => window.__zm.pickups().find(p => p.stacks[0]?.id === 'tshirt'));
  assert(!!pickup, 'tshirt pickup present');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  const pt = await page.evaluate(([x, z]) => window.__zm.screenOf(x, z, 0.2), [pickup.x, pickup.z]);
  await page.mouse.move(pt.x, pt.y);
  await page.waitForFunction(() => !document.querySelector('#item-tooltip')?.hidden);
  const tip = await page.locator('#item-tooltip').innerText();
  assert(tip.includes('T-shirt'), 'hovering over an item shows the name');
  assert(await page.evaluate(() => document.querySelector('#stage canvas').style.cursor === 'pointer'),
    'cursor changes over an item');
  await page.mouse.move(5, 5);
  assert(await page.locator('#item-tooltip').isHidden(), 'tooltip disappears outside items');

  // Weapons show stats in the hover tooltip.
  const bat = await page.evaluate(() => window.__zm.pickups().find(p => p.stacks[0]?.id === 'wooden_bat'));
  assert(!!bat, 'bat pickup present');
  await page.evaluate(([x, z]) => { window.__zm.setPos(x - 1, z); window.__zm.step(0, 1); }, [bat.x, bat.z]);
  const batAt = await page.evaluate(([x, z]) => window.__zm.screenOf(x, z, 0.2), [bat.x, bat.z]);
  await page.mouse.move(batAt.x, batAt.y);
  await page.waitForFunction(() => !document.querySelector('#item-tooltip')?.hidden);
  const batTip = await page.locator('#item-tooltip').innerText();
  assert(batTip.includes('Wooden bat') && batTip.includes('Damage') && batTip.includes('Range'),
    'weapon tooltip shows name, damage and range');
  await page.mouse.move(5, 5);

  // Each weapon type picks the matching attack clip.
  for (const [id, clip] of [
    ['knife', 'AttackStab'], ['wooden_bat', 'Attack'], ['melee_axe', 'Attack'],
    ['pistol', 'PistolShoot'], ['shotgun', 'AttackShotgun'], ['rifle', 'AttackShoot'],
  ]) {
    await page.evaluate(weapon => {
      window.__zm.setAmmo(30);
      window.__zm.equip(weapon);
      window.__zm.aim.x = Math.SQRT1_2;
      window.__zm.aim.z = Math.SQRT1_2;
      window.__zm.step(0, 1);
    }, id);
    await step(page, 1);
    if (id === 'pistol') {
      const armed = await page.evaluate(() => window.__zm.motion());
      assert(armed.anim === 'PistolIdle', 'pistol: idle uses PistolIdle');
    }
    await page.evaluate(() => window.__zm.attack());
    await step(page, 1);
    const state = await page.evaluate(() => window.__zm.motion());
    assert(state.anim === clip, `${id}: attack uses ${clip}`);
    await step(page, 70);
  }

  assert(errors.length === 0, `no console errors during interaction (${errors.join('; ')})`);
  await page.close();
}

async function cutawayCheck(browser) {
  const { page, errors } = await open(browser);
  await step(page, 1, 0);
  const baseline = await cutaway(page);
  const baselineHouse = byLabel(baseline, 'house_a');
  const originalWalls = JSON.stringify(baselineHouse.walls);

  const move = async (x, z) => {
    await page.evaluate(([px, pz]) => { window.__zm.setPos(px, pz); window.__zm.step(0, 1); }, [x, z]);
  };
  const building = async label => byLabel(await cutaway(page), label);

  // House: interior, eaves (outside the interior but under the roof) and exterior.
  await move(-12, -11);
  let house = await building('house_a');
  const mainHouseRoof = group => !group.label.startsWith('roof_house_a_porch');
  assert(house.inside && house.roofs.filter(mainHouseRoof).every(group => group.hidden),
    'house: interior hides the main roof');
  assert(house.roofs.filter(group => !mainHouseRoof(group)).every(group => !group.hidden),
    'house: independent porch stays visible when it is not overhead');
  assert(house.walls.every(wall => wall.opacity <= 0.2 && wall.transparent && !wall.depthWrite), 'house: translucent walls in the interior');
  assert(house.furniture.every(Boolean), 'house: furniture visible in the real interior');
  await move(-12, -7.1);
  house = await building('house_a');
  assert(!house.inside && house.furniture.every(visible => !visible), 'house: furniture hides outside the interior');
  assert(house.roofs.every(group => group.hidden), 'house: eaves keep hiding the roof above the player');
  assert(JSON.stringify(house.walls) === originalWalls, 'house: walls restored outside the interior');
  await move(-12, -6.8);
  house = await building('house_a');
  assert(roof(house, 'roof_house_a_porch')?.hidden && !roof(house, 'roof_house_a_elbow')?.hidden,
    'house: porch hides by itself without hiding the main roof');
  await move(-13.8, -6.8);
  house = await building('house_a');
  assert(house.roofs.every(group => !group.hidden), 'house: uncovered path beside the porch does not hide the roof');
  await move(-12, -6);
  house = await building('house_a');
  assert(house.roofs.every(group => !group.hidden), 'house: roof restored when leaving the footprint');

  // House B: the portico is its own cover outside the building box.
  const porticoB = group => group.label.startsWith('roof_house_b_portico');
  await move(14, -8.4);
  let houseB = await building('house_b');
  assert(!houseB.inside && houseB.roofs.filter(porticoB).every(group => group.hidden) &&
    houseB.roofs.filter(group => !porticoB(group)).every(group => !group.hidden),
  'house B: portico hides by itself without hiding the main roof');
  assert(JSON.stringify(houseB.walls) === JSON.stringify(byLabel(baseline, 'house_b').walls),
    'house B: walls stay opaque under the portico');
  await move(14, -8);
  houseB = await building('house_b');
  assert(houseB.roofs.every(group => !group.hidden), 'house B: roof restored outside the portico');

  // Occlusion: behind a house or station the line of sight to the camera crosses
  // the building, so roofs hide and walls become translucent.
  await move(-16, -13);
  house = await building('house_a');
  assert(house.occluding && !house.inside, 'house: behind the building marks occlusion without being inside');
  assert(house.walls.every(wall => wall.opacity <= 0.2 && wall.transparent && !wall.depthWrite),
    'house: translucent walls when it blocks the player');
  assert(house.roofs.filter(mainHouseRoof).every(group => group.hidden) && house.furniture.every(visible => !visible),
    'house: main roof hidden and furniture closed during occlusion');
  await move(-17.5, 12.5);
  let gas = await building('gas_station');
  assert(gas.occluding && !gas.inside && gas.walls.every(wall => wall.opacity <= 0.2 && wall.transparent),
    'gas station: kiosk becomes translucent when it blocks the player');

  // Barn: the passage to the silo is its own cover; here the main building
  // is also between the player and the camera.
  await move(-28.15, -25.6);
  let barn = await building('farm_barn');
  assert(!barn.inside && barn.occluding && roof(barn, 'roof_silo_connector_roof')?.hidden,
    'barn: silo passage hides and occlusion opens the main building');

  // Gas station: exterior canopy and kiosk interior are independent.
  await move(-15, 7.85);
  gas = await building('gas_station');
  assert(!gas.inside && roof(gas, 'roof_gas_canopy')?.hidden && !roof(gas, 'roof_gas_kiosk')?.hidden,
    'gas station: canopy hides under it without hiding the kiosk roof');
  assert(JSON.stringify(gas.walls) === JSON.stringify(byLabel(baseline, 'gas_station').walls),
    'gas station: kiosk walls stay opaque under the canopy');
  assert(gas.furniture.every(visible => !visible), 'gas station: furniture does not appear under the canopy');
  await move(-24, -2);
  gas = await building('gas_station');
  assert(!gas.occluding && !roof(gas, 'roof_gas_canopy')?.hidden, 'gas station: canopy restored outside the footprint and occlusion');
  await move(-15, 15.35);
  gas = await building('gas_station');
  assert(gas.inside && roof(gas, 'roof_gas_kiosk')?.hidden && !roof(gas, 'roof_gas_canopy')?.hidden,
    'gas station: interior hides the kiosk and keeps the independent canopy visible');
  assert(gas.walls.every(wall => wall.opacity <= 0.2 && wall.transparent), 'gas station: translucent walls in the interior');
  assert(gas.furniture.every(Boolean), 'gas station: furniture visible in the real interior');
  await move(-15, 19.5);
  gas = await building('gas_station');
  assert(gas.roofs.every(group => !group.hidden) && JSON.stringify(gas.walls) === JSON.stringify(byLabel(baseline, 'gas_station').walls),
    'gas station: original state restored on exit');

  // Station: under the platform canopy, the main building also opens so it does
  // not block the player, but furniture only appears in the real interior.
  await move(13, 12.45);
  let train = await building('train_station');
  assert(!train.inside && roof(train, 'roof_station_canopy')?.hidden,
    'train station: platform canopy hides under it');
  assert(roof(train, 'roof_station')?.hidden,
    'train station: main roof opens because it is between the player and the camera');
  assert(train.walls.every(wall => wall.opacity <= 0.2 && wall.transparent && !wall.depthWrite),
    'train station: main building walls open under the canopy');
  assert(train.furniture.every(visible => !visible), 'train station: furniture does not appear outside the interior');
  await move(20, 9);
  train = await building('train_station');
  assert(!train.occluding && !roof(train, 'roof_station_canopy')?.hidden && !roof(train, 'roof_station')?.hidden,
    'train station: canopy and main building restored outside the canopy and occlusion');
  assert(JSON.stringify(train.walls) === JSON.stringify(byLabel(baseline, 'train_station').walls),
    'train station: walls restored outside the canopy');
  await move(13, 17.2);
  train = await building('train_station');
  assert(train.inside && roof(train, 'roof_station')?.hidden && !roof(train, 'roof_station_canopy')?.hidden,
    'train station: interior hides the building and keeps the independent canopy visible');
  assert(train.walls.every(wall => wall.opacity <= 0.2 && wall.transparent), 'train station: translucent walls in the interior');
  assert(train.furniture.every(Boolean), 'train station: furniture visible in the real interior');
  await move(13, 21);
  assert(JSON.stringify(await cutaway(page)) === JSON.stringify(baseline), 'all buildings restore the original state');
  assert(errors.length === 0, `no console errors in cutaway (${errors.join('; ')})`);
  await page.close();
}

async function controlsCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  // Space on an inventory tile opens the options menu without jumping.
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isVisible(), 'Tab opens the inventory for the controls');
  await page.locator('#safe-section .tile[role="button"]').first().focus();
  await step(page, 1);
  await page.keyboard.press('Space');
  await step(page, 1);
  const tile = await page.evaluate(() => ({
    motion: window.__zm.motion(),
    menu: document.querySelector('#context-menu')?.innerText ?? '',
    hidden: document.querySelector('#context-menu')?.hidden,
  }));
  assert(!tile.hidden && tile.menu.includes('Use'), 'Space on a tile opens the options menu');
  assert(tile.motion.grounded && tile.motion.anim !== 'Jump', 'Space on a tile does not jump');
  await page.locator('#inventory-title').click();
  await step(page, 1);

  // Shift+W still runs with a panel button focused.
  await page.locator('#sort-pockets').click();
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  await page.keyboard.down('Shift');
  await page.keyboard.down('w');
  await step(page, 90);
  const run = await page.evaluate(() => window.__zm.motion());
  await page.keyboard.up('w');
  await page.keyboard.up('Shift');
  await step(page, 5);
  assert(run.anim === 'Run' && run.speed > 4.1 && run.speed < 4.6, 'Shift+W runs with a panel button focused');

  // Dragging a shortcut to the ground does not remove the shortcut or create an item.
  const before = await page.evaluate(() => ({ hotbar: window.__zm.inventory().hotbar, pickups: window.__zm.pickups().length }));
  await page.evaluate(() => {
    const src = document.querySelector('#equipment-panel [data-action="shortcut-0"]');
    const zone = document.querySelector('#ground-zone');
    const dt = new DataTransfer();
    for (const [type, target] of [['dragstart', src], ['dragover', zone], ['drop', zone], ['dragend', src]]) {
      target?.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt }));
    }
  });
  await step(page, 1);
  const after = await page.evaluate(() => ({ hotbar: window.__zm.inventory().hotbar, pickups: window.__zm.pickups().length }));
  assert(JSON.stringify(before.hotbar) === JSON.stringify(after.hotbar) && before.pickups === after.pickups,
    'Dragging a shortcut to the ground does not remove the shortcut');
  await page.keyboard.press('Tab');
  await step(page, 1);

  // Ctrl held, focus on an editable field and release does not crouch.
  await page.evaluate(() => { const input = document.createElement('input'); input.id = 'verify-ctrl-input'; document.body.append(input); });
  await page.keyboard.down('Control');
  await page.evaluate(() => document.querySelector('#verify-ctrl-input')?.focus());
  await page.keyboard.up('Control');
  await step(page, 1);
  assert(!(await page.evaluate(() => window.__zm.motion().crouched)), 'Releasing Ctrl with an editable field focused does not crouch');
  await page.evaluate(() => document.querySelector('#verify-ctrl-input')?.remove());

  assert(errors.length === 0, `no console errors in controls (${errors.join('; ')})`);
  await page.close();
}

async function inventoryCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  // Clothing first: gives pockets and capacity for the rest.
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `inventory: pick up ${id}`);
  const worn = await inventory(page);
  assert(worn.clothing.torso === 'tshirt' && worn.clothing.legs === 'jeans' && worn.clothing.backpack === 'backpack',
    'inventory: picked up clothing is worn automatically');

  // Equip weapon from the shortcut.
  assert(await pickItem(page, 'wooden_bat'), 'inventory: pick up bat');
  const batSlot = (await inventory(page)).hotbar.indexOf('wooden_bat');
  assert(batSlot >= 0, 'inventory: picked up weapon goes into a shortcut');
  await page.keyboard.press(String(batSlot + 1));
  await step(page, 1);
  assert((await inventory(page)).equipped === 'wooden_bat', 'inventory: shortcut key equips the weapon');
  assert((await page.locator('#equipped').innerText()).includes('Wooden bat'), 'inventory: HUD shows the equipped weapon');

  // Consumable: vitals drop over time and water restores thirst.
  await page.evaluate(() => { window.__zm.setPos(29, 29); window.__zm.step(0, 1); });
  await step(page, 60, 1);
  const thirsty = await vitals(page);
  assert(thirsty.thirst < 100 && thirsty.hunger < 100 && thirsty.energy < 100 && thirsty.hp === 100,
    'inventory: vitals drop over time without death');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  const waterSlot = (await inventory(page)).hotbar.indexOf('water_bottle');
  assert(waterSlot >= 0, 'inventory: water is in a shortcut');
  await page.keyboard.press(String(waterSlot + 1));
  await step(page, 1);
  const hydrated = await vitals(page);
  assert(hydrated.thirst > thirsty.thirst, 'inventory: using a consumable restores thirst');
  assert(!(await inventory(page)).containers.safe.some(cell => cell?.id === 'water_bottle'),
    'inventory: used consumable leaves the safe container');

  // Drop from the context menu starting in the safe container.
  await openPanel(page);
  await contextAction(page, page.locator('#safe-section .tile[aria-label^="Bandage"]').first(), 'Drop');
  assert(!(await inventory(page)).containers.safe.some(cell => cell?.id === 'bandage'), 'inventory: dropping removes the bandage from the safe');
  assert((await page.evaluate(() => window.__zm.pickups())).some(p => p.stacks.some(s => s.id === 'bandage') && Math.hypot(p.x - 2, p.z - 6) < 3),
    'inventory: dropped item appears on the ground');
  await closePanel(page);

  // Split stack in half.
  assert(await pickItem(page, 'cloth_rags'), 'inventory: pick up rags');
  await openPanel(page);
  await contextAction(page, page.locator('#body-sections .tile[aria-label^="Cloth rags"]').first(), 'Split half');
  const split = await inventory(page);
  const rags = Object.values(split.containers).flat().filter(cell => cell?.id === 'cloth_rags');
  assert(rags.length === 2 && rags.every(cell => cell.quantity === 1), 'inventory: split half creates two equal stacks');
  await closePanel(page);

  // Sort pockets: merges identical stacks and sorts by category.
  assert(await pickItem(page, 'food_can'), 'inventory: pick up can');
  await openPanel(page);
  const safeBefore = JSON.stringify((await inventory(page)).containers.safe);
  const totalsBefore = await itemCounts(page);
  await page.locator('#sort-pockets').click();
  await step(page, 1);
  const sorted = await inventory(page);
  const bodyOrder = ['torso', 'legs', 'vest', 'pouch', 'backpack', 'head', 'face', 'waist', 'feet'];
  const pockets = bodyOrder.flatMap(slot => sorted.containers[slot]).filter(Boolean);
  assert(pockets.length === 2 && pockets[0].id === 'food_can' && pockets[1].id === 'cloth_rags' && pockets[1].quantity === 2,
    'inventory: sorting pockets merges rags and puts consumable before material');
  assert(JSON.stringify(sorted.containers.safe) === safeBefore, 'inventory: sorting pockets does not touch the safe container');
  const totalsAfter = await itemCounts(page);
  assert(JSON.stringify(Object.entries(totalsAfter).sort()) === JSON.stringify(Object.entries(totalsBefore).sort()),
    'inventory: sorting pockets keeps the items');

  // Search and category filter.
  await page.locator('#item-search').fill('rags');
  await step(page, 1);
  const search = await page.evaluate(() => [...document.querySelectorAll('#body-sections .cells .tile[role="button"]')].map(tile => ({
    label: tile.getAttribute('aria-label') ?? '', filtered: tile.classList.contains('filtered-out'),
  })));
  assert(search.length >= 2 && search.some(tile => !tile.filtered && tile.label.startsWith('Cloth rags')) &&
    search.every(tile => tile.filtered || tile.label.startsWith('Cloth rags')), 'inventory: search filters items by name');
  await page.locator('#item-search').fill('');
  await page.locator('[data-action="filter-material"]').click();
  await step(page, 1);
  const category = await page.evaluate(() => [...document.querySelectorAll('#body-sections .cells .tile[role="button"]')].map(tile => ({
    material: tile.classList.contains('item-material'),
    consumable: tile.classList.contains('item-consumable'),
    filtered: tile.classList.contains('filtered-out'),
  })));
  assert(category.some(tile => tile.material && !tile.filtered) && category.some(tile => tile.consumable && tile.filtered),
    'inventory: category filter hides other categories');
  await page.locator('[data-action="filter-all"]').click();
  await step(page, 1);

  // Safe container: store and return to pockets.
  await contextAction(page, page.locator('#body-sections .tile[aria-label^="Canned food"]').first(), 'Move to safe');
  assert((await inventory(page)).containers.safe.some(cell => cell?.id === 'food_can'), 'inventory: move to safe stores the can');
  await contextAction(page, page.locator('#safe-section .tile[aria-label^="Canned food"]').first(), 'Move to pockets');
  const returned = await inventory(page);
  assert(!returned.containers.safe.some(cell => cell?.id === 'food_can') &&
    Object.entries(returned.containers).some(([slot, cells]) => !['safe', 'holster', 'primary1', 'primary2'].includes(slot) && cells.some(cell => cell?.id === 'food_can')),
    'inventory: move to pockets returns the can');
  await closePanel(page);

  assert(errors.length === 0, `no console errors in the inventory (${errors.join('; ')})`);
  await page.close();
}

async function containersCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `containers: pick up ${id}`);

  const fridge = await page.evaluate(() => {
    const g = window.__zm;
    const entry = g.containers().find(c => c.id === 'house_a:fridge-0');
    if (!entry) return null;
    g.setPos(entry.front.x, entry.front.z);
    g.step(0, 1);
    return { id: entry.id, searched: entry.searched, items: entry.items.length };
  });
  assert(fridge && !fridge.searched && fridge.items > 0, 'containers: fridge starts unsearched');
  await step(page, 1, 0);
  assert(await page.locator('#interaction').isVisible() && (await page.locator('#interaction').innerText()).includes('Open Fridge'),
    'containers: prompt announces the furniture in reach');
  await page.keyboard.press('e');
  await step(page, 1);
  assert(await page.locator('#inventory').isVisible(), 'containers: E opens the inventory on the furniture');
  assert(await page.locator('#nearby-list [data-action="container-house_a:fridge-0"]').isVisible(),
    'containers: furniture appears in the Around you column');
  const opened = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0'));
  assert(opened.searched && opened.items.length > 0, 'containers: searching marks the furniture as seen');

  const beforeTake = await itemCounts(page);
  await page.locator('#nearby-list [data-action="take-house_a:fridge-0"]').click();
  await step(page, 1);
  const emptied = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0'));
  const afterTake = await itemCounts(page);
  assert(emptied.items.length === 0, 'containers: take all empties the furniture');
  assert((afterTake.water_bottle ?? 0) === (beforeTake.water_bottle ?? 0) + 2 &&
    (afterTake.food_can ?? 0) === (beforeTake.food_can ?? 0) + 1 &&
    (afterTake.cooked_meal ?? 0) === (beforeTake.cooked_meal ?? 0) + 1,
  'containers: take all brings the contents into the inventory');

  await contextAction(page, page.locator('#body-sections .tile[aria-label^="Canned food"]').first(), 'Store in Fridge');
  const deposited = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0').items);
  assert(deposited.length === 1 && deposited[0].id === 'food_can' && deposited[0].quantity === 1,
    'containers: storing an item places it in the open furniture');
  assert(((await itemCounts(page)).food_can ?? 0) === (beforeTake.food_can ?? 0), 'containers: storing transfers without duplicating');

  await page.locator('#nearby-list .ground-bag.container .cells .tile[role="button"]').first().dblclick();
  await step(page, 1);
  const returned = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0').items);
  assert(returned.length === 0 && ((await itemCounts(page)).food_can ?? 0) === (beforeTake.food_can ?? 0) + 1,
    'containers: double-click on the furniture transfers the item to the pockets');
  await closePanel(page);

  assert(errors.length === 0, `no console errors in containers (${errors.join('; ')})`);
  await page.close();
}

async function craftingSkillsCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `crafting: pick up ${id}`);
  assert(await pickItem(page, 'cloth_rags'), 'crafting: pick up rags from the ground');
  const washing = await page.evaluate(() => {
    const g = window.__zm;
    const entry = g.containers().find(c => c.kind === 'washing_machine');
    if (!entry) return null;
    g.setPos(entry.front.x, entry.front.z);
    g.step(0, 1);
    return { id: entry.id };
  });
  assert(!!washing, 'crafting: washing machine present');
  await takeContainer(page, washing.id);
  assert(await pickItem(page, 'laptop'), 'crafting: pick up laptop');
  assert(await pickItem(page, 'wire_spool'), 'crafting: pick up wire spool');

  const before = await itemCounts(page);
  assert((before.cloth_rags ?? 0) >= 3 && before.laptop === 1 && (before.wire_spool ?? 0) >= 1, 'crafting: ingredients ready');
  const gated = await page.evaluate(() => window.__zm.craft('circuit_board'));
  assert(gated.ok === false && gated.message === 'Move closer to the station: Workbench.', 'crafting: workbench recipe refused away from the station');
  const unchanged = await itemCounts(page);
  assert(unchanged.laptop === before.laptop && unchanged.wire_spool === before.wire_spool, 'crafting: refusal does not consume ingredients');

  const skillsBefore = await skills(page);
  const rope = await page.evaluate(() => window.__zm.craft('rope'));
  assert(rope.ok === true && rope.message === 'Crafted · Makeshift rope', 'crafting: hand recipe makes rope');
  const afterRope = await itemCounts(page);
  assert((afterRope.cloth_rags ?? 0) === (before.cloth_rags ?? 0) - 3 && (afterRope.rope ?? 0) === (before.rope ?? 0) + 1,
    'crafting: hand recipe consumes 3 rags and gives 1 rope');
  const skillsAfterRope = await skills(page);
  assert(skillsBefore['Woodcutting'].level === 1 && skillsBefore['Woodcutting'].xp.startsWith('0 / 50') &&
    skillsAfterRope['Woodcutting'].level === 1 && skillsAfterRope['Woodcutting'].xp.startsWith('10 / 50'),
  'crafting: Woodcutting XP rises with the rope');
  await closePanel(page);

  await page.evaluate(() => { window.__zm.setPos(-23.8, -12.3); window.__zm.step(0, 1); });
  const board = await page.evaluate(() => window.__zm.craft('circuit_board'));
  assert(board.ok === true && board.message === 'Crafted · Circuit board', 'crafting: workbench recipe produces a board');
  const afterBoard = await itemCounts(page);
  assert((afterBoard.laptop ?? 0) === 0 && (afterBoard.wire_spool ?? 0) === (before.wire_spool ?? 0) - 1 && (afterBoard.circuit_board ?? 0) === 1,
    'crafting: workbench consumes laptop and spool and gives a board');
  const skillsAfterBoard = await skills(page);
  assert(skillsAfterBoard['Electronics'].level === 2 && skillsAfterBoard['Electronics'].xp.startsWith('23 / 62'),
    'crafting: Electronics XP includes the student bonus');
  await closePanel(page);

  assert(errors.length === 0, `no console errors in crafting (${errors.join('; ')})`);
  await page.close();
}

async function combatCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `combat: pick up ${id}`);
  assert(await pickItem(page, 'pistol'), 'combat: pick up pistol');
  assert(await pickItem(page, 'ammo_box'), 'combat: pick up ammo box');
  const skillsBefore = await skills(page);
  await closePanel(page);

  // Reload with R: opens the box and loads 12 rounds.
  await page.evaluate(() => { const g = window.__zm; g.equip('pistol'); g.setAmmo(0); g.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#ammo').innerText()) === '0 rounds', 'combat: HUD shows pistol ammo');
  await page.keyboard.press('r');
  await step(page, 1);
  assert((await inventory(page)).ammo === 12 && ((await itemCounts(page)).ammo_box ?? 0) === 0, 'combat: R opens the box and loads 12 rounds');
  assert((await page.locator('#ammo').innerText()) === '12 rounds', 'combat: HUD updates after reload');

  // Firearm: two shots kill zombie_a at (17, 6) and drop loot.
  const ranged = await page.evaluate(() => {
    const g = window.__zm;
    const target = () => g.entities().find(e => e.kind === 'zombie_a' && Math.abs(e.x - 17) < 5 && Math.abs(e.z - 6) < 5 && e.mode !== 'dead');
    const shots = [];
    for (let n = 0; n < 3; n++) {
      const mob = target();
      if (!mob) break;
      g.setPos(mob.x, mob.z + 1.1); g.aim.x = 0; g.aim.z = -1; g.step(0, 1);
      const ammoBefore = g.inventory().ammo;
      g.attack();
      g.step(1 / 60, 1);
      const anim = g.motion().anim;
      g.step(1 / 60, 13);
      shots.push({ anim, ammoBefore, ammoAfter: g.inventory().ammo, dead: !target() });
      g.setPos(2, 6); g.step(1 / 60, 25);
    }
    return {
      shots, dead: !target(), ammo: g.inventory().ammo,
      loot: g.pickups().filter(p => p.stacks.some(s => s.id === 'cloth_rags') && Math.hypot(p.x - 17, p.z - 6) < 4).length,
    };
  });
  assert(ranged.shots.length === 2 && ranged.shots[0].anim === 'PistolShoot', 'combat: pistol fires with PistolShoot animation');
  assert(ranged.shots[0].ammoBefore === 12 && ranged.shots[0].ammoAfter === 11 && !ranged.shots[0].dead,
    'combat: shot spends a round and hurts without killing');
  assert(ranged.dead && ranged.shots[1].dead && ranged.ammo === 10, 'combat: second shot kills the zombie');
  assert(ranged.loot > 0, 'combat: killed zombie drops loot');

  // With no ammo it does not fire and warns.
  const dry = await page.evaluate(() => {
    const g = window.__zm;
    g.setAmmo(0); g.equip('pistol'); g.step(0, 1);
    g.attack(); g.step(1 / 60, 15);
    return { ammo: g.inventory().ammo, toast: document.querySelector('#toasts')?.innerText ?? '' };
  });
  assert(dry.ammo === 0 && dry.toast.includes('No ammo'), 'combat: without ammo it does not fire and warns');

  // Melee: knife kills three zombies and raises the skill.
  const melee = await page.evaluate(() => {
    const g = window.__zm;
    g.equip('knife'); g.setAmmo(0); g.step(0, 1);
    const targets = [
      { kind: 'zombie_a', hx: -7, hz: -6 },
      { kind: 'zombie_c', hx: -18, hz: -13 },
      { kind: 'zombie_b', hx: 7.5, hz: -7 },
    ];
    const results = [];
    for (const { kind, hx, hz } of targets) {
      const find = () => g.entities().find(e => e.kind === kind && e.mode !== 'dead' && Math.hypot(e.x - hx, e.z - hz) < 14);
      if (!find()) { results.push({ kind, missing: true }); continue; }
      let hits = 0;
      let aliveAfterFirst = null;
      const anims = new Set();
      for (let n = 0; n < 8; n++) {
        const current = find();
        if (!current) break;
        g.setPos(current.x, current.z + 1.0); g.aim.x = 0; g.aim.z = -1; g.step(0, 1);
        g.attack();
        g.step(1 / 60, 1);
        anims.add(g.motion().anim);
        g.step(1 / 60, 12);
        hits++;
        if (hits === 1) aliveAfterFirst = !!find();
        g.setPos(2, 6); g.step(1 / 60, 20);
      }
      results.push({ kind, hits, dead: !find(), aliveAfterFirst, anims: [...anims] });
    }
    return results;
  });
  assert(melee.every(entry => !entry.missing && entry.dead), 'combat: melee kills the zombies');
  assert(melee[0].kind === 'zombie_a' && melee[0].hits === 2 && melee[0].aliveAfterFirst && melee[0].anims.includes('AttackStab'),
    'combat: knife hurts on the first hit and kills on the second with AttackStab');
  const skillsAfter = await skills(page);
  assert(skillsBefore['Melee'].level === 1 && skillsAfter['Melee'].level >= 2,
    'combat: Melee XP levels up');
  await closePanel(page);

  assert(errors.length === 0, `no console errors in combat (${errors.join('; ')})`);
  await page.close();
}

async function vitalsDeathCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `vitals: pick up ${id}`);

  // Hunger, thirst and energy drop over time.
  await page.evaluate(() => { window.__zm.setPos(29, 29); window.__zm.step(0, 1); });
  const full = await vitals(page);
  await step(page, 60, 1);
  const aged = await vitals(page);
  assert(aged.hunger < full.hunger && aged.thirst < full.thirst && aged.energy < full.energy && aged.hp === full.hp,
    'vitals: hunger, thirst and energy drop over time');

  // Sprint spends stamina and thirst; stopping restores stamina.
  await page.evaluate(() => { window.__zm.setPos(25, 28); window.__zm.step(0, 1); });
  const beforeSprint = await vitals(page);
  await page.evaluate(() => window.__zm.setInput(['shift', 'w']));
  await step(page, 120);
  const sprinted = await vitals(page);
  await page.evaluate(() => window.__zm.setInput([]));
  assert(sprinted.stamina < beforeSprint.stamina - 15 && sprinted.thirst < beforeSprint.thirst,
    'vitals: sprinting spends stamina and more thirst');
  await step(page, 120);
  const rested = await vitals(page);
  assert(rested.stamina > sprinted.stamina, 'vitals: stamina recovers at rest');

  // A zombie hit lowers health; the bandage restores it.
  await page.evaluate(() => { window.__zm.setPos(-7, -5); window.__zm.step(0, 1); });
  const hurt = await page.evaluate(() => {
    const g = window.__zm;
    for (let frames = 0; frames < 180 && g.vitals().hp === 100; frames += 5) g.step(1 / 60, 5);
    return { hp: g.vitals().hp };
  });
  assert(hurt.hp < 100, 'vitals: zombie hurts the player in reach');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  const beforeHeal = await vitals(page);
  const bandageSlot = (await inventory(page)).hotbar.indexOf('bandage');
  assert(bandageSlot >= 0, 'vitals: bandage is in a shortcut');
  await page.keyboard.press(String(bandageSlot + 1));
  await step(page, 1);
  assert((await vitals(page)).hp > beforeHeal.hp && !(await inventory(page)).containers.safe.some(cell => cell?.id === 'bandage'),
    'vitals: bandage restores health and is consumed');

  // Death near zombie_b: loot bag, respawn at the hideout and safe container intact.
  assert(await pickItem(page, 'food_can'), 'vitals: pick up can for the bag');
  const death = await page.evaluate(() => {
    const g = window.__zm;
    const mob = g.entities().find(e => e.kind === 'zombie_b' && e.mode !== 'dead');
    g.setPos(mob.x, mob.z + 1.25); g.aim.x = 0; g.aim.z = -1; g.step(0, 1);
    const before = { safe: g.inventory().containers.safe };
    let frames = 0;
    while (frames < 900) {
      const chunk = Math.min(10, 900 - frames);
      g.step(1 / 60, chunk);
      frames += chunk;
      if (Math.hypot(g.pos.x + 26, g.pos.z + 4.65) < 0.05) break;
    }
    const state = g.inventory();
    return {
      frames, before, pos: { ...g.pos }, vitals: g.vitals(), clothing: state.clothing,
      containers: state.containers, equipped: state.equipped, ammo: state.ammo, pickups: g.pickups(),
    };
  });
  assert(death.frames < 900 && Math.hypot(death.pos.x + 26, death.pos.z + 4.65) < 0.05, 'vitals: death returns the player to the hideout');
  assert(death.vitals.hp === 100 && death.vitals.hunger > 99.9 && death.vitals.thirst > 99.9 && death.vitals.energy > 99.9,
    'vitals: respawn restores vitals');
  assert(!death.clothing.torso && !death.clothing.legs && !death.clothing.backpack && death.equipped === null && death.ammo === 0,
    'vitals: respawn clears clothing, weapons and ammo');
  assert(JSON.stringify(death.containers.safe) === JSON.stringify(death.before.safe), 'vitals: safe container survives death');
  const bag = death.pickups.find(p => p.bag);
  assert(!!bag && ['tshirt', 'jeans', 'backpack', 'knife', 'food_can'].every(id => bag.stacks.some(s => s.id === id)),
    'vitals: loot bag holds clothing, weapon and items');
  const bagPick = await page.evaluate(() => {
    const g = window.__zm;
    const entry = g.pickups().find(p => p.bag);
    if (!entry) return null;
    g.setPos(entry.x, entry.z); g.step(0, 1);
    const ok = g.pickupNearest();
    const state = g.inventory();
    return { ok, clothing: state.clothing, holster: state.containers.holster, stacks: state.stacks, safe: state.containers.safe };
  });
  assert(bagPick?.ok && bagPick.clothing.torso === 'tshirt' && bagPick.clothing.legs === 'jeans' && bagPick.clothing.backpack === 'backpack',
    'vitals: picking up the bag recovers clothing');
  assert(bagPick.holster.some(cell => cell?.id === 'knife') && bagPick.stacks.some(stack => stack.id === 'food_can') &&
    bagPick.safe.some(cell => cell?.id === 'water_bottle'), 'vitals: picking up the bag recovers weapon and items and keeps the safe container');

  assert(errors.length === 0, `no console errors in vitals (${errors.join('; ')})`);
  await page.close();
}

async function saveLoadCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  await page.evaluate(() => history.replaceState(null, '', location.pathname));

  const setup = await page.evaluate(() => {
    const g = window.__zm;
    const pick = id => {
      const entry = g.pickups().find(p => p.stacks[0]?.id === id && !p.bag);
      if (!entry) return false;
      g.setPos(entry.x, entry.z); g.step(0, 1);
      return g.pickupNearest();
    };
    const picked = {};
    for (const id of ['tshirt', 'jeans', 'backpack', 'pistol', 'ammo_box', 'wood_planks', 'cloth_rags']) picked[id] = pick(id);
    const take = id => {
      g.openTab('inventory'); g.step(0, 1);
      document.querySelector(`#nearby-list [data-action="container-${id}"]`)?.click();
      g.step(0, 1);
      document.querySelector(`#nearby-list [data-action="take-${id}"]`)?.click();
      g.step(0, 1);
      g.toggleInventory(); g.step(0, 1);
    };
    const washing = g.containers().find(c => c.kind === 'washing_machine');
    g.setPos(washing.front.x, washing.front.z); g.step(0, 1);
    take(washing.id);
    const rope = g.craft('rope');
    g.setPos(-20.5, -12.3); g.step(0, 1);
    const upgrade = g.craft('garden_supports');
    const fridge = g.containers().find(c => c.id === 'house_a:fridge-0');
    g.setPos(fridge.front.x, fridge.front.z); g.step(0, 1);
    take(fridge.id);
    g.equip('pistol'); g.setAmmo(7); g.step(0, 1);
    return { picked, rope, upgrade, stacks: g.inventory().stacks.map(s => s.id + 'x' + s.quantity), ammo: g.inventory().ammo };
  });
  assert(setup.picked.tshirt && setup.picked.jeans && setup.picked.backpack && setup.picked.pistol, 'save/load: state ready with clothing and pistol');
  assert(setup.rope.ok && setup.upgrade.ok, 'save/load: rope and garden upgrade crafted');

  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('fallow_save_v1') ?? 'null'));
  assert(saved !== null, 'save/load: save exists in localStorage outside #debug');
  assert(saved.inventory.equipped === 'pistol' && saved.inventory.ammo === 7 &&
    saved.inventory.clothing.torso === 'tshirt' && saved.inventory.clothing.legs === 'jeans' && saved.inventory.clothing.backpack === 'backpack',
  'save/load: inventory, clothing and weapon saved');
  const savedSkills = JSON.parse(saved.skills);
  assert(savedSkills.skills.woodcutting.xp > 0 && savedSkills.skills.farming.xp > 0, 'save/load: skill XP saved');
  assert(saved.stations.levels.garden_plot === 2, 'save/load: station upgrade saved');
  const savedFridge = saved.containers.find(entry => entry.id === 'house_a:fridge-0');
  assert(savedFridge?.searched === true && savedFridge.items.length === 0, 'save/load: furniture state saved');

  await page.goto(appUrl);
  await page.waitForFunction(() => document.querySelector('#equipped')?.textContent === '9 mm pistol', null, { timeout: 20000 });
  assert((await page.locator('#ammo').innerText()) === '7 rounds', 'save/load: HUD reloads saved weapon and ammo');
  await page.keyboard.press('Tab');
  await page.waitForSelector('#inventory:not([hidden])');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const gear = await page.locator('#body-sections .gear-card strong').allInnerTexts();
  assert(gear.includes('T-shirt') && gear.includes('Jeans') && gear.includes('Backpack'),
    'save/load: worn clothing reloaded in the panel');
  await page.locator('#show-skills').click();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const skillRows = await page.locator('#skill-panel .skill').evaluateAll(rows => Object.fromEntries(rows.map(row => [
    row.querySelector('strong')?.textContent ?? '', row.querySelector('small')?.textContent ?? '',
  ])));
  assert(skillRows['Woodcutting']?.includes('10 / 50 XP') && skillRows['Farming']?.includes('20 / 50 XP'),
    'save/load: skill XP reloaded in the panel');

  // Old saves under the previous key still load and move to the new key.
  await page.evaluate(data => {
    localStorage.removeItem('fallow_save_v1');
    localStorage.setItem('zona_morta_save_v1', JSON.stringify(data));
  }, saved);
  await page.goto(appUrl);
  await page.waitForFunction(() => document.querySelector('#equipped')?.textContent === '9 mm pistol', null, { timeout: 20000 });
  assert((await page.locator('#ammo').innerText()) === '7 rounds', 'save/load: legacy save key still loads');
  assert(await page.evaluate(() => localStorage.getItem('fallow_save_v1') !== null), 'save/load: legacy save migrates to the new key');

  assert(errors.length === 0, `no console errors in save/load (${errors.join('; ')})`);
  await page.close();
}

async function uiCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6', { width: 1280, height: 900 });
  await step(page, 1, 0);
  assert(await page.locator('#hud').isVisible(), 'UI: HUD visible on start');
  assert(await page.locator('#inventory').isHidden() && await page.locator('#help').isHidden(), 'UI: panels closed on start');

  const map = await page.evaluate(() => {
    const canvas = document.querySelector('#minimap-canvas');
    const data = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
    const colors = new Set();
    let lit = 0;
    for (let i = 0; i < data.length; i += 4) {
      colors.add(`${data[i]},${data[i + 1]},${data[i + 2]}`);
      if (data[i] > 40 || data[i + 1] > 40 || data[i + 2] > 40) lit++;
    }
    return { width: canvas.width, height: canvas.height, colors: colors.size, lit };
  });
  assert(map.width === 132 && map.height === 132 && map.colors > 3 && map.lit > 20, 'UI: minimap draws the map and the player');

  await page.keyboard.press('Tab');
  await step(page, 1);
  assert(await page.locator('#inventory').isVisible() && await page.locator('#equipment-panel').isVisible(),
    'UI: Tab opens the equipment panel');
  assert(await page.locator('#recipe-panel').isHidden() && await page.locator('#skill-panel').isHidden(),
    'UI: tabs start on the inventory');
  await page.locator('#show-crafting').click();
  await step(page, 1);
  assert(await page.locator('#recipe-panel').isVisible() && await page.locator('#equipment-panel').isHidden(),
    'UI: Crafting tab switches the panel');
  assert((await page.locator('#recipe-list .recipe').count()) > 0 && (await page.locator('#station-filters button').count()) === 5,
    'UI: crafting lists recipes and stations');
  await page.locator('[data-action="filter-workbench"]').click();
  await step(page, 1);
  assert((await page.locator('#recipe-list .recipe').count()) > 0 &&
    await page.locator('[data-action="filter-workbench"]').getAttribute('aria-pressed') === 'true',
  'UI: workbench filter shows station recipes');
  await page.locator('#show-skills').click();
  await step(page, 1);
  assert(await page.locator('#skill-panel').isVisible() && (await page.locator('#skill-panel .skill').count()) === 13 &&
    (await page.locator('#skill-panel .attributes > div').count()) === 4, 'UI: Skills tab lists attributes and skills');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#inventory').isHidden(), 'UI: Esc closes the inventory');
  await page.keyboard.press('c');
  await step(page, 1);
  assert(await page.locator('#inventory').isVisible() && await page.locator('#recipe-panel').isVisible(),
    'UI: C opens crafting directly');
  await page.keyboard.press('i');
  await step(page, 1);
  assert(await page.locator('#inventory').isHidden(), 'UI: I closes the panel');

  await page.keyboard.press('h');
  await step(page, 1);
  assert(await page.locator('#help').isVisible() && await page.locator('#help-toggle').getAttribute('aria-expanded') === 'true',
    'UI: H opens help and settings');
  const helpText = await page.locator('#help').innerText();
  assert(helpText.includes('Keys') && helpText.includes('Settings'), 'UI: help shows keys and settings');
  await page.locator('#setting-minimap').click();
  await step(page, 1);
  assert(await page.locator('#setting-minimap').getAttribute('aria-pressed') === 'false' &&
    await page.evaluate(() => document.documentElement.classList.contains('ui-no-minimap')),
  'UI: minimap setting turns off the minimap');
  await page.locator('#setting-sound').click();
  await step(page, 1);
  assert(await page.locator('#sound-toggle').getAttribute('aria-pressed') === 'false' &&
    (await page.locator('#setting-sound strong').innerText()) === 'Off', 'UI: sound setting silences the game');
  await page.locator('#settings-reset').click();
  await step(page, 1);
  assert(await page.locator('#setting-minimap').getAttribute('aria-pressed') === 'true' &&
    await page.locator('#sound-toggle').getAttribute('aria-pressed') === 'true' &&
    await page.evaluate(() => !document.documentElement.classList.contains('ui-no-minimap')),
  'UI: reset settings restores the values');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#help').isHidden(), 'UI: Esc closes help');
  await page.keyboard.press('h');
  await step(page, 1);
  await page.keyboard.press('h');
  await step(page, 1);
  assert(await page.locator('#help').isHidden(), 'UI: H closes help again');

  await page.evaluate(() => { window.__zm.setTime(22); window.__zm.setWeather('chuva'); window.__zm.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#clock').innerText()) === '22:00', 'UI: clock shows the set time');
  assert((await page.locator('#conditions').getAttribute('title')) === 'Night · Rain', 'UI: conditions show night and rain');
  assert(await page.locator('#moodles').isVisible() && (await page.locator('#moodles').innerText()).includes('Wet'),
    'UI: moodles warn about the wet state');
  await page.evaluate(() => { window.__zm.setWeather('limpo'); window.__zm.step(0, 1); });
  await step(page, 1);
  assert(await page.locator('#moodles').isHidden(), 'UI: moodles disappear without warnings');
  await page.keyboard.press('f');
  await step(page, 1);
  assert(await page.locator('#flashlight-toggle').getAttribute('aria-pressed') === 'true', 'UI: F turns the flashlight on');
  await page.keyboard.press('f');
  await step(page, 1);
  assert(await page.locator('#flashlight-toggle').getAttribute('aria-pressed') === 'false', 'UI: F turns the flashlight off');

  assert(errors.length === 0, `no console errors in the UI (${errors.join('; ')})`);
  await page.close();
}

async function marketQuestsCheck(browser) {
  const { page, errors } = await open(browser, '&x=13&z=17.2&zoom=6');
  await step(page, 1, 0);

  const first = await page.evaluate(() => window.__zm.quests());
  assert(first.completed.includes('estacao') && first.active === 'primeiro_saque',
    'quests: station proximity completes the first objective');
  assert(await pickItem(page, 'tshirt'), 'quests: pick up an item for the first loot');
  const second = await page.evaluate(() => window.__zm.quests());
  assert(second.active === 'refeicao_quente', 'quests: first loot advances the chain');
  assert(await pickItem(page, 'food_can'), 'quests: pick up food for the meal');
  await page.evaluate(() => { window.__zm.setPos(-29.8, -9.5); window.__zm.step(0, 1); });
  await step(page, 1);
  const meal = await page.evaluate(() => window.__zm.craft('cooked_meal'));
  assert(meal.ok === true, 'quests: cook a meal at the campfire');
  assert(await pickItem(page, 'cloth_rags'), 'quests: pick up rags for the bandage');
  assert(await pickItem(page, 'alcohol_bottle'), 'quests: pick up alcohol for the bandage');
  const bandage = await page.evaluate(() => window.__zm.craft('bandage'));
  assert(bandage.ok === true, 'quests: craft a bandage by hand');
  const fourth = await page.evaluate(() => window.__zm.quests());
  assert(fourth.active === 'mercado_negro' && fourth.completed.length === 4,
    'quests: meal and bandage complete the middle objectives');
  await page.keyboard.press('j');
  await step(page, 1);
  assert(await page.locator('#quests').isVisible(), 'quests: J opens the journal');
  assert((await page.locator('#quests-list .quest-card').count()) === 5, 'quests: journal lists the five objectives');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#quests').isHidden(), 'quests: Esc closes the journal');

  await page.evaluate(() => { window.__zm.setPos(-18.5, -11.7); window.__zm.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#interaction').innerText()).includes('Open Black Market'),
    'market: radio shows the interaction prompt');
  await page.keyboard.press('e');
  await step(page, 1);
  assert(await page.locator('#market').isVisible(), 'market: E opens the Black Market');
  await page.keyboard.press('h');
  await step(page, 1);
  assert(await page.locator('#help').isVisible() && await page.locator('#market').isHidden(),
    'market: H closes the market and opens help');
  await page.keyboard.press('Escape');
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  assert(await page.locator('#market').isVisible(), 'market: E reopens the market');

  await page.locator('#market-tab-sell').click();
  await step(page, 1);
  assert(await page.locator('[data-action="market-sell-tshirt"]').count() === 0,
    'market: worn clothing does not appear in the sell list');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await pickItem(page, 'water_bottle'), 'market: pick up water to sell');
  await page.evaluate(() => { window.__zm.setPos(-18.5, -11.7); window.__zm.step(0, 1); });
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  await page.locator('#market-tab-sell').click();
  await step(page, 1);
  await page.locator('[data-action="market-sell-water_bottle"]').click();
  await step(page, 1);
  await page.locator('[data-action="market-sell-knife"]').click();
  await step(page, 1);
  let state = await page.evaluate(() => ({ inv: window.__zm.inventory(), market: window.__zm.market(), quests: window.__zm.quests() }));
  const coinsAfterSell = state.inv.stacks.find(stack => stack.id === 'crypto_coin')?.quantity ?? 0;
  assert(coinsAfterSell === 12 && state.market.traded === 12, 'market: selling items credits coins and traded value');
  assert(state.quests.completed.includes('mercado_negro') && state.quests.active === null,
    'quests: first trade on the market completes the chain');

  await page.locator('#market-tab-buy').click();
  await step(page, 1);
  await page.locator('[data-action="market-buy-bandage"]').click();
  await step(page, 1);
  state = await page.evaluate(() => ({ inv: window.__zm.inventory(), market: window.__zm.market() }));
  const coinsAfterBuy = state.inv.stacks.find(stack => stack.id === 'crypto_coin')?.quantity ?? 0;
  assert(coinsAfterBuy === 6 && state.market.stock.bandage === 5,
    'market: buying debits coins and reduces stock');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#market').isHidden(), 'market: Esc closes the market');

  await page.evaluate(() => { window.__zm.setPos(-23.8, -12.3); window.__zm.step(0, 1); });
  await step(page, 1);
  await page.keyboard.press('c');
  await step(page, 1);
  await page.locator('[data-action="filter-workbench"]').click();
  await step(page, 1);
  assert(await page.locator('#recipe-list [data-action="workbench_stage_1"]').count() === 0 &&
    await page.locator('#recipe-list [data-action="gpu_rig"]').count() === 1,
  'stations: workbench without redundant recipe and with rig frame');
  assert(await page.evaluate(() => window.__zm.stations().extras.base === false),
    'stations: GPU rig starts without base frame');
  await closePanel(page);

  await page.evaluate(() => { window.__zm.setPos(-28.8, -12.3); window.__zm.step(0, 1); });
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  await page.locator('[data-action="filter-workbench"]').click();
  await step(page, 1);
  assert(await page.locator('#recipe-list .station-note').count() === 0,
    'stations: upgrades stay reachable next to the target station');

  assert(errors.length === 0, `no console errors in the market and quests (${errors.join('; ')})`);
  await page.close();
}

async function featuresCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  const initial = await page.evaluate(() => window.__zm.production());
  assert(initial.stations.water_collector.intervalMs === 30 * 60_000 && initial.stations.water_collector.cap === 16 &&
    initial.stations.garden_plot.intervalMs === 60 * 60_000 && initial.stations.garden_plot.cap === 8 &&
    initial.stations.gpu_rig.intervalMs === null && initial.stations.gpu_rig.cap === 0,
  'production: station rates and 8h caps match levels');
  await page.evaluate(() => window.__zm.productionAdvance(60 * 60 * 1000));
  const oneHour = await page.evaluate(() => window.__zm.production());
  assert(oneHour.stations.water_collector.pending === 2 && oneHour.stations.garden_plot.pending === 1 &&
    oneHour.stations.gpu_rig.pending === 0,
  'production: one hour gives 2 water, 1 herb and no crypto without GPUs');
  await page.evaluate(() => window.__zm.productionAdvance(7 * 60 * 60 * 1000));
  const capped = await page.evaluate(() => window.__zm.production());
  assert(capped.stations.water_collector.pending === 16 && capped.stations.garden_plot.pending === 8,
    'production: pending output stops at the 8h cap');

  await page.evaluate(() => { window.__zm.setPos(-28.8, -12.3); window.__zm.step(0, 1); });
  await step(page, 1);
  const beforeWater = (await itemCounts(page)).water_bottle ?? 0;
  await page.keyboard.press('e');
  await step(page, 1);
  const claimed = await page.evaluate(() => window.__zm.production());
  const afterWater = (await itemCounts(page)).water_bottle ?? 0;
  assert(claimed.stations.water_collector.pending < capped.stations.water_collector.pending && afterWater > beforeWater,
    'production: interacting with the water collector claims pending bottles');
  assert(await page.locator('#inventory').isVisible(), 'production: station still opens crafting after claiming');
  await closePanel(page);

  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `mods: pick up ${id}`);
  const gave = await page.evaluate(() => {
    const g = window.__zm;
    return [g.give('pistol'), g.give('weapon_scope'), g.give('weapon_silencer')];
  });
  assert(gave.every(Boolean), 'mods: test setup gives pistol, scope and silencer');
  await page.evaluate(() => { window.__zm.equip('pistol'); window.__zm.step(0, 1); });
  await step(page, 1);
  assert((await page.evaluate(() => window.__zm.weapon())).range === 17, 'mods: baseline pistol range is 17');
  await openPanel(page);
  await contextAction(page, page.locator('#inventory .tile[aria-label="Scope"]').first(), 'Install scope');
  let stats = await page.evaluate(() => window.__zm.weapon());
  assert(stats.mods.includes('weapon_scope') && Math.abs(stats.range - 17 * 1.2) < 1e-9 &&
    Math.abs(stats.spread - 0.035 * 0.65) < 1e-9, 'mods: scope installs and boosts range and spread');
  assert((await itemCounts(page)).weapon_scope === undefined, 'mods: installing scope consumes the item');
  await page.locator('#inventory .tile[aria-label="Silencer"]').first().dblclick();
  await step(page, 1);
  stats = await page.evaluate(() => window.__zm.weapon());
  assert(stats.mods.length === 2 && stats.noise === 9, 'mods: silencer installs and halves gunshot noise');
  await closePanel(page);

  assert(errors.length === 0, `no console errors in new features (${errors.join('; ')})`);
  await page.close();
}


async function gameplayFlowCheck(browser) {
  const { page, errors } = await open(browser, '&zone=hub&seed=123');
  await step(page, 1, 0);
  const hub = await page.evaluate(() => ({
    zone: window.__zm.zone(), mobs: window.__zm.entities().length, pickups: window.__zm.pickups().length,
    loot: window.__zm.containers().reduce((total, container) => total + container.items.length, 0),
    layout: window.__zm.layout, clothing: window.__zm.inventory().clothing,
  }));
  assert(hub.zone === 'hub' && hub.mobs === 0 && hub.pickups === 0 && hub.loot === 0 && hub.layout.length === 0,
    'hub: safe zone with no enemies, pickups or raid loot');
  assert(hub.clothing.torso === 'tshirt' && hub.clothing.backpack === 'backpack', 'hub: new game starts with starter clothing');
  await page.evaluate(() => { window.__zm.setPos(10, 14); window.__zm.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#interaction').innerText()).includes('Travel to the raid'),
    'hub: train station offers travel to the raid');

  await Promise.all([page.waitForNavigation({ timeout: 20000 }), page.keyboard.press('e')]);
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  await step(page, 1, 0);
  const raid = await page.evaluate(() => ({
    zone: window.__zm.zone(), info: window.__zm.raid(), pos: { ...window.__zm.pos }, layout: window.__zm.layout,
    doors: window.__zm.doors(), containers: window.__zm.containers(), mobs: window.__zm.entities().length,
    pickups: window.__zm.pickups().length,
  }));
  assert(raid.zone === 'raid' && raid.info?.seed === 123 && raid.info?.raidNumber === 1,
    'raid: train travel enters a seeded raid');
  assert(raid.layout.length === 0 && raid.doors.length === 16 && raid.containers.length === 40 && raid.mobs === 9,
    'raid: town layout has 8 buildings with rooms, containers and enemies');
  assert(Math.abs(raid.pos.x + 24) < 0.01 && Math.abs(raid.pos.z - 34) < 0.01, 'raid: player arrives at the station');
  assert(raid.containers.filter(container => container.locked && container.lock === 'green').length === 8,
    'raid: every building has a locked safe');
  assert(raid.pickups > 0, 'raid: map pickups spawn with the new raid');
  assert(raid.doors.filter(door => door.tier === 'purple').length === 8 &&
    raid.doors.filter(door => door.tier === 'legendary').length === 8,
  'raid: every building has a special room and inner vault door');

  const safe = raid.containers.find(container => container.locked && container.lock === 'green');
  await page.evaluate(entry => { window.__zm.setPos(entry.front.x, entry.front.z); window.__zm.step(0, 1); }, safe);
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  assert((await page.locator('#toasts').innerText()).includes('Needs Green Key'), 'keys: locked safe refuses without a key');
  await page.evaluate(() => { window.__zm.give('green_key'); });
  await page.keyboard.press('e');
  await step(page, 1);
  const opened = await page.evaluate(id => ({
    container: window.__zm.containers().find(container => container.id === id),
    keys: window.__zm.inventory().stacks.filter(stack => stack.id === 'green_key').length,
  }), safe.id);
  assert(opened.container.locked === false && opened.container.searched === true && opened.keys === 0,
    'keys: green key unlocks the safe and is consumed');
  await closePanel(page);

  const purple = raid.doors.find(door => door.tier === 'purple');
  await page.evaluate(door => { window.__zm.give('purple_key'); window.__zm.setPos(door.x, door.z + 0.9); window.__zm.step(0, 1); }, purple);
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  assert((await page.evaluate(id => window.__zm.doors().find(door => door.id === id).locked, purple.id)) === false,
    'keys: purple key opens the special room door');
  const gold = raid.doors.find(door => door.tier === 'legendary');
  await page.evaluate(door => { window.__zm.give('legendary_key'); window.__zm.setPos(door.x, door.z + 0.9); window.__zm.step(0, 1); }, gold);
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  assert((await page.evaluate(id => window.__zm.doors().find(door => door.id === id).locked, gold.id)) === false,
    'keys: legendary key opens the inner vault door');

  await page.evaluate(() => { window.__zm.setPos(34, 4.4); window.__zm.step(0, 1); });
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  assert((await page.locator('#toasts').innerText()).includes('Car needs Battery, Tire, Fuel can'),
    'extraction: car lists the missing parts');

  await page.evaluate(() => { window.__zm.setPos(-24, 34.5); window.__zm.step(0, 1); window.__zm.raidAdvance(630); window.__zm.step(0, 1); });
  await step(page, 1);
  const clock = await page.evaluate(() => window.__zm.raid());
  assert(clock.trainWindow === true && (await page.locator('#raid-status').innerText()).includes('Train here'),
    'extraction: train window opens after 10:30 of raid time');
  await Promise.all([page.waitForNavigation({ timeout: 20000 }), page.keyboard.press('e')]);
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  await step(page, 1, 0);
  assert((await page.evaluate(() => window.__zm.zone())) === 'hub', 'extraction: train returns the player to the hub');

  await page.evaluate(() => { window.__zm.setPos(10, 14); window.__zm.step(0, 1); });
  await step(page, 1);
  await Promise.all([page.waitForNavigation({ timeout: 20000 }), page.keyboard.press('e')]);
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  await step(page, 1, 0);
  await Promise.all([
    page.waitForNavigation({ timeout: 20000 }),
    page.evaluate(() => { window.__zm.kill(); window.__zm.step(1 / 60, 1); }),
  ]);
  await page.waitForFunction(() => window.__zm, null, { timeout: 20000 });
  await step(page, 1, 0);
  assert((await page.evaluate(() => window.__zm.zone())) === 'hub' &&
    (await page.locator('#toasts').innerText()).includes('You died in the raid'),
  'death: dying in a raid returns to the hub with a message');

  assert(errors.length === 0, `no console errors in the gameplay flow (${errors.join('; ')})`);
  await page.close();
}

async function lockedRoomsCheck(browser) {
  const { page, errors } = await open(browser, '&zone=raid&seed=123');
  await step(page, 1, 0);
  const doors = await page.evaluate(() => window.__zm.doors());
  const purple = doors.find(door => door.id === 'door-special-shop_1');
  assert(!!purple, 'locked rooms: seeded raid has the special room door');
  const placement = purple.id.replace(/^door-special-/, '');
  const gold = doors.find(door => door.id === `door-vault-${placement}`);
  assert(!!gold, 'locked rooms: special room has a matching inner vault door');
  const ids = {
    purple: purple.id, gold: gold.id,
    special: `${placement}:special`, vault: `${placement}:vault`, safe: `${placement}:safe`,
  };
  const move = (door, offset) => page.evaluate(([x, z]) => {
    window.__zm.setPos(x, z);
    window.__zm.step(0, 1);
  }, [door.x, door.z + offset]);
  const room = () => page.evaluate(ids => {
    const state = window.__zm.cutaway();
    const building = state.find(entry => entry.furnitureNames.includes(ids.purple));
    const visible = name => {
      if (!building) return null;
      const index = building.furnitureNames.indexOf(name);
      return index >= 0 ? building.furniture[index] : null;
    };
    return {
      inside: building?.inside ?? false,
      purple: visible(ids.purple), gold: visible(ids.gold),
      special: visible(ids.special), vault: visible(ids.vault), safe: visible(ids.safe),
    };
  }, ids);
  const promptText = async () => {
    const prompt = page.locator('#interaction');
    if (await prompt.isHidden()) return '';
    return (await prompt.innerText()).replace(/\s+/g, ' ').trim();
  };
  const promptIcon = () => page.locator('#interaction img').getAttribute('src');

  await move(purple, 1.1);
  await step(page, 1);
  let state = await room();
  assert(state.inside && state.purple && state.safe,
    'locked rooms: cutaway shows the purple door and the green safe inside the building');
  assert(!state.gold && !state.special && !state.vault,
    'locked rooms: legendary door, special container and vault stay hidden behind the locked purple door');
  let text = await promptText();
  assert(text.endsWith('Locked door') && !/purple|special|vault/i.test(text),
    'locked rooms: prompt without the key is generic and hides the room and key');
  assert(!(await promptIcon())?.includes('rarity-'),
    'locked rooms: generic prompt does not show a rarity key icon');
  await page.keyboard.press('e');
  await step(page, 1);
  const refused = await page.locator('#toasts').innerText();
  assert(refused.includes('Locked door') && !refused.includes('Purple Key') &&
    await page.evaluate(id => window.__zm.doors().find(door => door.id === id).locked, purple.id),
  'locked rooms: trying without the key refuses without revealing the key');

  // The legendary door stays hidden and unreachable until the purple door opens.
  await move(gold, 0.9);
  await step(page, 1);
  text = await promptText();
  assert(!/vault|legendary/i.test(text) && !text.includes('Open '),
    'locked rooms: inner vault door is not offered while the purple door is locked');
  assert((await page.evaluate(() => window.__zm.openNearestContainer())) === false,
    'locked rooms: hidden furniture cannot be opened through the locked door');
  await move(purple, 1.1);
  await step(page, 1);

  await page.evaluate(() => { window.__zm.give('purple_key'); window.__zm.step(0, 1); });
  await step(page, 1);
  text = await promptText();
  assert(text.includes('Unlock Special room door · Purple Key'),
    'locked rooms: prompt with the purple key names the door and key');
  assert((await promptIcon())?.includes('rarity-purple'),
    'locked rooms: prompt with the purple key shows the purple key icon');
  await page.keyboard.press('e');
  await step(page, 1);
  const purpleOpened = await page.evaluate(id => ({
    locked: window.__zm.doors().find(door => door.id === id).locked,
    keys: window.__zm.inventory().stacks.filter(stack => stack.id === 'purple_key').length,
  }), purple.id);
  assert(!purpleOpened.locked && purpleOpened.keys === 0,
    'locked rooms: purple key unlocks the special room door and is consumed');
  state = await room();
  assert(state.purple && state.special && state.gold && state.safe && !state.vault,
    'locked rooms: unlocking the purple door reveals its content and the legendary door, not vault loot');

  await move(gold, 0.9);
  await step(page, 1);
  text = await promptText();
  assert(text.endsWith('Locked door') && !/legendary|vault/i.test(text),
    'locked rooms: vault prompt without the key stays generic');
  assert(!(await promptIcon())?.includes('rarity-'),
    'locked rooms: generic vault prompt does not show a rarity key icon');
  await page.evaluate(() => { window.__zm.give('legendary_key'); window.__zm.step(0, 1); });
  await step(page, 1);
  text = await promptText();
  assert(text.includes('Unlock Inner vault door · Legendary Key'),
    'locked rooms: prompt with the legendary key names the vault door and key');
  assert((await promptIcon())?.includes('rarity-gold'),
    'locked rooms: prompt with the legendary key shows the gold key icon');
  await page.keyboard.press('e');
  await step(page, 1);
  const goldOpened = await page.evaluate(id => ({
    locked: window.__zm.doors().find(door => door.id === id).locked,
    keys: window.__zm.inventory().stacks.filter(stack => stack.id === 'legendary_key').length,
  }), gold.id);
  assert(!goldOpened.locked && goldOpened.keys === 0,
    'locked rooms: legendary key unlocks the inner vault door and is consumed');
  state = await room();
  assert(state.vault && state.safe,
    'locked rooms: unlocking the legendary door reveals the vault safe');

  assert(errors.length === 0, `no console errors in locked rooms (${errors.join('; ')})`);
  await page.close();
}

async function layoutSeedsCheck(browser) {
  for (const seed of [1, 2, 3, 7, 13, 42, 99, 123]) {
    const { page, errors } = await open(browser, `&zone=raid&seed=${seed}`);
    await step(page, 1, 0);
    const layout = await page.evaluate(() => window.__zm.layout);
    assert(layout.length === 0, `layout: raid seed ${seed} has no overlaps or out-of-bounds`);
    assert(errors.length === 0, `layout: no console errors for seed ${seed} (${errors.join('; ')})`);
    await page.close();
  }
}

async function menuCheck(browser) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  await page.goto(appUrl);
  assert(await page.locator('#menu').isVisible() && await page.locator('#hud').isHidden(), 'menu: shown before a game starts');
  await page.locator('#menu-new').click();
  await page.locator('#menu-seed').fill('42');
  await Promise.all([page.waitForNavigation({ timeout: 30000 }), page.locator('#menu-start').click()]);
  await page.waitForSelector('#hud:not([hidden])', { timeout: 30000 });
  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('fallow_slot_1') ?? 'null'));
  assert(saved?.seed === 42 && saved?.zone === 'hub' && saved?.inventory, 'menu: New Game creates slot 1 and enters the hub');
  await Promise.all([page.waitForNavigation({ timeout: 30000 }), page.locator('#quit-menu').click()]);
  await page.waitForSelector('#menu:not([hidden])', { timeout: 30000 });
  assert(await page.locator('#menu-continue').isEnabled(), 'menu: Save & quit returns to the menu with Continue enabled');
  await Promise.all([page.waitForNavigation({ timeout: 30000 }), page.locator('#menu-continue').click()]);
  await page.waitForSelector('#hud:not([hidden])', { timeout: 30000 });
  assert(await page.locator('#menu').isHidden(), 'menu: Continue reloads the saved slot');
  assert(errors.length === 0, `no console errors in the menu (${errors.join('; ')})`);
  await page.close();
}

const sections = [
  ['movement', movement],
  ['motionCheck', motionCheck],
  ['interactionCheck', interactionCheck],
  ['controlsCheck', controlsCheck],
  ['inventoryCheck', inventoryCheck],
  ['containersCheck', containersCheck],
  ['craftingSkillsCheck', craftingSkillsCheck],
  ['combatCheck', combatCheck],
  ['vitalsDeathCheck', vitalsDeathCheck],
  ['saveLoadCheck', saveLoadCheck],
  ['uiCheck', uiCheck],
  ['marketQuestsCheck', marketQuestsCheck],
  ['featuresCheck', featuresCheck],
  ['gameplayFlowCheck', gameplayFlowCheck],
  ['lockedRoomsCheck', lockedRoomsCheck],
  ['layoutSeedsCheck', layoutSeedsCheck],
  ['menuCheck', menuCheck],
  ['cutawayCheck', cutawayCheck],
];
const requestedWorkers = Number(process.env.VERIFY_WORKERS);
const workers = Number.isFinite(requestedWorkers) && requestedWorkers > 0
  ? Math.floor(requestedWorkers)
  : Math.min(4, availableParallelism());
const timings = process.env.VERIFY_TIMINGS === '1';
const browser = await chromium.launch(chromiumOptions(findChromium()));
try {
  let next = 0;
  const failures = [];
  const startedAt = Date.now();
  await Promise.all(Array.from({ length: Math.min(workers, sections.length) }, async () => {
    while (true) {
      const index = next++;
      if (index >= sections.length) return;
      const [name, run] = sections[index];
      const started = Date.now();
      try {
        await run(browser);
        if (timings) console.log(`# ${name} ${((Date.now() - started) / 1000).toFixed(1)}s`);
      } catch (error) {
        failures.push({ name, error });
      }
    }
  }));
  if (timings) console.log(`# total ${((Date.now() - startedAt) / 1000).toFixed(1)}s (${workers} workers)`);
  if (failures.length) throw failures[0].error;
  console.log('VERIFICATION OK');
} finally {
  await browser.close();
  await server.close();
}
