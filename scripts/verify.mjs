// Regressão focada: movimento com painéis abertos, alcance ao andar e cutaway.
// Uso: node scripts/verify.mjs [caminho/para/index.html]
import { createRequire } from 'node:module';
import { existsSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';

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
if (!existsSync(html)) throw new Error(`Falta o build: ${html}. Corre npm run build primeiro.`);
const base = 'file://' + html + '#debug&pause=1';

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
  if (!labels.includes(label)) throw new Error(`Opção «${label}» ausente no menu: ${labels.join(', ')}`);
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

  // Tecla premida antes de abrir, durante o painel e depois de fechar.
  await page.keyboard.down('w');
  await step(page, 15);
  const beforeOpen = await position(page);
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isVisible(), 'Tab abre o inventário');
  await step(page, 25);
  const whileOpen = await position(page);
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isHidden(), 'Tab fecha o inventário');
  await step(page, 25);
  const afterClose = await position(page);
  await page.keyboard.up('w');
  await step(page, 5);
  const stopped = await position(page);
  assert(distance(start, beforeOpen) > 0.2, 'W move antes de abrir o inventário');
  assert(distance(beforeOpen, whileOpen) > 0.2, 'W continua a mover com o inventário aberto');
  assert(distance(whileOpen, afterClose) > 0.2, 'W continua a mover depois de fechar o inventário');
  assert(distance(afterClose, stopped) < 1e-6, 'keyup para o movimento');

  // Movimento novo dentro do painel e blur.
  await page.keyboard.press('Tab');
  const openPos = await position(page);
  await page.keyboard.down('d');
  await step(page, 25);
  const movedD = await position(page);
  await page.keyboard.up('d');
  await step(page, 3);
  const stoppedD = await position(page);
  assert(distance(openPos, movedD) > 0.2, 'D move com o inventário aberto');
  assert(distance(movedD, stoppedD) < 1e-6, 'keyup de D para o movimento');
  await page.keyboard.down('w');
  await step(page, 3);
  const beforeBlur = await position(page);
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await step(page, 3);
  const afterBlur = await position(page);
  await page.keyboard.up('w');
  assert(distance(beforeBlur, afterBlur) < 1e-6, 'blur limpa as teclas de movimento');

  // Campos editáveis continuam protegidos, mesmo se o foco chegar durante a marcha.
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
  assert(distance(startFocus, beforeFocus) > 0.1, 'W move antes de focar um campo editável');
  assert(distance(beforeFocus, afterFocus) < 1e-6, 'foco em campo editável para o movimento');
  assert(distance(afterFocus, stoppedFocus) < 1e-6, 'movimento continua parado com campo editável focado');
  const beforeInput = await position(page);
  await page.keyboard.down('w');
  await step(page, 5);
  await page.keyboard.up('w');
  const afterInput = await position(page);
  await page.evaluate(() => document.querySelector('#verify-input')?.remove());
  assert(distance(beforeInput, afterInput) < 1e-6, 'W não move com um campo editável focado');

  // Proximidade do chão segue o alcance ao andar com o painel aberto.
  await page.evaluate(() => { window.__zm.setPos(1, 5.8); window.__zm.step(0, 1); });
  assert((await groundLabels(page)).includes('Lata de conserva'), 'item próximo aparece na coluna Ao redor');
  await page.keyboard.down('w');
  await step(page, 180);
  await page.keyboard.up('w');
  await step(page, 1, 0);
  assert(!(await groundLabels(page)).includes('Lata de conserva'), 'item sai da lista ao afastar-se a andar');

  // Contentor segue o alcance ao andar dentro de casa.
  await page.evaluate(() => { window.__zm.setPos(-12.8, -8); window.__zm.step(0, 1); });
  assert((await containerIds(page)).includes('container-house_a:fridge-0'), 'móvel próximo aparece ao alcance');
  await page.keyboard.down('d');
  await step(page, 220);
  await page.keyboard.up('d');
  await step(page, 1, 0);
  assert(!(await containerIds(page)).includes('container-house_a:fridge-0'), 'móvel sai da lista ao afastar-se a andar');

  assert(errors.length === 0, `sem erros de consola no movimento (${errors.join('; ')})`);
  await page.close();
}

async function motionCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  const state = () => page.evaluate(() => window.__zm.motion());
  const reset = () => page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });

  // Marcha: velocidade e ciclo sincronizados com a passada real (Walk_Loop, 32f).
  const start = await position(page);
  const idle = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  const walk = await state();
  const end = await position(page);
  await page.keyboard.up('w');
  const walkDist = distance(start, end);
  const walkTs = walk.speed / (1.388 / (32 / 24));
  assert(idle.anim === 'Idle' && idle.grounded && !idle.crouched, 'estado inicial em pé e parado');
  assert(walk.anim === 'Walk' && walk.speed > 1.3 && walk.speed < 1.5, 'marcha a ~1,4 m/s');
  assert(Math.abs(walk.timeScale - walkTs) < 0.02, 'timeScale da marcha acompanha a velocidade real');
  assert(Math.abs((walk.steps - idle.steps) - walkDist / 0.694) <= 1, 'passos disparam no contacto do pé');

  // Trote: toque rápido de Shift alterna o trote (Jog a ~2,8 m/s).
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
  assert(jog.anim === 'Jog' && jog.speed > 2.6 && jog.speed < 3.0, 'trote alterna com Shift e usa Jog a ~2,8 m/s');
  assert(Math.abs(jog.timeScale - jogTs) < 0.02, 'timeScale do trote acompanha a velocidade real');
  assert(Math.abs((jog.steps - jog0.steps) - jogDist / 1.275) <= 1, 'passos do trote sincronizados');
  await page.keyboard.down('Shift');
  await step(page, 2);
  await page.keyboard.up('Shift');
  await step(page, 1);

  // Corrida: usa o clip Run com passada própria e passos sincronizados.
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
  assert(run.anim === 'Run' && run.speed > 4.1 && run.speed < 4.6, 'corrida usa Run a ~4,34 m/s');
  assert(Math.abs(run.timeScale - runTs) < 0.02, 'timeScale da corrida acompanha a velocidade real');
  assert(Math.abs((run.steps - run0.steps) - runDist / 1.325) <= 1, 'passos da corrida sincronizados');

  // Crouch: alterna Control, baixa a velocidade e usa CrouchIdle/CrouchWalk.
  await reset();
  await page.keyboard.press('Control');
  await step(page, 2);
  let crouch = await state();
  assert(crouch.crouched && crouch.anim === 'CrouchIdle', 'Control agacha e mostra CrouchIdle');
  const crouchStart = await position(page);
  const crouch0 = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  crouch = await state();
  const crouchEnd = await position(page);
  await page.keyboard.up('w');
  const crouchDist = distance(crouchStart, crouchEnd);
  const crouchTs = crouch.speed / (1.18 / (48 / 24));
  assert(crouch.anim === 'CrouchWalk' && crouch.speed > 0.80 && crouch.speed < 1.00, 'marcha agachada a ~0,90 m/s');
  assert(Math.abs(crouch.timeScale - crouchTs) < 0.02, 'timeScale agachado acompanha a velocidade real');
  assert(Math.abs((crouch.steps - crouch0.steps) - crouchDist / 0.59) <= 1, 'passos agachados sincronizados');
  await page.keyboard.press('Control');
  await step(page, 2);
  crouch = await state();
  assert(!crouch.crouched && crouch.anim === 'Idle', 'Control volta a pôr de pé');

  // Salto: Space descola, atinge o vértice e aterra, voltando a Idle.
  await reset();
  await page.keyboard.press('Space');
  await step(page, 1);
  let air = await state();
  assert(!air.grounded && air.anim === 'Jump' && air.jumpHeight > 0, 'Space inicia o salto com Jump');
  await step(page, 15);
  const apex = await state();
  assert(!apex.grounded && apex.jumpHeight > 0.5, 'salto atinge o vértice');
  await page.evaluate(() => window.__zm.attack());
  await step(page, 1);
  const attackedAir = await state();
  assert(attackedAir.anim === 'Jump' && !attackedAir.grounded, 'ataque é ignorado durante o salto');
  await page.keyboard.press('Space');
  await step(page, 1);
  const secondSpace = await state();
  assert(!secondSpace.grounded && secondSpace.jumpHeight > 0.4, 'segundo Espaço no ar não reinicia o salto');
  await step(page, 26);
  const landed = await state();
  assert(landed.grounded && landed.jumpHeight === 0 && landed.anim === 'JumpLand', 'aterragem parada usa JumpLand');
  await step(page, 40);
  const recovered = await state();
  assert(recovered.grounded && recovered.anim === 'Idle', 'salto aterra e volta a Idle');

  // Saltar a partir de agachado levanta o personagem e Control é ignorado no ar.
  await page.keyboard.press('Control');
  await step(page, 1);
  await page.keyboard.press('Space');
  await step(page, 1);
  const fromCrouch = await state();
  assert(!fromCrouch.crouched && !fromCrouch.grounded && fromCrouch.anim === 'Jump', 'saltar cancela o agachamento');
  await page.keyboard.press('Control');
  await step(page, 1);
  const midair = await state();
  assert(!midair.crouched && !midair.grounded, 'Control é ignorado durante o salto');
  await step(page, 60);

  // Espaço salta mesmo com um botão do HUD focado e o painel fechado.
  await page.evaluate(() => document.querySelector('#inventory-toggle')?.focus());
  await page.keyboard.press('Space');
  await step(page, 1);
  const focusedJump = await state();
  assert(!focusedJump.grounded && focusedJump.anim === 'Jump', 'Espaço salta com botão focado e painel fechado');
  await step(page, 60);
  await page.evaluate(() => document.activeElement instanceof HTMLElement && document.activeElement.blur());

  assert(errors.length === 0, `sem erros de consola no movimento (${errors.join('; ')})`);
  await page.close();
}

async function interactionCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  // O rato já não aponta nem roda o personagem; só o movimento define a direção.
  await page.evaluate(() => { window.__zm.aim.x = 0; window.__zm.aim.z = -1; window.__zm.step(0, 1); });
  const before = await page.evaluate(() => ({ ...window.__zm.aim }));
  await page.mouse.move(120, 120);
  await page.mouse.move(700, 420);
  const after = await page.evaluate(() => ({ ...window.__zm.aim }));
  assert(Math.abs(after.x - before.x) < 1e-9 && Math.abs(after.z - before.z) < 1e-9,
    'mover o rato não altera a orientação');
  await page.keyboard.down('d');
  await step(page, 8);
  await page.keyboard.up('d');
  const movedAim = await page.evaluate(() => ({ ...window.__zm.aim }));
  assert(movedAim.x > 0.6 && movedAim.z < -0.6, 'andar vira o personagem na direção do movimento');

  // Passar o rato por cima de um item no chão mostra nome e descrição.
  const pickup = await page.evaluate(() => window.__zm.pickups().find(p => p.stacks[0]?.id === 'tshirt'));
  assert(!!pickup, 'pickup de camisola presente');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  const pt = await page.evaluate(([x, z]) => window.__zm.screenOf(x, z, 0.2), [pickup.x, pickup.z]);
  await page.mouse.move(pt.x, pt.y);
  await page.waitForFunction(() => !document.querySelector('#item-tooltip')?.hidden);
  const tip = await page.locator('#item-tooltip').innerText();
  assert(tip.includes('Camisola'), 'passar o rato sobre um item mostra o nome');
  assert(await page.evaluate(() => document.querySelector('#stage canvas').style.cursor === 'pointer'),
    'cursor muda sobre um item');
  await page.mouse.move(5, 5);
  assert(await page.locator('#item-tooltip').isHidden(), 'dica desaparece fora de itens');

  // Armas mostram estatísticas na dica de rato.
  const bat = await page.evaluate(() => window.__zm.pickups().find(p => p.stacks[0]?.id === 'wooden_bat'));
  assert(!!bat, 'pickup de taco presente');
  await page.evaluate(([x, z]) => { window.__zm.setPos(x - 1, z); window.__zm.step(0, 1); }, [bat.x, bat.z]);
  const batAt = await page.evaluate(([x, z]) => window.__zm.screenOf(x, z, 0.2), [bat.x, bat.z]);
  await page.mouse.move(batAt.x, batAt.y);
  await page.waitForFunction(() => !document.querySelector('#item-tooltip')?.hidden);
  const batTip = await page.locator('#item-tooltip').innerText();
  assert(batTip.includes('Taco de madeira') && batTip.includes('Dano') && batTip.includes('Alcance'),
    'dica de arma mostra nome, dano e alcance');
  await page.mouse.move(5, 5);

  // Cada tipo de arma escolhe o clip de ataque adequado.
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
      assert(armed.anim === 'PistolIdle', 'pistol: em repouso usa PistolIdle');
    }
    await page.evaluate(() => window.__zm.attack());
    await step(page, 1);
    const state = await page.evaluate(() => window.__zm.motion());
    assert(state.anim === clip, `${id}: ataque usa ${clip}`);
    await step(page, 70);
  }

  assert(errors.length === 0, `sem erros de consola na interação (${errors.join('; ')})`);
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

  // Casa: interior, beiral (fora do interior mas sob o telhado) e exterior.
  await move(-12, -11);
  let house = await building('house_a');
  const mainHouseRoof = group => !group.label.startsWith('roof_house_a_porch');
  assert(house.inside && house.roofs.filter(mainHouseRoof).every(group => group.hidden),
    'casa: interior oculta o telhado principal');
  assert(house.roofs.filter(group => !mainHouseRoof(group)).every(group => !group.hidden),
    'casa: alpendre independente fica visível quando não está por cima');
  assert(house.walls.every(wall => wall.opacity <= 0.2 && wall.transparent && !wall.depthWrite), 'casa: paredes translúcidas no interior');
  assert(house.furniture.every(Boolean), 'casa: mobiliário visível no interior real');
  await move(-12, -7.1);
  house = await building('house_a');
  assert(!house.inside && house.furniture.every(visible => !visible), 'casa: mobiliário esconde fora do interior');
  assert(house.roofs.every(group => group.hidden), 'casa: beiral continua a ocultar o telhado acima do jogador');
  assert(JSON.stringify(house.walls) === originalWalls, 'casa: paredes restauradas fora do interior');
  await move(-12, -6.8);
  house = await building('house_a');
  assert(roof(house, 'roof_house_a_porch')?.hidden && !roof(house, 'roof_house_a_elbow')?.hidden,
    'casa: alpendre oculta-se sozinho sem esconder o telhado principal');
  await move(-13.8, -6.8);
  house = await building('house_a');
  assert(house.roofs.every(group => !group.hidden), 'casa: passeio descoberto ao lado do alpendre não esconde o telhado');
  await move(-12, -6);
  house = await building('house_a');
  assert(house.roofs.every(group => !group.hidden), 'casa: telhado restaurado ao sair da pegada');

  // Casa B: o pórtico é uma cobertura própria fora da caixa do edifício.
  const porticoB = group => group.label.startsWith('roof_house_b_portico');
  await move(14, -8.4);
  let houseB = await building('house_b');
  assert(!houseB.inside && houseB.roofs.filter(porticoB).every(group => group.hidden) &&
    houseB.roofs.filter(group => !porticoB(group)).every(group => !group.hidden),
  'casa B: pórtico oculta-se sozinho sem esconder o telhado principal');
  assert(JSON.stringify(houseB.walls) === JSON.stringify(byLabel(baseline, 'house_b').walls),
    'casa B: paredes mantêm-se opacas debaixo do pórtico');
  await move(14, -8);
  houseB = await building('house_b');
  assert(houseB.roofs.every(group => !group.hidden), 'casa B: telhado restaurado fora do pórtico');

  // Oclusão: atrás de uma casa/posto a linha de visão para a câmara atravessa
  // o edifício, por isso telhados escondem-se e paredes ficam translúcidas.
  await move(-16, -13);
  house = await building('house_a');
  assert(house.occluding && !house.inside, 'casa: atrás do edifício marca oclusão sem estar dentro');
  assert(house.walls.every(wall => wall.opacity <= 0.2 && wall.transparent && !wall.depthWrite),
    'casa: paredes translúcidas quando tapa o jogador');
  assert(house.roofs.filter(mainHouseRoof).every(group => group.hidden) && house.furniture.every(visible => !visible),
    'casa: telhado principal escondido e mobiliário fechado na oclusão');
  await move(-17.5, 12.5);
  let gas = await building('gas_station');
  assert(gas.occluding && !gas.inside && gas.walls.every(wall => wall.opacity <= 0.2 && wall.transparent),
    'posto: quiosque fica translúcido quando tapa o jogador');

  // Celeiro: a passagem para o silo é uma cobertura própria; aqui o edifício
  // principal também fica entre o jogador e a câmara.
  await move(-28.15, -25.6);
  let barn = await building('farm_barn');
  assert(!barn.inside && barn.occluding && roof(barn, 'roof_silo_connector_roof')?.hidden,
    'celeiro: passagem do silo oculta-se e a oclusão abre o edifício principal');

  // Posto: pala exterior e interior do quiosque são independentes.
  await move(-15, 7.85);
  gas = await building('gas_station');
  assert(!gas.inside && roof(gas, 'roof_gas_canopy')?.hidden && !roof(gas, 'roof_gas_kiosk')?.hidden,
    'posto: pala oculta debaixo dela sem esconder o telhado do quiosque');
  assert(JSON.stringify(gas.walls) === JSON.stringify(byLabel(baseline, 'gas_station').walls),
    'posto: paredes do quiosque mantêm-se opacas debaixo da pala');
  assert(gas.furniture.every(visible => !visible), 'posto: mobiliário não aparece debaixo da pala');
  await move(-24, -2);
  gas = await building('gas_station');
  assert(!gas.occluding && !roof(gas, 'roof_gas_canopy')?.hidden, 'posto: pala restaurada fora da pegada e da oclusão');
  await move(-15, 15.35);
  gas = await building('gas_station');
  assert(gas.inside && roof(gas, 'roof_gas_kiosk')?.hidden && !roof(gas, 'roof_gas_canopy')?.hidden,
    'posto: interior oculta o quiosque e mantém a pala independente visível');
  assert(gas.walls.every(wall => wall.opacity <= 0.2 && wall.transparent), 'posto: paredes translúcidas no interior');
  assert(gas.furniture.every(Boolean), 'posto: mobiliário visível no interior real');
  await move(-15, 19.5);
  gas = await building('gas_station');
  assert(gas.roofs.every(group => !group.hidden) && JSON.stringify(gas.walls) === JSON.stringify(byLabel(baseline, 'gas_station').walls),
    'posto: estado original restaurado ao sair');

  // Estação: sob a pala da plataforma, o edifício principal também abre para
  // não tapar o jogador, mas o mobiliário só aparece no interior real.
  await move(13, 12.45);
  let train = await building('train_station');
  assert(!train.inside && roof(train, 'roof_station_canopy')?.hidden,
    'estação: pala da plataforma oculta debaixo dela');
  assert(roof(train, 'roof_station')?.hidden,
    'estação: telhado principal abre por ficar entre o jogador e a câmara');
  assert(train.walls.every(wall => wall.opacity <= 0.2 && wall.transparent && !wall.depthWrite),
    'estação: paredes do edifício principal abrem sob a pala');
  assert(train.furniture.every(visible => !visible), 'estação: mobiliário não aparece fora do interior');
  await move(20, 9);
  train = await building('train_station');
  assert(!train.occluding && !roof(train, 'roof_station_canopy')?.hidden && !roof(train, 'roof_station')?.hidden,
    'estação: pala e edifício principal restaurados fora da pala e da oclusão');
  assert(JSON.stringify(train.walls) === JSON.stringify(byLabel(baseline, 'train_station').walls),
    'estação: paredes restauradas fora da pala');
  await move(13, 17.2);
  train = await building('train_station');
  assert(train.inside && roof(train, 'roof_station')?.hidden && !roof(train, 'roof_station_canopy')?.hidden,
    'estação: interior oculta o edifício e mantém a pala independente visível');
  assert(train.walls.every(wall => wall.opacity <= 0.2 && wall.transparent), 'estação: paredes translúcidas no interior');
  assert(train.furniture.every(Boolean), 'estação: mobiliário visível no interior real');
  await move(13, 21);
  assert(JSON.stringify(await cutaway(page)) === JSON.stringify(baseline), 'todos os edifícios restauram o estado original');
  assert(errors.length === 0, `sem erros de consola no cutaway (${errors.join('; ')})`);
  await page.close();
}

async function controlsCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  // Espaço num tile do inventário abre o menu de opções sem saltar.
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isVisible(), 'Tab abre o inventário para os controlos');
  await page.locator('#safe-section .tile[role="button"]').first().focus();
  await step(page, 1);
  await page.keyboard.press('Space');
  await step(page, 1);
  const tile = await page.evaluate(() => ({
    motion: window.__zm.motion(),
    menu: document.querySelector('#context-menu')?.innerText ?? '',
    hidden: document.querySelector('#context-menu')?.hidden,
  }));
  assert(!tile.hidden && tile.menu.includes('Usar'), 'Espaço num tile abre o menu de opções');
  assert(tile.motion.grounded && tile.motion.anim !== 'Jump', 'Espaço num tile não salta');
  await page.locator('#inventory-title').click();
  await step(page, 1);

  // Shift+W continua a correr com um botão do painel focado.
  await page.locator('#sort-pockets').click();
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  await page.keyboard.down('Shift');
  await page.keyboard.down('w');
  await step(page, 90);
  const run = await page.evaluate(() => window.__zm.motion());
  await page.keyboard.up('w');
  await page.keyboard.up('Shift');
  await step(page, 5);
  assert(run.anim === 'Run' && run.speed > 4.1 && run.speed < 4.6, 'Shift+W corre com botão do painel focado');

  // Arrastar um atalho para o chão não remove o atalho nem cria item.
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
    'Arrastar atalho para o chão não remove o atalho');
  await page.keyboard.press('Tab');
  await step(page, 1);

  // Ctrl premido, foco num campo editável e libertação não agacha.
  await page.evaluate(() => { const input = document.createElement('input'); input.id = 'verify-ctrl-input'; document.body.append(input); });
  await page.keyboard.down('Control');
  await page.evaluate(() => document.querySelector('#verify-ctrl-input')?.focus());
  await page.keyboard.up('Control');
  await step(page, 1);
  assert(!(await page.evaluate(() => window.__zm.motion().crouched)), 'Soltar Ctrl com campo editável focado não agacha');
  await page.evaluate(() => document.querySelector('#verify-ctrl-input')?.remove());

  assert(errors.length === 0, `sem erros de consola nos controlos (${errors.join('; ')})`);
  await page.close();
}

async function inventoryCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);

  // Roupa primeiro: dá bolsos e capacidade para o resto.
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `inventário: recolher ${id}`);
  const worn = await inventory(page);
  assert(worn.clothing.torso === 'tshirt' && worn.clothing.legs === 'jeans' && worn.clothing.backpack === 'backpack',
    'inventário: roupa recolhida veste automaticamente');

  // Equipar arma pelo atalho.
  assert(await pickItem(page, 'wooden_bat'), 'inventário: recolher taco');
  const batSlot = (await inventory(page)).hotbar.indexOf('wooden_bat');
  assert(batSlot >= 0, 'inventário: arma recolhida entra num atalho');
  await page.keyboard.press(String(batSlot + 1));
  await step(page, 1);
  assert((await inventory(page)).equipped === 'wooden_bat', 'inventário: tecla do atalho empunha a arma');
  assert((await page.locator('#equipped').innerText()).includes('Taco de madeira'), 'inventário: HUD mostra a arma empunhada');

  // Consumível: os vitais descem com o tempo e a água repõe a sede.
  await page.evaluate(() => { window.__zm.setPos(29, 29); window.__zm.step(0, 1); });
  await step(page, 60, 1);
  const thirsty = await vitals(page);
  assert(thirsty.thirst < 100 && thirsty.hunger < 100 && thirsty.energy < 100 && thirsty.hp === 100,
    'inventário: vitais descem com o tempo sem morte');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  const waterSlot = (await inventory(page)).hotbar.indexOf('water_bottle');
  assert(waterSlot >= 0, 'inventário: água está num atalho');
  await page.keyboard.press(String(waterSlot + 1));
  await step(page, 1);
  const hydrated = await vitals(page);
  assert(hydrated.thirst > thirsty.thirst, 'inventário: usar consumível repõe a sede');
  assert(!(await inventory(page)).containers.safe.some(cell => cell?.id === 'water_bottle'),
    'inventário: consumível usado sai do contentor seguro');

  // Largar pelo menu de contexto a partir do contentor seguro.
  await openPanel(page);
  await contextAction(page, page.locator('#safe-section .tile[aria-label^="Ligadura"]').first(), 'Largar');
  assert(!(await inventory(page)).containers.safe.some(cell => cell?.id === 'bandage'), 'inventário: largar remove a ligadura do seguro');
  assert((await page.evaluate(() => window.__zm.pickups())).some(p => p.stacks.some(s => s.id === 'bandage') && Math.hypot(p.x - 2, p.z - 6) < 3),
    'inventário: item largado aparece no chão');
  await closePanel(page);

  // Dividir pilha ao meio.
  assert(await pickItem(page, 'cloth_rags'), 'inventário: recolher trapos');
  await openPanel(page);
  await contextAction(page, page.locator('#body-sections .tile[aria-label^="Trapos"]').first(), 'Dividir metade');
  const split = await inventory(page);
  const rags = Object.values(split.containers).flat().filter(cell => cell?.id === 'cloth_rags');
  assert(rags.length === 2 && rags.every(cell => cell.quantity === 1), 'inventário: dividir metade cria duas pilhas iguais');
  await closePanel(page);

  // Ordenar bolsos: junta pilhas iguais e ordena por categoria.
  assert(await pickItem(page, 'food_can'), 'inventário: recolher lata');
  await openPanel(page);
  const safeBefore = JSON.stringify((await inventory(page)).containers.safe);
  const totalsBefore = await itemCounts(page);
  await page.locator('#sort-pockets').click();
  await step(page, 1);
  const sorted = await inventory(page);
  const bodyOrder = ['torso', 'legs', 'vest', 'pouch', 'backpack', 'head', 'face', 'waist', 'feet'];
  const pockets = bodyOrder.flatMap(slot => sorted.containers[slot]).filter(Boolean);
  assert(pockets.length === 2 && pockets[0].id === 'food_can' && pockets[1].id === 'cloth_rags' && pockets[1].quantity === 2,
    'inventário: ordenar bolsos junta trapos e põe consumível antes de material');
  assert(JSON.stringify(sorted.containers.safe) === safeBefore, 'inventário: ordenar bolsos não mexe no contentor seguro');
  const totalsAfter = await itemCounts(page);
  assert(JSON.stringify(Object.entries(totalsAfter).sort()) === JSON.stringify(Object.entries(totalsBefore).sort()),
    'inventário: ordenar bolsos conserva os itens');

  // Pesquisa e filtro por categoria.
  await page.locator('#item-search').fill('trapos');
  await step(page, 1);
  const search = await page.evaluate(() => [...document.querySelectorAll('#body-sections .cells .tile[role="button"]')].map(tile => ({
    label: tile.getAttribute('aria-label') ?? '', filtered: tile.classList.contains('filtered-out'),
  })));
  assert(search.length >= 2 && search.some(tile => !tile.filtered && tile.label.startsWith('Trapos')) &&
    search.every(tile => tile.filtered || tile.label.startsWith('Trapos')), 'inventário: pesquisa filtra itens por nome');
  await page.locator('#item-search').fill('');
  await page.locator('[data-action="filter-material"]').click();
  await step(page, 1);
  const category = await page.evaluate(() => [...document.querySelectorAll('#body-sections .cells .tile[role="button"]')].map(tile => ({
    material: tile.classList.contains('item-material'),
    consumable: tile.classList.contains('item-consumable'),
    filtered: tile.classList.contains('filtered-out'),
  })));
  assert(category.some(tile => tile.material && !tile.filtered) && category.some(tile => tile.consumable && tile.filtered),
    'inventário: filtro de categoria esconde as outras categorias');
  await page.locator('[data-action="filter-all"]').click();
  await step(page, 1);

  // Contentor seguro: guardar e devolver aos bolsos.
  await contextAction(page, page.locator('#body-sections .tile[aria-label^="Lata de conserva"]').first(), 'Mover para o seguro');
  assert((await inventory(page)).containers.safe.some(cell => cell?.id === 'food_can'), 'inventário: mover para o seguro guarda a lata');
  await contextAction(page, page.locator('#safe-section .tile[aria-label^="Lata de conserva"]').first(), 'Mover para os bolsos');
  const returned = await inventory(page);
  assert(!returned.containers.safe.some(cell => cell?.id === 'food_can') &&
    Object.entries(returned.containers).some(([slot, cells]) => !['safe', 'holster', 'primary1', 'primary2'].includes(slot) && cells.some(cell => cell?.id === 'food_can')),
    'inventário: mover para os bolsos devolve a lata');
  await closePanel(page);

  assert(errors.length === 0, `sem erros de consola no inventário (${errors.join('; ')})`);
  await page.close();
}

async function containersCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `contentores: recolher ${id}`);

  const fridge = await page.evaluate(() => {
    const g = window.__zm;
    const entry = g.containers().find(c => c.id === 'house_a:fridge-0');
    if (!entry) return null;
    g.setPos(entry.front.x, entry.front.z);
    g.step(0, 1);
    return { id: entry.id, searched: entry.searched, items: entry.items.length };
  });
  assert(fridge && !fridge.searched && fridge.items > 0, 'contentores: frigorífico começa por revistar');
  await step(page, 1, 0);
  assert(await page.locator('#interaction').isVisible() && (await page.locator('#interaction').innerText()).includes('Abrir Frigorífico'),
    'contentores: prompt anuncia o móvel ao alcance');
  await page.keyboard.press('e');
  await step(page, 1);
  assert(await page.locator('#inventory').isVisible(), 'contentores: E abre o inventário no móvel');
  assert(await page.locator('#nearby-list [data-action="container-house_a:fridge-0"]').isVisible(),
    'contentores: móvel aparece na coluna Ao redor');
  const opened = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0'));
  assert(opened.searched && opened.items.length > 0, 'contentores: revistar marca o móvel como visto');

  const beforeTake = await itemCounts(page);
  await page.locator('#nearby-list [data-action="take-house_a:fridge-0"]').click();
  await step(page, 1);
  const emptied = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0'));
  const afterTake = await itemCounts(page);
  assert(emptied.items.length === 0, 'contentores: apanhar tudo esvazia o móvel');
  assert((afterTake.water_bottle ?? 0) === (beforeTake.water_bottle ?? 0) + 2 &&
    (afterTake.food_can ?? 0) === (beforeTake.food_can ?? 0) + 1 &&
    (afterTake.cooked_meal ?? 0) === (beforeTake.cooked_meal ?? 0) + 1,
  'contentores: apanhar tudo traz o conteúdo para o inventário');

  await contextAction(page, page.locator('#body-sections .tile[aria-label^="Lata de conserva"]').first(), 'Guardar em Frigorífico');
  const deposited = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0').items);
  assert(deposited.length === 1 && deposited[0].id === 'food_can' && deposited[0].quantity === 1,
    'contentores: guardar item coloca-o no móvel aberto');
  assert(((await itemCounts(page)).food_can ?? 0) === (beforeTake.food_can ?? 0), 'contentores: guardar transfere sem duplicar');

  await page.locator('#nearby-list .ground-bag.container .cells .tile[role="button"]').first().dblclick();
  await step(page, 1);
  const returned = await page.evaluate(() => window.__zm.containers().find(c => c.id === 'house_a:fridge-0').items);
  assert(returned.length === 0 && ((await itemCounts(page)).food_can ?? 0) === (beforeTake.food_can ?? 0) + 1,
    'contentores: duplo clique no móvel transfere o item para os bolsos');
  await closePanel(page);

  assert(errors.length === 0, `sem erros de consola nos contentores (${errors.join('; ')})`);
  await page.close();
}

async function craftingSkillsCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `crafting: recolher ${id}`);
  assert(await pickItem(page, 'cloth_rags'), 'crafting: recolher trapos do chão');
  const washing = await page.evaluate(() => {
    const g = window.__zm;
    const entry = g.containers().find(c => c.kind === 'washing_machine');
    if (!entry) return null;
    g.setPos(entry.front.x, entry.front.z);
    g.step(0, 1);
    return { id: entry.id };
  });
  assert(!!washing, 'crafting: máquina de lavar presente');
  await takeContainer(page, washing.id);
  assert(await pickItem(page, 'laptop'), 'crafting: recolher portátil');
  assert(await pickItem(page, 'wire_spool'), 'crafting: recolher bobina de fio');

  const before = await itemCounts(page);
  assert((before.cloth_rags ?? 0) >= 3 && before.laptop === 1 && (before.wire_spool ?? 0) >= 1, 'crafting: ingredientes preparados');
  const gated = await page.evaluate(() => window.__zm.craft('circuit_board'));
  assert(gated.ok === false && gated.message === 'Aproxima-te da estação: Bancada.', 'crafting: receita de bancada recusada longe da estação');
  const unchanged = await itemCounts(page);
  assert(unchanged.laptop === before.laptop && unchanged.wire_spool === before.wire_spool, 'crafting: recusa não consome ingredientes');

  const skillsBefore = await skills(page);
  const rope = await page.evaluate(() => window.__zm.craft('rope'));
  assert(rope.ok === true && rope.message === 'Fabricado · Corda improvisada', 'crafting: receita à mão produz corda');
  const afterRope = await itemCounts(page);
  assert((afterRope.cloth_rags ?? 0) === (before.cloth_rags ?? 0) - 3 && (afterRope.rope ?? 0) === (before.rope ?? 0) + 1,
    'crafting: receita à mão consome 3 trapos e dá 1 corda');
  const skillsAfterRope = await skills(page);
  assert(skillsBefore['Machado'].level === 1 && skillsBefore['Machado'].xp.startsWith('0 / 50') &&
    skillsAfterRope['Machado'].level === 1 && skillsAfterRope['Machado'].xp.startsWith('10 / 50'),
  'crafting: XP de Machado sobe com a corda');
  await closePanel(page);

  await page.evaluate(() => { window.__zm.setPos(-23.8, -12.3); window.__zm.step(0, 1); });
  const board = await page.evaluate(() => window.__zm.craft('circuit_board'));
  assert(board.ok === true && board.message === 'Fabricado · Placa eletrónica', 'crafting: receita de bancada produz placa');
  const afterBoard = await itemCounts(page);
  assert((afterBoard.laptop ?? 0) === 0 && (afterBoard.wire_spool ?? 0) === (before.wire_spool ?? 0) - 1 && (afterBoard.circuit_board ?? 0) === 1,
    'crafting: bancada consome portátil e bobina e dá placa');
  const skillsAfterBoard = await skills(page);
  assert(skillsAfterBoard['Eletrónica'].level === 2 && skillsAfterBoard['Eletrónica'].xp.startsWith('23 / 62'),
    'crafting: XP de Eletrónica inclui o bónus de estudante');
  await closePanel(page);

  assert(errors.length === 0, `sem erros de consola no crafting (${errors.join('; ')})`);
  await page.close();
}

async function combatCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `combate: recolher ${id}`);
  assert(await pickItem(page, 'pistol'), 'combate: recolher pistola');
  assert(await pickItem(page, 'ammo_box'), 'combate: recolher caixa de munições');
  const skillsBefore = await skills(page);
  await closePanel(page);

  // Recarregar com R: abre a caixa e carrega 12 balas.
  await page.evaluate(() => { const g = window.__zm; g.equip('pistol'); g.setAmmo(0); g.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#ammo').innerText()) === '0 balas', 'combate: HUD mostra munição da pistola');
  await page.keyboard.press('r');
  await step(page, 1);
  assert((await inventory(page)).ammo === 12 && ((await itemCounts(page)).ammo_box ?? 0) === 0, 'combate: R abre a caixa e carrega 12 balas');
  assert((await page.locator('#ammo').innerText()) === '12 balas', 'combate: HUD atualiza após recarga');

  // Arma de fogo: dois tiros abatem o zombie_a de (17, 6) e largam saque.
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
  assert(ranged.shots.length === 2 && ranged.shots[0].anim === 'PistolShoot', 'combate: pistola dispara com animação PistolShoot');
  assert(ranged.shots[0].ammoBefore === 12 && ranged.shots[0].ammoAfter === 11 && !ranged.shots[0].dead,
    'combate: disparo gasta bala e fere sem abater');
  assert(ranged.dead && ranged.shots[1].dead && ranged.ammo === 10, 'combate: segundo disparo abate o zombie');
  assert(ranged.loot > 0, 'combate: zombie abatido larga saque');

  // Sem munição não dispara e avisa.
  const dry = await page.evaluate(() => {
    const g = window.__zm;
    g.setAmmo(0); g.equip('pistol'); g.step(0, 1);
    g.attack(); g.step(1 / 60, 15);
    return { ammo: g.inventory().ammo, toast: document.querySelector('#toasts')?.innerText ?? '' };
  });
  assert(dry.ammo === 0 && dry.toast.includes('Sem balas'), 'combate: sem munição não dispara e avisa');

  // Corpo a corpo: faca abate três zombies e sobe a competência.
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
  assert(melee.every(entry => !entry.missing && entry.dead), 'combate: corpo a corpo abate os zombies');
  assert(melee[0].kind === 'zombie_a' && melee[0].hits === 2 && melee[0].aliveAfterFirst && melee[0].anims.includes('AttackStab'),
    'combate: faca fere na primeira vez e abate na segunda com AttackStab');
  const skillsAfter = await skills(page);
  assert(skillsBefore['Corpo a corpo'].level === 1 && skillsAfter['Corpo a corpo'].level >= 2,
    'combate: XP de corpo a corpo sobe de nível');
  await closePanel(page);

  assert(errors.length === 0, `sem erros de consola no combate (${errors.join('; ')})`);
  await page.close();
}

async function vitalsDeathCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6');
  await step(page, 1, 0);
  for (const id of ['tshirt', 'jeans', 'backpack']) assert(await pickItem(page, id), `vitais: recolher ${id}`);

  // Fome, sede e energia descem com o tempo.
  await page.evaluate(() => { window.__zm.setPos(29, 29); window.__zm.step(0, 1); });
  const full = await vitals(page);
  await step(page, 60, 1);
  const aged = await vitals(page);
  assert(aged.hunger < full.hunger && aged.thirst < full.thirst && aged.energy < full.energy && aged.hp === full.hp,
    'vitais: fome, sede e energia descem com o tempo');

  // Sprint gasta stamina e sede; parar recupera stamina.
  await page.evaluate(() => { window.__zm.setPos(25, 28); window.__zm.step(0, 1); });
  const beforeSprint = await vitals(page);
  await page.evaluate(() => window.__zm.setInput(['shift', 'w']));
  await step(page, 120);
  const sprinted = await vitals(page);
  await page.evaluate(() => window.__zm.setInput([]));
  assert(sprinted.stamina < beforeSprint.stamina - 15 && sprinted.thirst < beforeSprint.thirst,
    'vitais: correr gasta stamina e mais sede');
  await step(page, 120);
  const rested = await vitals(page);
  assert(rested.stamina > sprinted.stamina, 'vitais: stamina recupera em repouso');

  // Um golpe de zombie baixa a vida; a ligadura recupera.
  await page.evaluate(() => { window.__zm.setPos(-7, -5); window.__zm.step(0, 1); });
  const hurt = await page.evaluate(() => {
    const g = window.__zm;
    for (let frames = 0; frames < 180 && g.vitals().hp === 100; frames += 5) g.step(1 / 60, 5);
    return { hp: g.vitals().hp };
  });
  assert(hurt.hp < 100, 'vitais: zombie fere o jogador ao alcance');
  await page.evaluate(() => { window.__zm.setPos(2, 6); window.__zm.step(0, 1); });
  const beforeHeal = await vitals(page);
  const bandageSlot = (await inventory(page)).hotbar.indexOf('bandage');
  assert(bandageSlot >= 0, 'vitais: ligadura está num atalho');
  await page.keyboard.press(String(bandageSlot + 1));
  await step(page, 1);
  assert((await vitals(page)).hp > beforeHeal.hp && !(await inventory(page)).containers.safe.some(cell => cell?.id === 'bandage'),
    'vitais: ligadura recupera vida e é consumida');

  // Morte junto ao zombie_b: saco de saque, respawn no abrigo e seguro intacto.
  assert(await pickItem(page, 'food_can'), 'vitais: recolher lata para o saco');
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
  assert(death.frames < 900 && Math.hypot(death.pos.x + 26, death.pos.z + 4.65) < 0.05, 'vitais: morte devolve o jogador ao abrigo');
  assert(death.vitals.hp === 100 && death.vitals.hunger > 99.9 && death.vitals.thirst > 99.9 && death.vitals.energy > 99.9,
    'vitais: respawn repõe os vitais');
  assert(!death.clothing.torso && !death.clothing.legs && !death.clothing.backpack && death.equipped === null && death.ammo === 0,
    'vitais: respawn esvazia roupa, armas e munição');
  assert(JSON.stringify(death.containers.safe) === JSON.stringify(death.before.safe), 'vitais: contentor seguro sobrevive à morte');
  const bag = death.pickups.find(p => p.bag);
  assert(!!bag && ['tshirt', 'jeans', 'backpack', 'knife', 'food_can'].every(id => bag.stacks.some(s => s.id === id)),
    'vitais: saco de saque guarda roupa, arma e itens');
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
    'vitais: apanhar o saco recupera a roupa');
  assert(bagPick.holster.some(cell => cell?.id === 'knife') && bagPick.stacks.some(stack => stack.id === 'food_can') &&
    bagPick.safe.some(cell => cell?.id === 'water_bottle'), 'vitais: apanhar o saco recupera arma e itens e mantém o seguro');

  assert(errors.length === 0, `sem erros de consola nos vitais (${errors.join('; ')})`);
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
  assert(setup.picked.tshirt && setup.picked.jeans && setup.picked.backpack && setup.picked.pistol, 'save/load: estado preparado com roupa e pistola');
  assert(setup.rope.ok && setup.upgrade.ok, 'save/load: corda e melhoria da horta fabricadas');

  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('zona_morta_save_v1') ?? 'null'));
  assert(saved !== null, 'save/load: gravação existe no localStorage fora de #debug');
  assert(saved.inventory.equipped === 'pistol' && saved.inventory.ammo === 7 &&
    saved.inventory.clothing.torso === 'tshirt' && saved.inventory.clothing.legs === 'jeans' && saved.inventory.clothing.backpack === 'backpack',
  'save/load: inventário, roupa e arma guardados');
  const savedSkills = JSON.parse(saved.skills);
  assert(savedSkills.skills.woodcutting.xp > 0 && savedSkills.skills.farming.xp > 0, 'save/load: XP das skills guardada');
  assert(saved.stations.levels.garden_plot === 2, 'save/load: melhoria da estação guardada');
  const savedFridge = saved.containers.find(entry => entry.id === 'house_a:fridge-0');
  assert(savedFridge?.searched === true && savedFridge.items.length === 0, 'save/load: estado do móvel guardado');

  await page.goto('file://' + html);
  await page.waitForFunction(() => document.querySelector('#equipped')?.textContent === 'Pistola 9 mm', null, { timeout: 20000 });
  assert((await page.locator('#ammo').innerText()) === '7 balas', 'save/load: HUD recarrega arma e munição guardadas');
  await page.keyboard.press('Tab');
  await page.waitForSelector('#inventory:not([hidden])');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const gear = await page.locator('#body-sections .gear-card strong').allInnerTexts();
  assert(gear.includes('Camisola') && gear.includes('Calças de ganga') && gear.includes('Mochila'),
    'save/load: roupa vestida recarregada no painel');
  await page.locator('#show-skills').click();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  const skillRows = await page.locator('#skill-panel .skill').evaluateAll(rows => Object.fromEntries(rows.map(row => [
    row.querySelector('strong')?.textContent ?? '', row.querySelector('small')?.textContent ?? '',
  ])));
  assert(skillRows['Machado']?.includes('10 / 50 XP') && skillRows['Agricultura']?.includes('20 / 50 XP'),
    'save/load: XP das skills recarregada no painel');

  assert(errors.length === 0, `sem erros de consola no save/load (${errors.join('; ')})`);
  await page.close();
}

async function uiCheck(browser) {
  const { page, errors } = await open(browser, '&x=2&z=6&zoom=6', { width: 1280, height: 900 });
  await step(page, 1, 0);
  assert(await page.locator('#hud').isVisible(), 'UI: HUD visível no arranque');
  assert(await page.locator('#inventory').isHidden() && await page.locator('#help').isHidden(), 'UI: painéis fechados no arranque');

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
  assert(map.width === 132 && map.height === 132 && map.colors > 3 && map.lit > 20, 'UI: minimapa desenha o mapa e o jogador');

  await page.keyboard.press('Tab');
  await step(page, 1);
  assert(await page.locator('#inventory').isVisible() && await page.locator('#equipment-panel').isVisible(),
    'UI: Tab abre o painel de equipamento');
  assert(await page.locator('#recipe-panel').isHidden() && await page.locator('#skill-panel').isHidden(),
    'UI: separadores começam no inventário');
  await page.locator('#show-crafting').click();
  await step(page, 1);
  assert(await page.locator('#recipe-panel').isVisible() && await page.locator('#equipment-panel').isHidden(),
    'UI: separador Crafting troca o painel');
  assert((await page.locator('#recipe-list .recipe').count()) > 0 && (await page.locator('#station-filters button').count()) === 5,
    'UI: crafting lista receitas e estações');
  await page.locator('[data-action="filter-workbench"]').click();
  await step(page, 1);
  assert((await page.locator('#recipe-list .recipe').count()) > 0 &&
    await page.locator('[data-action="filter-workbench"]').getAttribute('aria-pressed') === 'true',
  'UI: filtro de bancada mostra receitas da estação');
  await page.locator('#show-skills').click();
  await step(page, 1);
  assert(await page.locator('#skill-panel').isVisible() && (await page.locator('#skill-panel .skill').count()) === 13 &&
    (await page.locator('#skill-panel .attributes > div').count()) === 4, 'UI: separador Skills lista atributos e competências');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#inventory').isHidden(), 'UI: Esc fecha o inventário');
  await page.keyboard.press('c');
  await step(page, 1);
  assert(await page.locator('#inventory').isVisible() && await page.locator('#recipe-panel').isVisible(),
    'UI: C abre diretamente o crafting');
  await page.keyboard.press('i');
  await step(page, 1);
  assert(await page.locator('#inventory').isHidden(), 'UI: I fecha o painel');

  await page.keyboard.press('h');
  await step(page, 1);
  assert(await page.locator('#help').isVisible() && await page.locator('#help-toggle').getAttribute('aria-expanded') === 'true',
    'UI: H abre ajuda e definições');
  const helpText = await page.locator('#help').innerText();
  assert(helpText.includes('Atalhos') && helpText.includes('Definições'), 'UI: ajuda mostra atalhos e definições');
  await page.locator('#setting-minimap').click();
  await step(page, 1);
  assert(await page.locator('#setting-minimap').getAttribute('aria-pressed') === 'false' &&
    await page.evaluate(() => document.documentElement.classList.contains('ui-no-minimap')),
  'UI: definição do minimapa desliga o minimapa');
  await page.locator('#setting-sound').click();
  await step(page, 1);
  assert(await page.locator('#sound-toggle').getAttribute('aria-pressed') === 'false' &&
    (await page.locator('#setting-sound strong').innerText()) === 'Desligado', 'UI: definição de som silencia o jogo');
  await page.locator('#settings-reset').click();
  await step(page, 1);
  assert(await page.locator('#setting-minimap').getAttribute('aria-pressed') === 'true' &&
    await page.locator('#sound-toggle').getAttribute('aria-pressed') === 'true' &&
    await page.evaluate(() => !document.documentElement.classList.contains('ui-no-minimap')),
  'UI: repor definições restaura os valores');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#help').isHidden(), 'UI: Esc fecha a ajuda');
  await page.keyboard.press('h');
  await step(page, 1);
  await page.keyboard.press('h');
  await step(page, 1);
  assert(await page.locator('#help').isHidden(), 'UI: H volta a fechar a ajuda');

  await page.evaluate(() => { window.__zm.setTime(22); window.__zm.setWeather('chuva'); window.__zm.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#clock').innerText()) === '22:00', 'UI: relógio mostra a hora definida');
  assert((await page.locator('#conditions').getAttribute('title')) === 'Noite · Chuva', 'UI: condições mostram noite e chuva');
  assert(await page.locator('#moodles').isVisible() && (await page.locator('#moodles').innerText()).includes('Molhado'),
    'UI: moodles avisam do estado molhado');
  await page.evaluate(() => { window.__zm.setWeather('limpo'); window.__zm.step(0, 1); });
  await step(page, 1);
  assert(await page.locator('#moodles').isHidden(), 'UI: moodles desaparecem sem avisos');
  await page.keyboard.press('f');
  await step(page, 1);
  assert(await page.locator('#flashlight-toggle').getAttribute('aria-pressed') === 'true', 'UI: F liga a lanterna');
  await page.keyboard.press('f');
  await step(page, 1);
  assert(await page.locator('#flashlight-toggle').getAttribute('aria-pressed') === 'false', 'UI: F desliga a lanterna');

  assert(errors.length === 0, `sem erros de consola na UI (${errors.join('; ')})`);
  await page.close();
}

async function marketQuestsCheck(browser) {
  const { page, errors } = await open(browser, '&x=13&z=17.2&zoom=6');
  await step(page, 1, 0);

  const first = await page.evaluate(() => window.__zm.quests());
  assert(first.completed.includes('estacao') && first.active === 'primeiro_saque',
    'objetivos: proximidade da estação conclui o primeiro objetivo');
  assert(await pickItem(page, 'tshirt'), 'objetivos: recolher um item para o primeiro saque');
  const second = await page.evaluate(() => window.__zm.quests());
  assert(second.active === 'refeicao_quente', 'objetivos: primeiro saque avança a cadeia');
  assert(await pickItem(page, 'food_can'), 'objetivos: recolher comida para a refeição');
  await page.evaluate(() => { window.__zm.setPos(-29.8, -9.5); window.__zm.step(0, 1); });
  await step(page, 1);
  const meal = await page.evaluate(() => window.__zm.craft('cooked_meal'));
  assert(meal.ok === true, 'objetivos: cozinhar refeição na fogueira');
  assert(await pickItem(page, 'cloth_rags'), 'objetivos: recolher trapos para a ligadura');
  assert(await pickItem(page, 'alcohol_bottle'), 'objetivos: recolher álcool para a ligadura');
  const bandage = await page.evaluate(() => window.__zm.craft('bandage'));
  assert(bandage.ok === true, 'objetivos: fabricar ligadura à mão');
  const fourth = await page.evaluate(() => window.__zm.quests());
  assert(fourth.active === 'mercado_negro' && fourth.completed.length === 4,
    'objetivos: refeição e ligadura concluem os objetivos intermédios');
  await page.keyboard.press('j');
  await step(page, 1);
  assert(await page.locator('#quests').isVisible(), 'objetivos: J abre o diário');
  assert((await page.locator('#quests-list .quest-card').count()) === 5, 'objetivos: diário lista os cinco objetivos');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#quests').isHidden(), 'objetivos: Esc fecha o diário');

  await page.evaluate(() => { window.__zm.setPos(-18.5, -11.7); window.__zm.step(0, 1); });
  await step(page, 1);
  assert((await page.locator('#interaction').innerText()).includes('Abrir Mercado Negro'),
    'mercado: rádio mostra o prompt de interação');
  await page.keyboard.press('e');
  await step(page, 1);
  assert(await page.locator('#market').isVisible(), 'mercado: E abre o Mercado Negro');
  await page.keyboard.press('h');
  await step(page, 1);
  assert(await page.locator('#help').isVisible() && await page.locator('#market').isHidden(),
    'mercado: H fecha o mercado e abre a ajuda');
  await page.keyboard.press('Escape');
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  assert(await page.locator('#market').isVisible(), 'mercado: E reabre o mercado');

  await page.locator('#market-tab-sell').click();
  await step(page, 1);
  assert(await page.locator('[data-action="market-sell-tshirt"]').count() === 0,
    'mercado: roupa vestida não aparece na lista de venda');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await pickItem(page, 'water_bottle'), 'mercado: recolher água para vender');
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
  assert(coinsAfterSell === 12 && state.market.traded === 12, 'mercado: vender itens credita moedas e valor negociado');
  assert(state.quests.completed.includes('mercado_negro') && state.quests.active === null,
    'objetivos: primeira troca no mercado conclui a cadeia');

  await page.locator('#market-tab-buy').click();
  await step(page, 1);
  await page.locator('[data-action="market-buy-bandage"]').click();
  await step(page, 1);
  state = await page.evaluate(() => ({ inv: window.__zm.inventory(), market: window.__zm.market() }));
  const coinsAfterBuy = state.inv.stacks.find(stack => stack.id === 'crypto_coin')?.quantity ?? 0;
  assert(coinsAfterBuy === 6 && state.market.stock.bandage === 5,
    'mercado: comprar debita moedas e reduz o stock');
  await page.keyboard.press('Escape');
  await step(page, 1);
  assert(await page.locator('#market').isHidden(), 'mercado: Esc fecha o mercado');

  await page.evaluate(() => { window.__zm.setPos(-23.8, -12.3); window.__zm.step(0, 1); });
  await step(page, 1);
  await page.keyboard.press('c');
  await step(page, 1);
  await page.locator('[data-action="filter-workbench"]').click();
  await step(page, 1);
  assert(await page.locator('#recipe-list [data-action="workbench_stage_1"]').count() === 0 &&
    await page.locator('#recipe-list [data-action="gpu_rig"]').count() === 1,
  'estacoes: bancada sem receita redundante e com estrutura do rig');
  assert(await page.evaluate(() => window.__zm.stations().extras.base === false),
    'estacoes: rig de GPUs começa sem estrutura base');
  await closePanel(page);

  await page.evaluate(() => { window.__zm.setPos(-28.8, -12.3); window.__zm.step(0, 1); });
  await step(page, 1);
  await page.keyboard.press('e');
  await step(page, 1);
  await page.locator('[data-action="filter-workbench"]').click();
  await step(page, 1);
  assert(await page.locator('#recipe-list .station-note').count() === 0,
    'estacoes: melhorias ficam alcançáveis junto da estação-alvo');

  assert(errors.length === 0, `sem erros de consola no mercado e objetivos (${errors.join('; ')})`);
  await page.close();
}

const browser = await chromium.launch({ executablePath: findChromium() });
try {
  await movement(browser);
  await motionCheck(browser);
  await interactionCheck(browser);
  await controlsCheck(browser);
  await inventoryCheck(browser);
  await containersCheck(browser);
  await craftingSkillsCheck(browser);
  await combatCheck(browser);
  await vitalsDeathCheck(browser);
  await saveLoadCheck(browser);
  await uiCheck(browser);
  await marketQuestsCheck(browser);
  await cutawayCheck(browser);
  console.log('VERIFICAÇÃO OK');
} finally {
  await browser.close();
}
