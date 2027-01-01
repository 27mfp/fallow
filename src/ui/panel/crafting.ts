import { button, el, get, image, replaceContents, setPressed } from '../../dom';
import { ITEMS, isItemId } from '../../items';
import { STATION_NAMES, type CraftRecipe, type StationKind } from '../../recipes';
import { SKILL_NAMES } from '../../skills';
import { icon } from '../icons/ui-glyphs';
import type { PanelRenderContext } from './context';
import { STATION_ICONS, SKILL_ICONS } from './types';

export function renderCrafting(ctx: PanelRenderContext) {
  const { state } = ctx;
  const near = (station: StationKind) => station !== 'hand' && state.nearby.some(point => point.kind === station);
  replaceContents(get('station-filters'), (Object.keys(STATION_NAMES) as StationKind[]).map(station => {
    const filter = button('', () => ctx.selectStation(station), `filter-${station}`);
    filter.append(icon(STATION_ICONS[station]), el('span', STATION_NAMES[station]));
    filter.classList.toggle('near', near(station));
    if (near(station)) filter.setAttribute('aria-label', `${STATION_NAMES[station]}, ao alcance`);
    setPressed(filter, station === state.station);
    return filter;
  }));
  const reachable = state.station === 'hand' || near(state.station);
  const reachableRecipe = (recipe: CraftRecipe) => reachable
    || (!!recipe.upgradeTarget && state.nearby.some(point => point.kind === recipe.upgradeTarget!.station));
  const recipes = ctx.crafting.recipes(state.station);
  const rows: HTMLElement[] = recipes.map(recipe => recipeCard(ctx, recipe, reachableRecipe(recipe)));
  if (!reachable && !recipes.some(reachableRecipe)) {
    rows.unshift(el('p', `Aproxima-te da estação para fabricar: ${STATION_NAMES[state.station]}.`, 'station-note'));
  }
  replaceContents(get('recipe-list'), rows);
}

function recipeCard(ctx: PanelRenderContext, recipe: CraftRecipe, reachable: boolean) {
  const { check, reason } = ctx.crafting.check(recipe, ctx.state.nearby);
  const card = el('article', '', 'recipe');
  const { itemId, qty } = recipe.output;
  const product = el('div', '', 'tile product');
  product.append(image(ctx.icon(itemId)));
  if (qty > 1) product.append(el('span', `×${qty}`, 'quantity'));
  if (recipe.upgradeTarget) product.append(icon('craft', 'badge'));
  ctx.slots.mark(product, { tip: { title: recipe.name, body: recipe.description, meta: recipe.upgradeTarget ? 'Melhoria de estação' : 'Produto' } });

  const list = el('ul', '', 'requirements');
  const requirement = (label: string, ready: boolean, content: (Element | string)[], tip: string) => {
    const chip = el('li', '', ready ? 'ready' : 'missing');
    chip.append(...content);
    chip.setAttribute('aria-label', `${label}, ${ready ? 'disponível' : 'em falta'}`);
    ctx.slots.mark(chip, { tip: { title: label, meta: tip } });
    list.append(chip);
  };
  const itemName = (id: string) => isItemId(id) ? ITEMS[id].name : id;
  for (const { itemId, qty } of recipe.ingredients) {
    const missing = check.missingIngredients.find(entry => entry.itemId === itemId)?.qty ?? 0;
    requirement(itemName(itemId), !missing, [image(ctx.icon(itemId)), `${qty - missing}/${qty}`], `Ingrediente · tens ${qty - missing} de ${qty}`);
  }
  for (const tool of recipe.tools ?? []) {
    const ready = !check.missingTools.includes(tool);
    requirement(itemName(tool), ready, [image(ctx.icon(tool)), icon(ready ? 'use' : 'close')], 'Ferramenta · não é consumida');
  }
  const { level } = ctx.crafting.skills.skills[recipe.skill];
  requirement(SKILL_NAMES[recipe.skill], !check.missingSkill,
    [icon(SKILL_ICONS[recipe.skill]), `${level}/${recipe.minSkillLevel}`], `Skill · nível ${level}, pede ${recipe.minSkillLevel}`);
  if (recipe.blueprintRequired) {
    requirement('Projeto técnico', !check.missingBlueprint, [image(ctx.icon('blueprint')), icon(check.missingBlueprint ? 'close' : 'use')], 'Projeto necessário');
  }

  const body = el('div', '', 'recipe-body');
  body.append(el('h3', recipe.name), list);
  if (reachable && reason) body.append(el('p', reason, 'recipe-note'));
  const craft = button('Fabricar', () => ctx.actions.craft(recipe.id), recipe.id, !check.ok || !!reason);
  craft.setAttribute('aria-label', `Fabricar · ${recipe.name}`);
  card.append(product, body, craft);
  return card;
}
