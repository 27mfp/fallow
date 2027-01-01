import {
  BACKGROUNDS, POSITIVE_TRAITS, NEGATIVE_TRAITS, SKILL_IDS, SKILL_NAMES, createSkillsState,
  getAttributes, getSkillXpBonusPercent, gainSkillXp, xpToNextLevel,
  RECIPES, STATION_NAMES, getRecipesForStation,
} from './showcase-bundle.js';

const number = new Intl.NumberFormat('pt-PT', { maximumFractionDigits: 2 });
const itemNames = {
  alcohol_bottle: 'Alcohol bottle', backpack: 'Backpack', barrel: 'Barrel',
  cloth_rags: 'Cloth rags', duct_tape: 'Duct tape', drug_plant: 'Herbs',
  food_can: 'Canned food', fuel_can: 'Fuel can', gpu: 'Graphics card', gunpowder: 'Gunpowder',
  hammer: 'Hammer', laptop: 'Laptop', nails_box: 'Box of nails', scrap_parts: 'Scrap parts',
  seeds_pack: 'Seed packet', steel_pipe: 'Steel pipe', water_bottle: 'Water bottle',
  wire_spool: 'Wire spool', wood_planks: 'Wood planks', wrench: 'Wrench',
};
const products = new Map(RECIPES.filter(recipe => recipe.id === recipe.output.itemId)
  .map(recipe => [recipe.id, recipe.name]));
const itemName = id => itemNames[id] ?? products.get(id) ?? id;
const quantity = ({ qty, itemId }) => `${qty} × ${itemName(itemId)}`;

function fillOptions(select, entries) {
  select.replaceChildren(...entries.map(([value, name]) => new Option(name, value)));
}

function recipeCard(recipe) {
  const card = document.createElement('article');
  card.className = 'surface recipe';
  card.innerHTML = '<div class="recipe-meta"></div><h4></h4><p></p><dl></dl>';
  card.querySelector('.recipe-meta').textContent = `${STATION_NAMES[recipe.station]} · ${recipe.craftTimeSec} s · +${recipe.xpReward} XP`;
  card.querySelector('h4').textContent = recipe.name;
  card.querySelector('p').textContent = recipe.description;
  const requirements = {
    Ingredients: recipe.ingredients.map(quantity).join(', '),
    Tools: recipe.tools?.map(itemName).join(', ') || 'None',
    Skill: `${SKILL_NAMES[recipe.skill]} · level ${recipe.minSkillLevel}`,
    Product: quantity(recipe.output),
  };
  if (recipe.blueprintRequired) requirements.Blueprint = 'Required';
  const list = card.querySelector('dl');
  for (const [label, value] of Object.entries(requirements)) {
    const term = document.createElement('dt');
    const definition = document.createElement('dd');
    term.textContent = label;
    definition.textContent = value;
    list.append(term, definition);
  }
  return card;
}

export function mount(panel) {
  panel.innerHTML = `
    <div class="section-title"><h2>Crafting &amp; Skills</h2></div>
    <div class="crafting-columns">
      <section class="recipes-section">
        <div class="card-title"><h3>Recipes <span id="recipe-count" class="count"></span></h3>
          <div><label for="station">Station</label> <select id="station"></select></div>
        </div>
        <div class="recipes-grid"></div>
      </section>
      <section class="surface simulator">
        <h3>Character Simulator</h3>
        <div class="stack"><label for="background">Background</label><select id="background"></select></div>
        <div class="trait-selects">
          <div class="stack"><label for="trait-first">Positive trait 1</label><select id="trait-first"></select></div>
          <div class="stack"><label for="trait-second">Positive trait 2</label><select id="trait-second"></select></div>
          <div class="stack"><label for="trait-negative">Negative trait</label><select id="trait-negative"></select></div>
        </div>
        <p id="trait-effects" class="hint"></p>
        <dl class="attributes" aria-label="Attributes"></dl>
        <form class="xp-form">
          <div class="stack"><label for="xp-skill">Skill</label><select id="xp-skill"></select></div>
          <label class="stack">XP <input id="xp-amount" type="number" value="50" min="1" step="1" required></label>
          <button type="submit">Add XP</button>
        </form>
        <p class="feedback" role="status"></p>
        <ul class="skills-list" aria-label="Skills"></ul>
      </section>
    </div>`;

  const station = panel.querySelector('#station');
  const recipeGrid = panel.querySelector('.recipes-grid');
  function filterRecipes() {
    const recipes = station.value ? getRecipesForStation(station.value) : RECIPES;
    panel.querySelector('#recipe-count').textContent = `${recipes.length} / ${RECIPES.length}`;
    recipeGrid.replaceChildren(...recipes.map(recipeCard));
  }
  fillOptions(station, [['', 'All'], ...Object.entries(STATION_NAMES)]);
  station.addEventListener('change', filterRecipes);
  filterRecipes();

  const background = panel.querySelector('#background');
  const first = panel.querySelector('#trait-first');
  const second = panel.querySelector('#trait-second');
  const negative = panel.querySelector('#trait-negative');
  const xpSkill = panel.querySelector('#xp-skill');
  const xpAmount = panel.querySelector('#xp-amount');
  const attributeList = panel.querySelector('.attributes');
  const skillList = panel.querySelector('.skills-list');
  const feedback = panel.querySelector('[role="status"]');
  let state = createSkillsState();

  const entryNames = object => Object.entries(object).map(([id, entry]) => [id, entry.name]);
  fillOptions(background, entryNames(BACKGROUNDS));
  fillOptions(negative, entryNames(NEGATIVE_TRAITS));
  fillOptions(xpSkill, SKILL_IDS.map(id => [id, SKILL_NAMES[id]]));
  background.value = state.background;
  negative.value = state.traits[2];
  const positives = entryNames(POSITIVE_TRAITS);
  function setPositives(firstId, secondId) {
    fillOptions(first, positives.filter(([id]) => id !== secondId));
    fillOptions(second, positives.filter(([id]) => id !== firstId));
    first.value = firstId;
    second.value = secondId;
  }
  setPositives(...state.traits);

  function renderSkills() {
    panel.querySelector('#trait-effects').textContent = [
      POSITIVE_TRAITS[first.value].description,
      POSITIVE_TRAITS[second.value].description,
      NEGATIVE_TRAITS[negative.value].description,
    ].join(' ');
    attributeList.replaceChildren(...Object.entries(getAttributes(state)).map(([id, value]) => {
      const row = document.createElement('div');
      row.innerHTML = '<dt></dt><dd></dd>';
      row.querySelector('dt').textContent = id;
      row.querySelector('dd').textContent = number.format(value);
      return row;
    }));
    skillList.replaceChildren(...SKILL_IDS.map(id => {
      const { level, xp } = state.skills[id];
      const next = xpToNextLevel(level);
      const bonus = getSkillXpBonusPercent(state, id);
      const row = document.createElement('li');
      row.innerHTML = '<span></span><strong></strong><small></small>';
      row.querySelector('span').textContent = SKILL_NAMES[id];
      row.querySelector('strong').textContent = `Level ${level}`;
      const progress = next ? `${number.format(xp)} / ${next} XP` : 'Max level';
      row.querySelector('small').textContent = bonus ? `${progress} · +${bonus}%` : progress;
      return row;
    }));
  }

  for (const select of [background, first, second, negative]) {
    select.addEventListener('change', () => {
      setPositives(first.value, second.value);
      state = createSkillsState(background.value, [first.value, second.value, negative.value]);
      feedback.textContent = 'Progress reset with the new setup.';
      renderSkills();
    });
  }
  panel.querySelector('.xp-form').addEventListener('submit', event => {
    event.preventDefault();
    const id = xpSkill.value;
    const { level } = state.skills[id];
    if (xpToNextLevel(level) === 0) {
      feedback.textContent = `${SKILL_NAMES[id]} is already at max level.`;
      return;
    }
    const events = gainSkillXp(state, id, xpAmount.valueAsNumber);
    const bonus = getSkillXpBonusPercent(state, id);
    const xp = xpAmount.valueAsNumber * (1 + bonus / 100);
    const milestones = events.filter(entry => entry.type === 'milestone')
      .map(({ milestone }) => `Level ${milestone.level}. ${milestone.description}`);
    const current = state.skills[id].level;
    feedback.textContent = [
      `+${number.format(xp)} XP in ${SKILL_NAMES[id]}.`,
      ...(current > level ? [`Reached level ${current}.`] : []),
      ...milestones,
    ].join(' ');
    renderSkills();
  });
  renderSkills();
}
