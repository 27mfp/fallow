type Ambience = { rainIntensity: number; isNight: boolean };

// Vite inlines the literal URLs into the HTML. In the gallery, esbuild keeps them
// relative to the module in /gallery/, so they point to the same files.
const sampleUrls = {
  footstep_grass: new URL('../assets/audio/footstep_grass.ogg', import.meta.url).href,
  footstep_asphalt: new URL('../assets/audio/footstep_asphalt.ogg', import.meta.url).href,
  footstep_wood: new URL('../assets/audio/footstep_wood.ogg', import.meta.url).href,
  footstep_dirt: new URL('../assets/audio/footstep_dirt.ogg', import.meta.url).href,
  melee_swing: new URL('../assets/audio/melee_swing.ogg', import.meta.url).href,
  melee_hit: new URL('../assets/audio/melee_hit.ogg', import.meta.url).href,
  melee_hit_dry: new URL('../assets/audio/melee_hit_dry.ogg', import.meta.url).href,
  gun_pistol: new URL('../assets/audio/gun_pistol.ogg', import.meta.url).href,
  gun_rifle: new URL('../assets/audio/gun_rifle.ogg', import.meta.url).href,
  gun_shotgun: new URL('../assets/audio/gun_shotgun.ogg', import.meta.url).href,
  dry_fire: new URL('../assets/audio/dry_fire.ogg', import.meta.url).href,
  reload: new URL('../assets/audio/reload.ogg', import.meta.url).href,
  zombie_a: new URL('../assets/audio/zombie_a.ogg', import.meta.url).href,
  zombie_b: new URL('../assets/audio/zombie_b.ogg', import.meta.url).href,
  zombie_c: new URL('../assets/audio/zombie_c.ogg', import.meta.url).href,
  zombie_boss: new URL('../assets/audio/zombie_boss.ogg', import.meta.url).href,
  player_hurt: new URL('../assets/audio/player_hurt.ogg', import.meta.url).href,
  pickup_metal: new URL('../assets/audio/pickup_metal.ogg', import.meta.url).href,
  pickup_cloth: new URL('../assets/audio/pickup_cloth.ogg', import.meta.url).href,
  pickup_paper: new URL('../assets/audio/pickup_paper.ogg', import.meta.url).href,
  pickup_default: new URL('../assets/audio/pickup_default.ogg', import.meta.url).href,
  craft_success: new URL('../assets/audio/craft_success.ogg', import.meta.url).href,
  level_up: new URL('../assets/audio/level_up.ogg', import.meta.url).href,
  ui_click: new URL('../assets/audio/ui_click.ogg', import.meta.url).href,
  ui_error: new URL('../assets/audio/ui_error.ogg', import.meta.url).href,
  train_horn: new URL('../assets/audio/train_horn.ogg', import.meta.url).href,
  ambience_rain: new URL('../assets/audio/ambience_rain.ogg', import.meta.url).href,
  ambience_night: new URL('../assets/audio/ambience_night.ogg', import.meta.url).href,
};

type Sample = keyof typeof sampleUrls;
type AmbientSample = 'ambience_rain' | 'ambience_night';

const unit = (value: number) => Number.isFinite(value) ? Math.max(0, Math.min(1, value)) : 0;
const variation = () => 0.94 + Math.random() * 0.12;

/** Mixing chain and recordings shared for the lifetime of the context. */
class Mixer {
  readonly master: GainNode;
  readonly ready: Promise<void>;
  private readonly bus: DynamicsCompressorNode;
  private readonly buffers = new Map<Sample, AudioBuffer>();
  private readonly loading = new AbortController();
  private readonly ambienceLevels: Record<AmbientSample, GainNode>;

  constructor(readonly ctx: AudioContext) {
    this.master = ctx.createGain();
    this.bus = ctx.createDynamicsCompressor();
    this.bus.threshold.value = -15;
    this.bus.knee.value = 12;
    this.bus.ratio.value = 16;
    this.bus.attack.value = 0.002;
    this.bus.release.value = 0.18;

    // Also rounds off peaks that pass through during the compressor attack.
    const limiter = ctx.createWaveShaper();
    limiter.curve = Float32Array.from({ length: 1025 }, (_, i) => Math.tanh(i / 512 - 1));
    this.bus.connect(limiter).connect(this.master).connect(ctx.destination);

    this.ambienceLevels = {
      ambience_rain: this.createAmbienceLevel(),
      ambience_night: this.createAmbienceLevel(),
    };
    this.ready = Promise.all((Object.keys(sampleUrls) as Sample[]).map(sample => this.load(sample)))
      .then(() => {});
  }

  private async load(sample: Sample) {
    const { signal } = this.loading;
    try {
      const response = await fetch(sampleUrls[sample], { signal });
      if (!response.ok) return;
      const buffer = await this.ctx.decodeAudioData(await response.arrayBuffer());
      if (signal.aborted) return;

      if (sample === 'ambience_rain' || sample === 'ambience_night') {
        const source = this.ctx.createBufferSource();
        source.buffer = buffer;
        source.loop = true;
        source.connect(this.ambienceLevels[sample]);
        source.start();
      } else {
        this.buffers.set(sample, buffer);
      }
    } catch {
      // A missing file does not stop the other effects from playing.
    }
  }

  private createAmbienceLevel() {
    const level = this.ctx.createGain();
    level.gain.value = 0;
    level.connect(this.bus);
    return level;
  }

  ambience({ rainIntensity, isNight }: Ambience) {
    const now = this.ctx.currentTime;
    this.ambienceLevels.ambience_night.gain.setTargetAtTime(isNight ? 0.26 : 0, now, 0.8);
    this.ambienceLevels.ambience_rain.gain.setTargetAtTime(rainIntensity * 0.48, now, 0.4);
  }

  play(sample: Sample, gain: number, rate = 1) {
    const buffer = this.buffers.get(sample);
    if (!buffer) return;
    const source = this.ctx.createBufferSource();
    const level = this.ctx.createGain();
    level.gain.value = gain * variation();
    source.buffer = buffer;
    source.playbackRate.value = rate * variation();
    source.connect(level).connect(this.bus);
    source.onended = () => {
      source.disconnect();
      level.disconnect();
    };
    source.start();
  }

  dispose() {
    this.loading.abort();
    if (this.ctx.state !== 'closed') void this.ctx.close().catch(() => {});
  }
}

/** Plays recordings. Effects requested before unlocking are discarded. */
export class SoundEngine {
  private mixer?: Mixer;
  private volume = 0.8;
  private muted = false;
  private weather?: Ambience;

  /** Call on a user gesture. Can be repeated if the browser suspends audio. */
  async unlock(): Promise<void> {
    if (typeof AudioContext === 'undefined' || typeof fetch === 'undefined') return;
    let ctx = this.mixer?.ctx;
    try {
      if (!ctx || ctx.state === 'closed') {
        this.mixer?.dispose();
        ctx = new AudioContext();
        this.mixer = new Mixer(ctx);
        this.mixer.master.gain.value = this.muted ? 0 : this.volume;
        if (this.weather) this.mixer.ambience(this.weather);
      }
      const ready = this.mixer?.ready;
      if (ctx.state !== 'running') await ctx.resume();
      await ready;
    } catch {
      // The browser may refuse creation or require another gesture to resume.
      if (ctx && ctx !== this.mixer?.ctx) void ctx.close().catch(() => {});
    }
  }

  private get active() {
    return !this.muted && this.volume > 0 && this.mixer?.ctx.state === 'running'
      ? this.mixer : undefined;
  }

  private updateVolume() {
    const m = this.mixer;
    if (m) m.master.gain.setTargetAtTime(this.muted ? 0 : this.volume, m.ctx.currentTime, 0.01);
  }

  /** Volume between 0 and 1, independent of temporary mute. */
  setMasterVolume(v: number) {
    this.volume = unit(v);
    this.updateVolume();
  }

  setMuted(muted: boolean) {
    this.muted = muted;
    this.updateVolume();
  }

  isMuted() { return this.muted; }

  /** Rain intensity between 0 and 1. Accepts updates before unlock(). */
  setAmbience({ rainIntensity, isNight }: Ambience) {
    const rain = unit(rainIntensity);
    if (this.weather?.rainIntensity === rain && this.weather.isNight === isNight) return;
    this.weather = { rainIntensity: rain, isNight };
    this.mixer?.ambience(this.weather);
  }

  playFootstep(surface: 'grass' | 'asphalt' | 'wood' | 'dirt' = 'dirt', gain = 0.32) {
    this.active?.play(`footstep_${surface}`, gain);
  }

  playMeleeSwing(heavy = false) {
    this.active?.play('melee_swing', heavy ? 0.67 : 0.46, heavy ? 0.78 : 1);
  }

  playMeleeHit(flesh = true) {
    this.active?.play(flesh ? 'melee_hit' : 'melee_hit_dry', 0.72);
  }

  playGunshot(kind: 'pistol' | 'rifle' | 'shotgun') {
    this.active?.play(`gun_${kind}`, 1);
  }

  playDryFire() { this.active?.play('dry_fire', 0.4); }

  playReload() { this.active?.play('reload', 0.55); }

  playZombieGroan(variant: 'a' | 'b' | 'c' | 'boss' = 'a') {
    this.active?.play(`zombie_${variant}`, variant === 'boss' ? 0.9 : 0.52);
  }

  playPlayerHurt() { this.active?.play('player_hurt', 0.66); }

  playPickup(category: 'metal' | 'cloth' | 'paper' | 'default' = 'default') {
    this.active?.play(`pickup_${category}`, 0.38);
  }

  playCraftSuccess() { this.active?.play('craft_success', 0.55); }

  playSkillLevelUp() { this.active?.play('level_up', 0.52); }

  playUiClick() { this.active?.play('ui_click', 0.25); }

  playError() { this.active?.play('ui_error', 0.36); }

  /** Boarding window opening alert. */
  playTrainHorn() { this.active?.play('train_horn', 0.8); }

  /** Releases sources and context. A new gesture can reactivate the engine. */
  dispose() {
    this.mixer?.dispose();
    this.mixer = undefined;
  }
}

export const audio = new SoundEngine();
