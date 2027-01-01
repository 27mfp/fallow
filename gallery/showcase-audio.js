import { audio } from './showcase-bundle.js';

const groups = {
  'Footsteps': {
    Grass: () => audio.playFootstep('grass'),
    Asphalt: () => audio.playFootstep('asphalt'),
    Wood: () => audio.playFootstep('wood'),
    Dirt: () => audio.playFootstep('dirt'),
  },
  'Melee': {
    'Light swing': () => audio.playMeleeSwing(),
    'Heavy swing': () => audio.playMeleeSwing(true),
    Hit: () => audio.playMeleeHit(),
    'Dull hit': () => audio.playMeleeHit(false),
  },
  'Firearms': {
    Pistol: () => audio.playGunshot('pistol'),
    Rifle: () => audio.playGunshot('rifle'),
    Shotgun: () => audio.playGunshot('shotgun'),
    'Dry fire': () => audio.playDryFire(),
    Reload: () => audio.playReload(),
  },
  'Zombies and player': {
    'Zombie A': () => audio.playZombieGroan('a'),
    'Zombie B': () => audio.playZombieGroan('b'),
    'Zombie C': () => audio.playZombieGroan('c'),
    Boss: () => audio.playZombieGroan('boss'),
    Hurt: () => audio.playPlayerHurt(),
  },
  'Inventory': {
    Pickup: () => audio.playPickup(),
    Metal: () => audio.playPickup('metal'),
    Cloth: () => audio.playPickup('cloth'),
    Paper: () => audio.playPickup('paper'),
  },
  'Progress and interface': {
    'Craft complete': () => audio.playCraftSuccess(),
    'Level up': () => audio.playSkillLevelUp(),
    'Menu click': () => audio.playUiClick(),
    Error: () => audio.playError(),
    'Train horn': () => audio.playTrainHorn(),
  },
};

export function mount(panel) {
  panel.innerHTML = `
    <div class="section-title"><h2>Game audio</h2><p>Ambience and sound effects for the game</p></div>
    <div class="surface audio-controls">
      <label class="range-control"><span>Master volume <output id="volume-value">80%</output></span>
        <input id="volume" type="range" min="0" max="100" value="80">
      </label>
      <label class="range-control"><span>Rain <output id="audio-rain-value">0%</output></span>
        <input id="audio-rain" type="range" min="0" max="100" value="0">
      </label>
      <label class="toggle"><input id="mute" type="checkbox"> Mute</label>
      <label class="toggle"><input id="audio-night" type="checkbox"> Night</label>
    </div>
    <h3>Sound effects</h3>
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
          ? `${label} · Sound muted` : `Sound selected · ${label}`;
      });
      buttons.append(button);
    }
    group.append(title, buttons);
    grid.append(group);
  }
}
