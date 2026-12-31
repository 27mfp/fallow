import { audio } from './showcase-bundle.js';

const groups = {
  'Passos': {
    Relva: () => audio.playFootstep('grass'),
    Asfalto: () => audio.playFootstep('asphalt'),
    Madeira: () => audio.playFootstep('wood'),
    Terra: () => audio.playFootstep('dirt'),
  },
  'Corpo a corpo': {
    'Golpe leve': () => audio.playMeleeSwing(),
    'Golpe pesado': () => audio.playMeleeSwing(true),
    Impacto: () => audio.playMeleeHit(),
    'Impacto seco': () => audio.playMeleeHit(false),
  },
  'Armas de fogo': {
    Pistola: () => audio.playGunshot('pistol'),
    Rifle: () => audio.playGunshot('rifle'),
    Caçadeira: () => audio.playGunshot('shotgun'),
    'Disparo em seco': () => audio.playDryFire(),
    Recarregar: () => audio.playReload(),
  },
  'Zombies e jogador': {
    'Zombie A': () => audio.playZombieGroan('a'),
    'Zombie B': () => audio.playZombieGroan('b'),
    'Zombie C': () => audio.playZombieGroan('c'),
    Chefe: () => audio.playZombieGroan('boss'),
    Ferimento: () => audio.playPlayerHurt(),
  },
  'Inventário': {
    Recolher: () => audio.playPickup(),
    Metal: () => audio.playPickup('metal'),
    Tecido: () => audio.playPickup('cloth'),
    Papel: () => audio.playPickup('paper'),
  },
  'Progressão e interface': {
    'Fabrico concluído': () => audio.playCraftSuccess(),
    'Subida de nível': () => audio.playSkillLevelUp(),
    'Clique de interface': () => audio.playUiClick(),
    Erro: () => audio.playError(),
    'Buzina do comboio': () => audio.playTrainHorn(),
  },
};

export function mount(panel) {
  panel.innerHTML = `
    <div class="section-title"><h2>Áudio procedural</h2><p>Ambiente e efeitos sonoros do jogo</p></div>
    <div class="surface audio-controls">
      <label class="range-control"><span>Volume mestre <output id="volume-value">80%</output></span>
        <input id="volume" type="range" min="0" max="100" value="80">
      </label>
      <label class="range-control"><span>Chuva <output id="audio-rain-value">0%</output></span>
        <input id="audio-rain" type="range" min="0" max="100" value="0">
      </label>
      <label class="toggle"><input id="mute" type="checkbox"> Mute</label>
      <label class="toggle"><input id="audio-night" type="checkbox"> Noite</label>
    </div>
    <h3>Efeitos sonoros</h3>
    <div class="sound-grid"></div>
    <p class="feedback" role="status"></p>`;

  const volume = panel.querySelector('#volume');
  const mute = panel.querySelector('#mute');
  const rain = panel.querySelector('#audio-rain');
  const night = panel.querySelector('#audio-night');
  const status = panel.querySelector('[role="status"]');
  const grid = panel.querySelector('.sound-grid');
  function setAmbience() {
    audio.setAmbience({ rainIntensity: rain.valueAsNumber / 100, isNight: night.checked });
  }

  panel.querySelector('.audio-controls').addEventListener('click', () => {
    setAmbience();
    void audio.unlock();
  });
  volume.addEventListener('input', () => {
    panel.querySelector('#volume-value').value = `${volume.value}%`;
    audio.setMasterVolume(volume.valueAsNumber / 100);
    void audio.unlock();
  });
  mute.addEventListener('change', () => audio.setMuted(mute.checked));
  rain.addEventListener('input', () => {
    panel.querySelector('#audio-rain-value').value = `${rain.value}%`;
    setAmbience();
    void audio.unlock();
  });
  night.addEventListener('change', setAmbience);

  for (const [heading, sounds] of Object.entries(groups)) {
    const group = document.createElement('section');
    group.className = 'surface';
    const title = document.createElement('h4');
    title.textContent = heading;
    const buttons = document.createElement('div');
    buttons.className = 'button-row';
    for (const [label, play] of Object.entries(sounds)) {
      const button = document.createElement('button');
      button.textContent = label;
      button.addEventListener('click', async () => {
        setAmbience();
        await audio.unlock();
        play();
        status.textContent = mute.checked || volume.valueAsNumber === 0
          ? `${label} · Som silenciado` : `Efeito selecionado · ${label}`;
      });
      buttons.append(button);
    }
    group.append(title, buttons);
    grid.append(group);
  }
}
