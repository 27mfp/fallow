import * as THREE from 'three';
import type { DayPhase, DangerModifiers, Weather } from './types';

export const DAY_DANGER: DangerModifiers = Object.freeze({ zombieSpeedMul: 1, zombieAggroMul: 1, isNight: false });
export const NIGHT_DANGER: DangerModifiers = Object.freeze({ zombieSpeedMul: 1.25, zombieAggroMul: 1.35, isNight: true });

export const WEATHER = {
  limpo: { rain: 0, fog: 0, cloud: 0 },
  nublado: { rain: 0, fog: 0.0014, cloud: 0.42 },
  chuva: { rain: 0.65, fog: 0.003, cloud: 0.7 },
  tempestade: { rain: 1, fog: 0.0045, cloud: 1 },
} satisfies Record<Weather, { rain: number; fog: number; cloud: number }>;

function lightFrame(
  hour: number, sky: number, sun: number, hemi: number, ground: number,
  sunIntensity: number, hemiIntensity: number, fog: number, lamps: number,
) {
  return {
    hour, sky: new THREE.Color(sky), sun: new THREE.Color(sun),
    hemi: new THREE.Color(hemi), ground: new THREE.Color(ground),
    sunIntensity, hemiIntensity, fog, lamps,
  };
}

const MIDNIGHT = lightFrame(0, 0x20333e, 0x8caed7, 0x9ab8cb, 0x424d53, 0.32, 0.78, 0.0061, 1);
export const LIGHT_FRAMES = [
  MIDNIGHT,
  lightFrame(4.5, 0x2a4052, 0x97b1d6, 0xa2bacd, 0x464e58, 0.35, 0.8, 0.0065, 1),
  lightFrame(6, 0x687d8b, 0xc3b2a1, 0xb4c4cf, 0x494941, 0.55, 0.87, 0.0058, 0.55),
  lightFrame(7.5, 0x8b958a, 0xdcd4b7, 0xc8d1c5, 0x4c493b, 0.86, 0.95, 0.0046, 0),
  lightFrame(12, 0x9aa5ad, 0xe8dfd0, 0xcfd6db, 0x4a4438, 1.1, 1, 0.0037, 0),
  lightFrame(17, 0x8e969c, 0xe0cfb7, 0xc7c9c4, 0x4a4438, 0.96, 0.96, 0.0042, 0),
  lightFrame(19, 0x9b7667, 0xe4ab7b, 0xc4b1a6, 0x50403a, 0.75, 0.88, 0.0048, 0.55),
  lightFrame(21, 0x293d49, 0x97aed5, 0xa0b9ca, 0x424b51, 0.34, 0.8, 0.0058, 1),
  { ...MIDNIGHT, hour: 24 },
];

export const CLOUD_COLOR = new THREE.Color(0x83939e);
export const RAIN_COUNT = 420;
export const RAIN_WIDTH = 36;
export const RAIN_HEIGHT = 12;
export const LAMP_COUNT = 4;
export const STORM_CYCLE = 27;

export function wrap(value: number, period: number): number {
  const remainder = value % period;
  const wrapped = remainder < 0 ? remainder + period : remainder;
  return wrapped === period || wrapped === 0 ? 0 : wrapped;
}

export function clockHour(hour: number): number {
  return Number.isFinite(hour) ? wrap(hour, 24) : 0;
}

export function formatClock(hour: number): string {
  // Corrige o arredondamento binário nos limites do minuto.
  const minutes = Math.min(1439, Math.floor(clockHour(hour) * 60 + 1e-9));
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
}

export function dayPhase(hour: number): DayPhase {
  if (hour < 6) return 'madrugada';
  if (hour < 10) return 'manha';
  if (hour < 17.5) return 'dia';
  if (hour < 20) return 'entardecer';
  return 'noite';
}

export function preserveSun(light: THREE.DirectionalLight): () => void {
  const { intensity } = light;
  const color = light.color.clone();
  const position = light.position.clone();
  return () => {
    light.intensity = intensity;
    light.color.copy(color);
    light.position.copy(position);
  };
}

export function preserveHemi(light: THREE.HemisphereLight): () => void {
  const { intensity } = light;
  const color = light.color.clone();
  const ground = light.groundColor.clone();
  return () => {
    light.intensity = intensity;
    light.color.copy(color);
    light.groundColor.copy(ground);
  };
}
