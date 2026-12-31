import {
  BACKGROUNDS, POSITIVE_TRAITS, NEGATIVE_TRAITS, SKILL_IDS, SKILL_NAMES, createSkillsState,
  getAttributes, getSkillXpBonusPercent, gainSkillXp, xpToNextLevel,
  RECIPES, STATION_NAMES, getRecipesForStation,
} from './showcase-bundle.js';

const number = new Intl.NumberFormat('pt-PT', { maximumFractionDigits: 2 });
const itemNames = {
  alcohol_bottle: 'Garrafa de álcool', backpack: 'Mochila', barrel: 'Barril',
  cloth_rags: 'Trapos', duct_tape: 'Fita adesiva', drug_plant: 'Ervas',
  food_can: 'Conserva', fuel_can: 'Jerricã', gpu: 'Placa gráfica', gunpowder: 'Pólvora',
  hammer: 'Martelo', laptop: 'Portátil', nails_box: 'Caixa de pregos', scrap_parts: 'Sucata',
  seeds_pack: 'Pacote de sementes', steel_pipe: 'Tubo de aço', water_bottle: 'Garrafa de água',
  wire_spool: 'Bobina de arame', wood_planks: 'Tábuas', wrench: 'Chave inglesa',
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
    Ingredientes: recipe.ingredients.map(quantity).join(', '),
    Ferramentas: recipe.tools?.map(itemName).join(', ') || 'Nenhuma',
    Competência: `${SKILL_NAMES[recipe.skill]} · nível ${recipe.minSkillLevel}`,
    Produto: quantity(recipe.output),
  };
  if (recipe.blueprintRequired) requirements.Esquema = 'Obrigatório';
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
        <div class="card-title"><h3>Receitas <span id="recipe-count" class="count"></span></h3>
          <div><label for="station">Estação</label> <select id="station"></select></div>
        </div>
        <div class="recipes-grid"></div>
      </section>
      <section class="surface simulator">
        <h3>Simulador de personagem</h3>
        <div class="stack"><label for="background">Background</label><select id="background"></select></div>
        <div class="trait-selects">
          <div class="stack"><label for="trait-first">Traço positivo 1</label><select id="trait-first"></select></div>
          <div class="stack"><label for="trait-second">Traço positivo 2</label><select id="trait-second"></select></div>
          <div class="stack"><label for="trait-negative">Traço negativo</label><select id="trait-negative"></select></div>
        </div>
        <p id="trait-effects" class="hint"></p>
        <dl class="attributes" aria-label="Atributos"></dl>
        <form class="xp-form">
          <div class="stack"><label for="xp-skill">Competência</label><select id="xp-skill"></select></div>
          <label class="stack">XP <input id="xp-amount" type="number" value="50" min="1" step="1" required></label>
          <button type="submit">Adicionar XP</button>
        </form>
        <p class="feedback" role="status"></p>
        <ul class="skills-list" aria-label="Competências"></ul>
      </section>
    </div>`;

  const station = panel.querySelector('#station');
  const recipeGrid = panel.querySelector('.recipes-grid');
  function filterRecipes() {
    const recipes = station.value ? getRecipesForStation(station.value) : RECIPES;
    panel.querySelector('#recipe-count').textContent = `${recipes.length} / ${RECIPES.length}`;
    recipeGrid.replaceChildren(...recipes.map(recipeCard));
  }
  fillOptions(station, [['', 'Todas'], ...Object.entries(STATION_NAMES)]);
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
      row.querySelector('strong').textContent = `Nível ${level}`;
      const progress = next ? `${number.format(xp)} / ${next} XP` : 'Nível máximo';
      row.querySelector('small').textContent = bonus ? `${progress} · +${bonus}%` : progress;
      return row;
    }));
  }

  for (const select of [background, first, second, negative]) {
    select.addEventListener('change', () => {
      setPositives(first.value, second.value);
      state = createSkillsState(background.value, [first.value, second.value, negative.value]);
      feedback.textContent = 'Progressão reiniciada com a nova configuração.';
      renderSkills();
    });
  }
  panel.querySelector('.xp-form').addEventListener('submit', event => {
    event.preventDefault();
    const id = xpSkill.value;
    const { level } = state.skills[id];
    if (xpToNextLevel(level) === 0) {
      feedback.textContent = `${SKILL_NAMES[id]} já está no nível máximo.`;
      return;
    }
    const events = gainSkillXp(state, id, xpAmount.valueAsNumber);
    const bonus = getSkillXpBonusPercent(state, id);
    const xp = xpAmount.valueAsNumber * (1 + bonus / 100);
    const milestones = events.filter(entry => entry.type === 'milestone')
      .map(({ milestone }) => `Nível ${milestone.level}. ${milestone.description}`);
    const current = state.skills[id].level;
    feedback.textContent = [
      `+${number.format(xp)} XP em ${SKILL_NAMES[id]}.`,
      ...(current > level ? [`Nível ${current} atingido.`] : []),
      ...milestones,
    ].join(' ');
    renderSkills();
  });
  renderSkills();
}
