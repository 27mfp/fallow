import * as THREE from 'three';
import {
  CLOUD_COLOR, DAY_DANGER, LAMP_COUNT, LIGHT_FRAMES, NIGHT_DANGER, RAIN_COUNT, RAIN_HEIGHT, RAIN_WIDTH, STORM_CYCLE,
  WEATHER, clockHour, dayPhase, preserveHemi, preserveSun, wrap,
} from './environment';
import type { AtmosphereOptions, AtmosphereState, DangerModifiers, GroundPosition, PlayerVector, Weather } from './types';

export class AtmosphereController {
  private readonly scene: THREE.Scene;
  private readonly state: AtmosphereState;
  private readonly dayLengthSeconds: number;
  private readonly previousBackground: THREE.Scene['background'];
  private readonly previousFog: THREE.Scene['fog'];
  private readonly sky = new THREE.Color();
  private readonly fog = new THREE.FogExp2(0x000000);

  private sun: THREE.DirectionalLight;
  private hemi: THREE.HemisphereLight;
  private releaseSun: () => void;
  private releaseHemi: () => void;
  private readonly sunPosition = new THREE.Vector3();

  private readonly effects = new THREE.Group();
  private readonly rainPositions = new Float32Array(RAIN_COUNT * 6);
  private readonly rainAttribute = new THREE.BufferAttribute(this.rainPositions, 3).setUsage(THREE.DynamicDrawUsage);
  private readonly rainMaterial = new THREE.LineBasicMaterial({
    color: 0xb9cbd6, transparent: true, depthWrite: false, fog: false,
  });
  private readonly rain = new THREE.LineSegments(new THREE.BufferGeometry(), this.rainMaterial);

  private readonly lamps = Array.from({ length: LAMP_COUNT }, () => new THREE.PointLight(0xffbb72, 0, 13));
  private readonly nearest = new Int32Array(LAMP_COUNT);
  private readonly lampDistances = new Float64Array(LAMP_COUNT);
  private lampPosts: GroundPosition[] = [];
  private lampIntensity = 0;

  private readonly flashlight = new THREE.SpotLight(0xe4edff, 0, 15, Math.PI / 7, 0.55);
  private readonly aim = new THREE.Vector3(0, 0, -1);
  private playerX = 0;
  private playerZ = 0;
  private weatherFog: number;
  private cloud: number;
  private stormTime = 0;
  private disposed = false;

  /** As luzes fornecidas devem pertencer à cena. O controlador cria as luzes em falta. */
  constructor(scene: THREE.Scene, options: AtmosphereOptions = {}) {
    this.scene = scene;
    const { dayLengthSeconds = 480, timeOfDay = 9.5, weather = 'nublado', sun, hemi } = options;
    this.dayLengthSeconds = Number.isFinite(dayLengthSeconds) && dayLengthSeconds > 0 ? dayLengthSeconds : 480;
    const hour = clockHour(timeOfDay);
    this.state = {
      timeOfDay: hour, phase: dayPhase(hour), weather,
      rainIntensity: WEATHER[weather].rain, fogDensity: 0, flashlightEnabled: false, paused: false,
    };
    this.weatherFog = WEATHER[weather].fog;
    this.cloud = WEATHER[weather].cloud;

    this.previousBackground = scene.background;
    this.previousFog = scene.fog;
    scene.background = this.sky;
    scene.fog = this.fog;

    this.sun = sun ?? new THREE.DirectionalLight();
    this.hemi = hemi ?? new THREE.HemisphereLight();
    if (!sun) this.effects.add(this.sun);
    if (!hemi) this.effects.add(this.hemi);
    this.releaseSun = sun ? preserveSun(sun) : () => this.sun.removeFromParent();
    this.releaseHemi = hemi ? preserveHemi(hemi) : () => this.hemi.removeFromParent();

    this.rain.geometry.setAttribute('position', this.rainAttribute);
    this.rain.frustumCulled = false;
    let seed = 173;
    const random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 0x100000000;
    };
    for (let i = 0; i < this.rainPositions.length; i += 6) {
      this.rainPositions[i] = random() * RAIN_WIDTH - RAIN_WIDTH / 2;
      this.rainPositions[i + 1] = random() * RAIN_HEIGHT;
      this.rainPositions[i + 2] = random() * RAIN_WIDTH - RAIN_WIDTH / 2;
    }

    for (const light of this.lamps) light.visible = false;
    this.effects.add(this.rain, this.flashlight, this.flashlight.target, ...this.lamps);
    scene.add(this.effects);
    this.update(0, { x: 0, z: 0 }, this.aim);
  }

  attachLights(sun: THREE.DirectionalLight, hemi: THREE.HemisphereLight): void {
    if (this.disposed) return;
    if (sun !== this.sun) {
      this.releaseSun();
      this.sun = sun;
      this.releaseSun = preserveSun(sun);
    }
    if (hemi !== this.hemi) {
      this.releaseHemi();
      this.hemi = hemi;
      this.releaseHemi = preserveHemi(hemi);
    }
    this.applyLighting();
  }

  /** Avança em segundos. Em pausa, continua a acompanhar a posição e a mira. */
  update(dt: number, playerPos: PlayerVector, playerAim: PlayerVector): void {
    if (this.disposed) return;
    const elapsed = Number.isFinite(dt) && dt > 0 && !this.state.paused ? dt : 0;
    this.state.timeOfDay = clockHour(this.state.timeOfDay + (elapsed % this.dayLengthSeconds) / this.dayLengthSeconds * 24);
    this.state.phase = dayPhase(this.state.timeOfDay);

    const weather = WEATHER[this.state.weather];
    const blend = -Math.expm1(-elapsed * 0.9);
    this.state.rainIntensity = THREE.MathUtils.lerp(this.state.rainIntensity, weather.rain, blend);
    this.weatherFog = THREE.MathUtils.lerp(this.weatherFog, weather.fog, blend);
    this.cloud = THREE.MathUtils.lerp(this.cloud, weather.cloud, blend);
    if (this.state.weather === 'tempestade') {
      this.stormTime = wrap(this.stormTime + elapsed % STORM_CYCLE, STORM_CYCLE);
    }

    const moved = playerPos.x !== this.playerX || playerPos.z !== this.playerZ;
    this.playerX = playerPos.x;
    this.playerZ = playerPos.z;
    this.applyLighting();
    if (moved) this.assignLamps();
    this.updateRain(elapsed);

    const aimY = playerAim.y ?? 0;
    const length = Math.hypot(playerAim.x, aimY, playerAim.z);
    if (length > 0 && Number.isFinite(length)) {
      this.aim.set(playerAim.x / length, aimY / length, playerAim.z / length);
    }
    const y = playerPos.y ?? 0;
    this.flashlight.position.set(this.playerX, y + 1.2, this.playerZ);
    this.flashlight.target.position.set(this.playerX + this.aim.x * 6, y + this.aim.y * 6, this.playerZ + this.aim.z * 6);
  }

  getState(): AtmosphereState {
    return { ...this.state };
  }

  getLampGlow() { return this.lampIntensity / 19; }

  getDangerModifiers(): DangerModifiers {
    const hour = this.state.timeOfDay;
    return hour < 6 || hour >= 20 ? NIGHT_DANGER : DAY_DANGER;
  }

  setTimeOfDay(hour: number): void {
    if (this.disposed || !Number.isFinite(hour)) return;
    this.state.timeOfDay = clockHour(hour);
    this.state.phase = dayPhase(this.state.timeOfDay);
    this.applyLighting();
  }

  setWeather(weather: Weather): void {
    if (this.disposed || weather === this.state.weather) return;
    this.state.weather = weather;
    this.stormTime = 0;
    if (this.state.paused) {
      this.state.rainIntensity = WEATHER[weather].rain;
      this.weatherFog = WEATHER[weather].fog;
      this.cloud = WEATHER[weather].cloud;
    }
    this.applyLighting();
  }

  setFlashlight(enabled: boolean): void {
    if (this.disposed) return;
    this.state.flashlightEnabled = enabled;
    this.flashlight.intensity = enabled ? 32 : 0;
  }

  setPaused(paused: boolean): void {
    if (!this.disposed) this.state.paused = paused;
  }

  /** Substitui os postes do mapa, por exemplo após uma viagem de comboio. */
  registerLampPosts(positions: readonly GroundPosition[]): void {
    if (this.disposed) return;
    this.lampPosts = positions.map(({ x, z }) => ({ x, z }));
    this.assignLamps();
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.releaseSun();
    this.releaseHemi();
    this.effects.removeFromParent();
    this.rain.geometry.dispose();
    this.rainMaterial.dispose();
    if (this.scene.background === this.sky) this.scene.background = this.previousBackground;
    if (this.scene.fog === this.fog) this.scene.fog = this.previousFog;
  }

  private applyLighting(): void {
    const hour = this.state.timeOfDay;
    let next = 1;
    while (hour >= LIGHT_FRAMES[next].hour) next++;
    const from = LIGHT_FRAMES[next - 1];
    const to = LIGHT_FRAMES[next];
    const t = THREE.MathUtils.smoothstep(hour, from.hour, to.hour);
    const lerp = THREE.MathUtils.lerp;

    this.sky.copy(from.sky).lerp(to.sky, t).lerp(CLOUD_COLOR, this.cloud * 0.16);
    this.fog.color.copy(this.sky);
    // A câmara isométrica está a cerca de 80 unidades do jogador.
    this.fog.density = lerp(from.fog, to.fog, t) + this.weatherFog;
    this.state.fogDensity = this.fog.density;

    this.sun.color.copy(from.sun).lerp(to.sun, t);
    const firstFlash = 1 - Math.abs(this.stormTime - 8) / 0.11;
    const secondFlash = 0.75 - Math.abs(this.stormTime - 19.5) / 0.22;
    const flash = Math.max(0, firstFlash, secondFlash);
    this.sun.intensity = lerp(from.sunIntensity, to.sunIntensity, t) * (1 - 0.35 * this.cloud) + flash * 0.42;

    const orbit = (hour - 6) * Math.PI / 12;
    this.sun.target.getWorldPosition(this.sunPosition);
    this.sunPosition.x += 32 * Math.cos(orbit);
    this.sunPosition.y += 14 + 19 * Math.sin(orbit) ** 2;
    this.sunPosition.z += 24 * Math.sin(orbit);
    this.sun.parent?.worldToLocal(this.sunPosition);
    this.sun.position.copy(this.sunPosition);

    this.hemi.color.copy(from.hemi).lerp(to.hemi, t);
    this.hemi.groundColor.copy(from.ground).lerp(to.ground, t);
    this.hemi.intensity = lerp(from.hemiIntensity, to.hemiIntensity, t) * (1 - 0.12 * this.cloud);

    this.lampIntensity = lerp(from.lamps, to.lamps, t) * 19;
    for (const lamp of this.lamps) lamp.intensity = lamp.visible ? this.lampIntensity : 0;
  }

  private assignLamps(): void {
    this.nearest.fill(-1);
    this.lampDistances.fill(Infinity);
    for (let i = 0; i < this.lampPosts.length; i++) {
      const { x, z } = this.lampPosts[i];
      const distance = (x - this.playerX) ** 2 + (z - this.playerZ) ** 2;
      for (let slot = 0; slot < LAMP_COUNT; slot++) {
        if (distance >= this.lampDistances[slot]) continue;
        for (let other = LAMP_COUNT - 1; other > slot; other--) {
          this.nearest[other] = this.nearest[other - 1];
          this.lampDistances[other] = this.lampDistances[other - 1];
        }
        this.nearest[slot] = i;
        this.lampDistances[slot] = distance;
        break;
      }
    }

    for (let slot = 0; slot < LAMP_COUNT; slot++) {
      const post = this.lampPosts[this.nearest[slot]];
      const lamp = this.lamps[slot];
      lamp.visible = post !== undefined;
      lamp.intensity = post ? this.lampIntensity : 0;
      if (post) lamp.position.set(post.x, 4.9, post.z);
    }
  }

  private updateRain(elapsed: number): void {
    const intensity = this.state.rainIntensity;
    this.rain.visible = intensity > 0.005;
    this.rain.position.set(this.playerX, 0.1, this.playerZ);
    if (!this.rain.visible) return;
    this.rainMaterial.opacity = intensity * 0.48;
    this.rain.geometry.setDrawRange(0, 2 * Math.floor(RAIN_COUNT * intensity));

    const drift = elapsed % (RAIN_WIDTH / 2.8) * 2.8;
    for (let i = 0; i < this.rainPositions.length; i += 6) {
      const speed = 9 + (i % 7) * 0.75;
      const fall = elapsed % (RAIN_HEIGHT / speed) * speed;
      const x = wrap(this.rainPositions[i] + RAIN_WIDTH / 2 + drift, RAIN_WIDTH) - RAIN_WIDTH / 2;
      const y = wrap(this.rainPositions[i + 1] - fall, RAIN_HEIGHT);
      const streak = Math.min(y, 0.3 + intensity * 0.2);
      this.rainPositions[i] = x;
      this.rainPositions[i + 1] = y;
      this.rainPositions[i + 3] = x + streak * 2.8 / speed;
      this.rainPositions[i + 4] = y - streak;
      this.rainPositions[i + 5] = this.rainPositions[i + 2];
    }
    this.rainAttribute.needsUpdate = true;
  }
}
