// Regressão focada: movimento com painéis abertos, alcance ao andar e cutaway.
// Uso: node scripts/verify.mjs [caminho/para/index.html]
import { createRequire } from 'node:module';
import { existsSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';

const require = createRequire('/usr/lib/node_modules/@playwright/cli/node_modules/');
const { chromium } = require('playwright');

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

async function movement(browser) {
  const { page, errors } = await open(browser, '&x=-6&z=3&zoom=6');
  await step(page, 1, 0);
  const start = await position(page);

  // Tecla premida antes de abrir, durante o painel e depois de fechar.
  await page.keyboard.down('w');
  await step(page, 5);
  const beforeOpen = await position(page);
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isVisible(), 'Tab abre o inventário');
  await step(page, 10);
  const whileOpen = await position(page);
  await page.keyboard.press('Tab');
  assert(await page.locator('#inventory').isHidden(), 'Tab fecha o inventário');
  await step(page, 10);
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
  await step(page, 10);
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
  await step(page, 5);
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
  await step(page, 90);
  await page.keyboard.up('w');
  await step(page, 1, 0);
  assert(!(await groundLabels(page)).includes('Lata de conserva'), 'item sai da lista ao afastar-se a andar');

  // Contentor segue o alcance ao andar dentro de casa.
  await page.evaluate(() => { window.__zm.setPos(-12.8, -8); window.__zm.step(0, 1); });
  assert((await containerIds(page)).includes('container-house_a:fridge-0'), 'móvel próximo aparece ao alcance');
  await page.keyboard.down('d');
  await step(page, 110);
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

  // Marcha: velocidade e ciclo sincronizados com a passada real.
  const start = await position(page);
  const idle = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  const walk = await state();
  const end = await position(page);
  await page.keyboard.up('w');
  const walkDist = distance(start, end);
  const walkTs = walk.speed / (1.54 / (20 / 24));
  assert(idle.anim === 'Idle' && idle.grounded && !idle.crouched, 'estado inicial em pé e parado');
  assert(walk.anim === 'Walk' && walk.speed > 2.8 && walk.speed < 3.2, 'marcha a ~3,0 m/s');
  assert(Math.abs(walk.timeScale - walkTs) < 0.02, 'timeScale da marcha acompanha a velocidade real');
  assert(Math.abs((walk.steps - idle.steps) - walkDist / 0.769) <= 1, 'passos disparam no contacto do pé');

  // Crouch: alterna X, baixa a velocidade e usa CrouchIdle/CrouchWalk.
  await reset();
  await page.keyboard.press('x');
  await step(page, 2);
  let crouch = await state();
  assert(crouch.crouched && crouch.anim === 'CrouchIdle', 'X agacha e mostra CrouchIdle');
  const crouchStart = await position(page);
  const crouch0 = await state();
  await page.keyboard.down('w');
  await step(page, 90);
  crouch = await state();
  const crouchEnd = await position(page);
  await page.keyboard.up('w');
  const crouchDist = distance(crouchStart, crouchEnd);
  const crouchTs = crouch.speed / (1.07 / (20 / 24));
  assert(crouch.anim === 'CrouchWalk' && crouch.speed > 1.2 && crouch.speed < 1.5, 'marcha agachada a ~1,35 m/s');
  assert(Math.abs(crouch.timeScale - crouchTs) < 0.02, 'timeScale agachado acompanha a velocidade real');
  assert(Math.abs((crouch.steps - crouch0.steps) - crouchDist / 0.536) <= 1, 'passos agachados sincronizados');
  await page.keyboard.press('x');
  await step(page, 2);
  crouch = await state();
  assert(!crouch.crouched && crouch.anim === 'Idle', 'X volta a pôr de pé');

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
  await step(page, 60);
  const landed = await state();
  assert(landed.grounded && landed.jumpHeight === 0 && landed.anim === 'Idle', 'salto aterra e volta a Idle');

  // Saltar a partir de agachado levanta o personagem e X é ignorado no ar.
  await page.keyboard.press('x');
  await step(page, 1);
  await page.keyboard.press('Space');
  await step(page, 1);
  const fromCrouch = await state();
  assert(!fromCrouch.crouched && !fromCrouch.grounded && fromCrouch.anim === 'Jump', 'saltar cancela o agachamento');
  await page.keyboard.press('x');
  await step(page, 1);
  const midair = await state();
  assert(!midair.crouched && !midair.grounded, 'X é ignorado durante o salto');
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

  // Celeiro: a passagem para o silo é uma cobertura própria.
  await move(-28.15, -25.6);
  let barn = await building('farm_barn');
  assert(!barn.inside && roof(barn, 'roof_silo_connector_roof')?.hidden && !roof(barn, 'roof_barn_cupola_base')?.hidden,
    'celeiro: passagem do silo oculta-se sozinha sem esconder o telhado principal');

  // Posto: pala exterior e interior do quiosque são independentes.
  await move(-15, 7.85);
  let gas = await building('gas_station');
  assert(!gas.inside && roof(gas, 'roof_gas_canopy')?.hidden && !roof(gas, 'roof_gas_kiosk')?.hidden,
    'posto: pala oculta debaixo dela sem esconder o telhado do quiosque');
  assert(JSON.stringify(gas.walls) === JSON.stringify(byLabel(baseline, 'gas_station').walls),
    'posto: paredes do quiosque mantêm-se opacas debaixo da pala');
  assert(gas.furniture.every(visible => !visible), 'posto: mobiliário não aparece debaixo da pala');
  await move(-15, 3.2);
  gas = await building('gas_station');
  assert(!roof(gas, 'roof_gas_canopy')?.hidden, 'posto: pala restaurada fora da pegada');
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
  await move(13, 9.5);
  train = await building('train_station');
  assert(!roof(train, 'roof_station_canopy')?.hidden && !roof(train, 'roof_station')?.hidden,
    'estação: pala e edifício principal restaurados fora da pala');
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

const browser = await chromium.launch({ executablePath: findChromium() });
try {
  await movement(browser);
  await motionCheck(browser);
  await cutawayCheck(browser);
  console.log('VERIFICAÇÃO OK');
} finally {
  await browser.close();
}
