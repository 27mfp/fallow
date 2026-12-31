const tabs = [...document.querySelectorAll('[role="tab"]')];
const loaders = {
  'panel-lab': () => import('./showcase-lab.js'),
  'panel-audio': () => import('./showcase-audio.js'),
  'panel-maps': () => import('./showcase-maps.js'),
  'panel-crafting': () => import('./showcase-crafting.js'),
};
const panels = new Map();

async function selectTab(selected) {
  for (const tab of tabs) {
    const active = tab === selected;
    tab.setAttribute('aria-selected', active);
    tab.tabIndex = active ? 0 : -1;
    const id = tab.getAttribute('aria-controls');
    document.getElementById(id).hidden = !active;
    panels.get(id)?.setVisible?.(active);
  }

  const id = selected.getAttribute('aria-controls');
  const load = loaders[id];
  if (!load || panels.has(id)) return;
  const panel = document.getElementById(id);
  panels.set(id, {});
  panel.textContent = 'A carregar…';
  try {
    const { mount } = await load();
    const view = mount(panel);
    panels.set(id, view);
    view?.setVisible?.(!panel.hidden);
  } catch (error) {
    console.error(error);
    panels.delete(id);
    panel.textContent = 'Não foi possível carregar este separador. Seleciona-o para tentar novamente.';
  }
}

for (const tab of tabs) {
  tab.addEventListener('click', () => void selectTab(tab));
  tab.addEventListener('keydown', event => {
    const index = tabs.indexOf(tab);
    const targets = {
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    };
    if (!Object.hasOwn(targets, event.key)) return;
    event.preventDefault();
    const next = tabs[targets[event.key]];
    next.focus();
    void selectTab(next);
  });
}
