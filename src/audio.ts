type Ambience = { rainIntensity: number; isNight: boolean };
type Noise = 'white' | 'brown';

const unit = (value: number) => Number.isFinite(value) ? Math.max(0, Math.min(1, value)) : 0;
const variation = () => 0.93 + Math.random() * 0.14;

function noiseBuffers(ctx: AudioContext) {
  const white = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate);
  const brown = ctx.createBuffer(1, white.length, ctx.sampleRate);
  const w = white.getChannelData(0);
  const b = brown.getChannelData(0);
  let last = 0;
  for (let i = 0; i < w.length; i++) {
    w[i] = Math.random() * 2 - 1;
    last = last * 0.98 + w[i] * 0.12;
    b[i] = last;
  }
  return { white, brown };
}

/** Cadeia de mistura e fontes partilhadas durante a vida do contexto. */
class Mixer {
  readonly master: GainNode;
  readonly bus: BiquadFilterNode;
  private readonly buffers: Record<Noise, AudioBuffer>;
  private readonly wind: GainNode;
  private readonly rain: GainNode;

  constructor(readonly ctx: AudioContext) {
    this.buffers = noiseBuffers(ctx);
    this.bus = ctx.createBiquadFilter();
    this.bus.type = 'lowpass';
    this.bus.frequency.value = 18000;
    this.master = ctx.createGain();
    const compressor = ctx.createDynamicsCompressor();
    compressor.threshold.value = -15;
    compressor.knee.value = 12;
    compressor.ratio.value = 16;
    compressor.attack.value = 0.002;
    compressor.release.value = 0.18;
    // Arredonda também os picos que passam durante o ataque do compressor.
    const limiter = ctx.createWaveShaper();
    limiter.curve = Float32Array.from({ length: 1025 }, (_, i) => Math.tanh(i / 512 - 1));
    this.bus.connect(compressor).connect(limiter).connect(this.master).connect(ctx.destination);
    this.wind = this.layer('brown', 340);
    this.rain = this.layer('white', 3800);
  }

  private source(color: Noise, hz: number) {
    const source = this.ctx.createBufferSource();
    source.buffer = this.buffers[color];
    const filter = this.ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.value = hz;
    source.connect(filter);
    return { source, filter };
  }

  private layer(color: Noise, hz: number) {
    const { source, filter } = this.source(color, hz);
    const level = this.ctx.createGain();
    level.gain.value = 0;
    filter.connect(level).connect(this.bus);
    source.loop = true;
    source.start();
    return level;
  }

  ambience({ rainIntensity, isNight }: Ambience) {
    const now = this.ctx.currentTime;
    this.wind.gain.setTargetAtTime(isNight ? 0.13 : 0.045, now, 0.8);
    this.rain.gain.setTargetAtTime(rainIntensity * 0.15, now, 0.4);
  }

  private envelope(start: number, duration: number, peak: number, attack: number, hold = 0) {
    const level = this.ctx.createGain();
    level.gain.setValueAtTime(0, start);
    level.gain.linearRampToValueAtTime(peak, start + attack);
    level.gain.setValueAtTime(peak, start + attack + hold);
    level.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    level.connect(this.bus);
    return level;
  }

  noise(hz: number, duration: number, peak: number, delay = 0, color: Noise = 'white',
        endHz = hz, attack = 0.002) {
    const start = this.ctx.currentTime + delay;
    const pitch = variation();
    const { source, filter } = this.source(color, hz * pitch);
    filter.frequency.setValueAtTime(hz * pitch, start);
    filter.frequency.exponentialRampToValueAtTime(endHz * pitch, start + duration);
    filter.connect(this.envelope(start, duration, peak, attack));
    source.start(start, Math.random() * (this.buffers[color].duration - duration));
    source.stop(start + duration);
  }

  tone(hz: number, duration: number, peak: number, delay = 0, endHz = hz,
       type: OscillatorType = 'sine', attack = 0.002, hold = 0) {
    const start = this.ctx.currentTime + delay;
    const osc = this.ctx.createOscillator();
    osc.type = type;
    osc.frequency.setValueAtTime(hz, start);
    osc.frequency.exponentialRampToValueAtTime(endHz, start + duration);
    osc.connect(this.envelope(start, duration, peak, attack, hold));
    osc.start(start);
    osc.stop(start + duration);
  }

  groan(hz: number, duration: number) {
    const start = this.ctx.currentTime;
    const voice = this.ctx.createOscillator();
    voice.type = 'sawtooth';
    voice.frequency.setValueAtTime(hz, start);
    voice.frequency.exponentialRampToValueAtTime(hz * 0.61, start + duration);
    const lfo = this.ctx.createOscillator();
    lfo.frequency.value = 4 + hz / 30;
    const depth = this.ctx.createGain();
    depth.gain.value = hz * 0.085;
    lfo.connect(depth).connect(voice.frequency);
    const level = this.envelope(start, duration, 0.34, 0.09, duration * 0.34);
    for (const ratio of [4, 9]) {
      const formant = this.ctx.createBiquadFilter();
      formant.type = 'bandpass';
      formant.Q.value = 3;
      formant.frequency.value = hz * ratio;
      voice.connect(formant).connect(level);
    }
    for (const osc of [voice, lfo]) {
      osc.start(start);
      osc.stop(start + duration);
    }
    this.noise(hz * 5, duration, 0.12, 0, 'brown', hz * 2, 0.1);
  }
}

/** Áudio procedural. Os efeitos pedidos antes do desbloqueio são descartados. */
export class SoundEngine {
  private mixer?: Mixer;
  private volume = 0.8;
  private muted = false;
  private weather?: Ambience;

  /** Chamar num gesto do utilizador. Pode repetir-se se o navegador suspender o áudio. */
  async unlock(): Promise<void> {
    let ctx = this.mixer?.ctx;
    try {
      if (!ctx || ctx.state === 'closed') {
        if (typeof AudioContext === 'undefined') return;
        ctx = new AudioContext();
        this.mixer = new Mixer(ctx);
        this.mixer.master.gain.value = this.muted ? 0 : this.volume;
        if (this.weather) this.mixer.ambience(this.weather);
      }
      if (ctx.state !== 'running') await ctx.resume();
    } catch {
      // O navegador pode recusar a criação ou exigir outro gesto para retomar.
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

  /** Volume entre 0 e 1, independente do silêncio temporário. */
  setMasterVolume(v: number) {
    this.volume = unit(v);
    this.updateVolume();
  }

  setMuted(muted: boolean) {
    this.muted = muted;
    this.updateVolume();
  }

  isMuted() { return this.muted; }

  /** Intensidade da chuva entre 0 e 1. Aceita atualizações antes de unlock(). */
  setAmbience({ rainIntensity, isNight }: Ambience) {
    const rain = unit(rainIntensity);
    if (this.weather?.rainIntensity === rain && this.weather.isNight === isNight) return;
    this.weather = { rainIntensity: rain, isNight };
    this.mixer?.ambience(this.weather);
  }

  playFootstep(surface: 'grass' | 'asphalt' | 'wood' | 'dirt' = 'dirt') {
    const m = this.active;
    if (!m) return;
    const hz = { grass: 3300, asphalt: 1800, wood: 560, dirt: 960 }[surface];
    m.noise(hz, 0.14, 0.24, 0, 'white', hz * 0.55);
    m.tone((surface === 'wood' ? 190 : 105) * variation(), 0.11, 0.09, 0, 60);
  }

  playMeleeSwing(heavy = false) {
    this.active?.noise(heavy ? 850 : 1800, heavy ? 0.36 : 0.22, 0.42, 0, 'white', 240, 0.06);
  }

  playMeleeHit(flesh = true) {
    const m = this.active;
    m?.noise(flesh ? 540 : 1250, 0.19, 0.66, 0, 'brown');
    m?.noise(flesh ? 1800 : 4200, 0.055, 0.38);
    m?.tone(155 * variation(), 0.15, 0.26, 0, 48);
  }

  playGunshot(kind: 'pistol' | 'rifle' | 'shotgun') {
    const m = this.active;
    if (!m) return;
    const [crack, bass, tail] = {
      pistol: [3300, 155, 0.32], rifle: [4600, 135, 0.54], shotgun: [2100, 105, 0.82],
    }[kind];
    m.noise(crack, 0.1, 1.05);
    m.noise(1200, tail, 0.95, 0.008, 'brown', 160);
    m.tone(bass * variation(), 0.24, 0.62, 0, 38);
    if (kind === 'shotgun') m.noise(1800, 0.3, 0.79, 0.025, 'white', 440);
    if (kind === 'rifle') m.tone(1850 * variation(), 0.17, 0.14, 0.016, 1150, 'triangle');
  }

  playDryFire() {
    this.active?.noise(3900, 0.05, 0.26);
    this.active?.tone(1450 * variation(), 0.045, 0.09);
  }

  playReload() {
    const m = this.active;
    if (!m) return;
    for (const delay of [0, 0.23, 0.37]) {
      m.noise(2400, 0.09, 0.31, delay);
      m.tone(920 * variation(), 0.065, 0.1, delay, 420, 'triangle');
    }
    m.noise(580, 0.22, 0.23, 0.04, 'white', 2100, 0.07);
  }

  playZombieGroan(variant: 'a' | 'b' | 'c' | 'boss' = 'a') {
    const m = this.active;
    if (!m) return;
    const [hz, duration] = { a: [92, 1.3], b: [75, 1.6], c: [145, 0.68], boss: [52, 2.4] }[variant];
    m.groan(hz * variation(), duration * variation());
    if (variant === 'boss') m.tone(62, 2, 0.18, 0.1, 34, 'triangle', 0.18);
  }

  playPlayerHurt() {
    const m = this.active;
    if (!m) return;
    m.tone(135, 0.42, 0.49, 0, 36);
    m.noise(370, 0.28, 0.65, 0, 'brown');
    const now = m.ctx.currentTime;
    const cutoff = m.bus.frequency;
    cutoff.cancelScheduledValues(now);
    cutoff.setTargetAtTime(620, now, 0.016);
    cutoff.setTargetAtTime(18000, now + 0.18, 0.14);
  }

  playPickup(category: 'metal' | 'cloth' | 'paper' | 'default' = 'default') {
    const m = this.active;
    if (!m) return;
    const hz = { metal: 3800, cloth: 760, paper: 5100, default: 1800 }[category];
    m.noise(hz, 0.16, 0.21, 0, 'white', hz * 1.3, 0.025);
    if (category === 'metal') m.tone(2150 * variation(), 0.24, 0.085);
    if (category === 'paper') m.noise(3200, 0.08, 0.14, 0.065);
    if (category === 'default') m.tone(390, 0.12, 0.09, 0, 720);
  }

  playCraftSuccess() {
    this.active?.noise(690, 0.16, 0.55, 0, 'brown');
    this.active?.tone(1250, 0.28, 0.13, 0, 1190, 'triangle');
    this.active?.noise(3200, 0.08, 0.24, 0.14);
  }

  playSkillLevelUp() {
    const m = this.active;
    if (!m) return;
    for (const hz of [146.83, 174.61, 220]) m.tone(hz, 1.45, 0.085, 0, hz, 'triangle', 0.08);
  }

  playUiClick() { this.active?.tone(740, 0.055, 0.065, 0, 520); }
  playError() { this.active?.tone(205, 0.21, 0.1, 0, 105, 'triangle'); }

  /** Aviso de abertura da janela de embarque, com dois ecos distantes. */
  playTrainHorn() {
    const m = this.active;
    if (!m) return;
    for (const hz of [110, 132, 165]) {
      for (let i = 0; i < 3; i++) {
        m.tone(hz, 2.6, 0.12 * 0.35 ** i, i * 0.46, hz * 0.98, 'triangle', 0.18, 1.1);
      }
    }
  }

  /** Liberta as fontes e o contexto. Um novo gesto pode reativar o motor. */
  dispose() {
    const ctx = this.mixer?.ctx;
    this.mixer = undefined;
    if (ctx && ctx.state !== 'closed') void ctx.close().catch(() => {});
  }
}

export const audio = new SoundEngine();
